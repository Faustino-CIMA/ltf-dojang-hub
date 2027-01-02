from django.db import IntegrityError
from rest_framework import serializers

from licenses.models import License, LicenseHistoryEvent

from .grades import OFFICIAL_GRADE_SET, OFFICIAL_GRADES
from .models import GradePromotionHistory, Member, MemberTransfer
from .transfers import get_club_tourist_threshold, is_club_tourist


def _picture_path(member: Member, endpoint: str) -> str:
    """The picture URL changes when the member record does, so a saved photo is not a cached blank."""
    updated = getattr(member, "updated_at", None)
    stamp = int(updated.timestamp()) if updated is not None else 0
    return f"/api/members/{member.id}/profile-picture/{endpoint}/?v={stamp}"


class CanonicalLicenseRoleField(serializers.ChoiceField):
    """Accept mixed-case role input and persist the capitalized choice value."""

    def to_internal_value(self, data):
        if data in (None, ""):
            if self.allow_blank:
                return ""
            self.fail("invalid_choice", input=data)
        canonical = Member.canonicalize_license_role(data)
        if not canonical:
            self.fail("invalid_choice", input=data)
        return super().to_internal_value(canonical)


def _normalize_official_grade(value: str) -> str:
    normalized = str(value or "").strip()
    if not normalized:
        raise serializers.ValidationError("to_grade is required.")
    if normalized not in OFFICIAL_GRADE_SET:
        raise serializers.ValidationError("Grade must be a standard belt rank.")
    return normalized


def _new_member_needs_ssn(user, club) -> bool:
    if user is None or not getattr(user, "is_authenticated", False) or club is None:
        return False
    from clubmgmt.access import can_manage_club_records

    return can_manage_club_records(user, getattr(club, "id", club))


def _check_new_member_ssn(value, *, club, user, country: str = "LU") -> None:
    raw = str(value or "").strip()
    from clubmgmt.access import is_club_admin_of, is_ltf_manager

    allowed = is_ltf_manager(user) or is_club_admin_of(user, getattr(club, "id", club))
    required = allowed and _new_member_needs_ssn(user, club)
    if not allowed:
        if raw:
            raise serializers.ValidationError(
                {"social_security_number": "A social security number cannot be stored for this club."}
            )
        return
    if required and not raw:
        raise serializers.ValidationError(
            {"social_security_number": "A social security number is required."}
        )
    if not raw:
        return
    _reject_invalid_ssn(raw, country, reveal_taken=True)


def _reveal_ssn_taken(user, club_id) -> bool:
    from clubmgmt.access import is_club_admin_of, is_ltf_manager

    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if is_ltf_manager(user):
        return True
    return bool(club_id) and is_club_admin_of(user, club_id)


def _reject_invalid_ssn(raw, country, *, member_id=None, reveal_taken: bool = True) -> None:
    """Reject a bad or duplicate number before a row is written."""
    number = str(raw or "").strip()
    if not number:
        return
    from licenses.fields import _get_fernets

    from members.ssn_api import PUBLIC_INVALID, PUBLIC_UNACCEPTED, FernetMissing
    from members.ssn_countries import SsnError, validate_ssn
    from members.ssn_identity import SsnTaken, assert_member_ssn_free

    chosen = str(country or "LU").strip().upper() or "LU"
    try:
        compact = validate_ssn(chosen, number)
    except SsnError as exc:
        raise serializers.ValidationError({"social_security_number": [PUBLIC_INVALID]}) from exc
    try:
        assert_member_ssn_free(chosen, compact, except_member_id=member_id)
    except SsnTaken as exc:
        code = "ssn_taken" if reveal_taken else PUBLIC_UNACCEPTED
        raise serializers.ValidationError({"social_security_number": [code]}) from exc
    from disciplinary.identity import refuse_if_ssn_sanctioned

    try:
        refuse_if_ssn_sanctioned(chosen, compact, except_member_id=member_id)
    except Exception as exc:
        from rest_framework.exceptions import ValidationError as DrfValidationError

        if isinstance(exc, DrfValidationError):
            if reveal_taken:
                raise serializers.ValidationError({"social_security_number": ["license_hold_active"]}) from exc
            raise serializers.ValidationError({"social_security_number": [PUBLIC_UNACCEPTED]}) from exc
        raise
    if not _get_fernets():
        raise FernetMissing()


def _identity_writes(user, member, ssn, country, nationality_1, nationality_2):
    write_ssn = ssn is not None or country is not None
    write_nationality = nationality_1 is not None or nationality_2 is not None
    if not write_ssn and not write_nationality:
        return False, False
    if _may_see_member_identity(user, member):
        return write_ssn, write_nationality
    supplied = [ssn, country, nationality_1, nationality_2]
    if any(str(value or "").strip() for value in supplied if value is not None):
        raise serializers.ValidationError(
            {"social_security_number": "A social security number cannot be stored for this club."}
        )
    return False, False


def _may_see_member_identity(user, member) -> bool:
    from clubmgmt.access import is_club_admin_of, is_ltf_manager

    if user is not None and getattr(user, "is_authenticated", False):
        if getattr(member, "user_id", None) and member.user_id == user.pk:
            return True
    if is_ltf_manager(user):
        return True
    return is_club_admin_of(user, getattr(member, "club_id", None))


def _identity_record(member):
    from django.core.exceptions import ObjectDoesNotExist

    try:
        return member.club_record
    except ObjectDoesNotExist:
        return None


def _store_member_identity(
    member,
    *,
    ssn: str | None = "",
    country: str = "LU",
    nationality_1: str | None = None,
    nationality_2: str | None = None,
    write_ssn: bool = False,
    write_nationality: bool = False,
    reveal_taken: bool = True,
) -> None:
    if not write_ssn and not write_nationality:
        return
    from members.ssn_api import guard_ssn_write

    with guard_ssn_write(reveal_taken=reveal_taken):
        _write_member_identity(
            member,
            ssn=ssn,
            country=country,
            nationality_1=nationality_1,
            nationality_2=nationality_2,
            write_ssn=write_ssn,
            write_nationality=write_nationality,
        )


def _stamp_joined_at(member, joined_at) -> None:
    from django.utils import timezone

    from clubmgmt.models import MemberRecord

    record, _created = MemberRecord.objects.get_or_create(member=member)
    record.joined_at = joined_at or timezone.localdate()
    record.save(update_fields=["joined_at", "updated_at"])


def _write_member_identity(
    member,
    *,
    ssn: str | None = "",
    country: str = "LU",
    nationality_1: str | None = None,
    nationality_2: str | None = None,
    write_ssn: bool = False,
    write_nationality: bool = False,
) -> None:
    from clubmgmt.models import MemberRecord

    from members.ssn_countries import validate_ssn

    record, _created = MemberRecord.objects.get_or_create(member=member)
    fields = ["updated_at"]
    if write_ssn:
        # None means the client sent the mask. The stored number stays.
        if ssn is None:
            if country is not None and str(country).strip():
                record.social_security_country = str(country).strip().upper()
                fields.append("social_security_country")
        else:
            raw = str(ssn or "").strip()
            country = str(country or record.social_security_country or "LU").strip().upper() or "LU"
            record.social_security_number = validate_ssn(country, raw) if raw else ""
            record.social_security_country = country if raw else (record.social_security_country or "")
            fields.extend(["social_security_number", "social_security_country"])
            if record.social_security_number:
                from members.ssn_identity import assert_member_ssn_free

                assert_member_ssn_free(
                    record.social_security_country,
                    record.social_security_number,
                    except_member_id=member.pk,
                )
    if write_nationality:
        from clubs.iso3166 import normalize_country_code

        record.nationality_1 = normalize_country_code(nationality_1)[:64]
        record.nationality_2 = normalize_country_code(nationality_2)[:64]
        fields.extend(["nationality_1", "nationality_2"])
    record.save(update_fields=fields)


class MemberSerializer(serializers.ModelSerializer):
    sex = serializers.ChoiceField(choices=Member.Sex.choices, default=Member.Sex.MALE)
    primary_license_role = CanonicalLicenseRoleField(
        choices=Member.LicenseRole.choices,
        required=False,
        allow_blank=True,
    )
    secondary_license_role = CanonicalLicenseRoleField(
        choices=Member.LicenseRole.choices,
        required=False,
        allow_blank=True,
    )
    profile_picture_url = serializers.SerializerMethodField()
    profile_picture_thumbnail_url = serializers.SerializerMethodField()
    current_licenses = serializers.SerializerMethodField()
    completed_transfer_count = serializers.SerializerMethodField()
    is_club_tourist = serializers.SerializerMethodField()
    is_ltf_staff = serializers.SerializerMethodField()
    ltf_staff = serializers.SerializerMethodField()
    linked_user = serializers.SerializerMethodField()
    account_state = serializers.SerializerMethodField()
    card_verified = serializers.SerializerMethodField()
    card_verified_at = serializers.SerializerMethodField()
    minor_account = serializers.SerializerMethodField()
    picture_review = serializers.SerializerMethodField()
    review_state = serializers.SerializerMethodField()
    rejection_reason = serializers.SerializerMethodField()
    is_home_club_admin = serializers.SerializerMethodField()
    latest_weight_kg = serializers.SerializerMethodField()
    latest_weight_on = serializers.SerializerMethodField()
    latest_height_cm = serializers.SerializerMethodField()
    latest_height_on = serializers.SerializerMethodField()
    teams = serializers.SerializerMethodField()
    media_social = serializers.SerializerMethodField()
    media_web = serializers.SerializerMethodField()
    media_print = serializers.SerializerMethodField()
    ltf_license_prefix = serializers.ChoiceField(
        choices=[("LUX", "LUX"), ("LTF", "LTF")],
        write_only=True,
        required=False,
        default="LTF",
    )
    social_security_number = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
    )
    social_security_country = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
    )
    nationality_1 = serializers.CharField(write_only=True, required=False, allow_blank=True)
    nationality_2 = serializers.CharField(write_only=True, required=False, allow_blank=True)
    joined_at = serializers.DateField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = Member
        fields = [
            "id",
            "user",
            "club",
            "first_name",
            "last_name",
            "usual_name",
            "sex",
            "email",
            "communication_language",
            "wt_licenseid",
            "ltf_licenseid",
            "ltf_license_prefix",
            "social_security_number",
            "social_security_country",
            "nationality_1",
            "nationality_2",
            "joined_at",
            "date_of_birth",
            "belt_rank",
            "primary_license_role",
            "secondary_license_role",
            "profile_picture_url",
            "profile_picture_thumbnail_url",
            "current_licenses",
            "completed_transfer_count",
            "is_club_tourist",
            "is_ltf_staff",
            "ltf_staff",
            "linked_user",
            "account_state",
            "card_verified",
            "card_verified_at",
            "minor_account",
            "picture_review",
            "review_state",
            "rejection_reason",
            "is_home_club_admin",
            "latest_weight_kg",
            "latest_weight_on",
            "latest_height_cm",
            "latest_height_on",
            "teams",
            "media_social",
            "media_web",
            "media_print",
            "photo_edit_metadata",
            "photo_consent_attested_at",
            "photo_consent_attested_by",
            "is_active",
            "is_competing",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "created_at",
            "updated_at",
            "profile_picture_url",
            "profile_picture_thumbnail_url",
            "current_licenses",
            "completed_transfer_count",
            "is_club_tourist",
            "is_ltf_staff",
            "ltf_staff",
            "linked_user",
            "account_state",
            "card_verified",
            "card_verified_at",
            "minor_account",
            "picture_review",
            "review_state",
            "rejection_reason",
            "is_home_club_admin",
            "latest_weight_kg",
            "latest_weight_on",
            "latest_height_cm",
            "latest_height_on",
            "teams",
            "media_social",
            "media_web",
            "media_print",
            "photo_edit_metadata",
            "photo_consent_attested_at",
            "photo_consent_attested_by",
            "ltf_licenseid",
        ]

    def validate(self, attrs):
        attrs = super().validate(attrs)
        wt_licenseid = attrs.get("wt_licenseid")
        if wt_licenseid is not None:
            attrs["wt_licenseid"] = Member.normalize_license_id(wt_licenseid)
        attrs.pop("ltf_licenseid", None)

        primary_role = attrs.get(
            "primary_license_role",
            getattr(self.instance, "primary_license_role", ""),
        ) or ""
        secondary_role = attrs.get(
            "secondary_license_role",
            getattr(self.instance, "secondary_license_role", ""),
        ) or ""

        if secondary_role and not primary_role:
            raise serializers.ValidationError(
                {"secondary_license_role": "Secondary role requires a primary role."}
            )
        if primary_role and secondary_role and primary_role == secondary_role:
            raise serializers.ValidationError(
                {"secondary_license_role": "Secondary role must differ from primary role."}
            )
        if self.instance is None and not attrs.get("club"):
            raise serializers.ValidationError({"club": "Club is required."})
        from members.ssn_mask import is_masked_social_security_number

        if is_masked_social_security_number(str(attrs.get("social_security_number", "") or "")):
            if self.instance is None:
                attrs["social_security_number"] = ""
            else:
                attrs.pop("social_security_number", None)
        if self.instance is None:
            _check_new_member_ssn(
                attrs.get("social_security_number"),
                club=attrs.get("club"),
                user=getattr(self.context.get("request"), "user", None),
                country=attrs.get("social_security_country") or "LU",
            )
        if self.instance is not None:
            from django.core.exceptions import ValidationError as DjangoValidationError

            from members.verification import ensure_member_update_unlocked

            try:
                ensure_member_update_unlocked(self.instance, attrs)
            except DjangoValidationError as exc:
                raise serializers.ValidationError(exc.message_dict) from exc
            if "social_security_number" in attrs:
                stored = _identity_record(self.instance)
                request = self.context.get("request")
                _reject_invalid_ssn(
                    attrs.get("social_security_number"),
                    attrs.get("social_security_country") or getattr(stored, "social_security_country", "") or "LU",
                    member_id=self.instance.pk,
                    reveal_taken=_reveal_ssn_taken(getattr(request, "user", None), self.instance.club_id),
                )
        if self.instance is not None and "club" in attrs and attrs.get("club") is None:
            raise serializers.ValidationError(
                {"club": "Use LTF staff to record someone with no club."}
            )
        from members.person_data import dob_code, email_code, name_code

        identity_errors = {}
        if self.instance is None or "first_name" in attrs:
            code = name_code(attrs.get("first_name", ""))
            if code:
                identity_errors["first_name"] = [code]
        if self.instance is None or "last_name" in attrs:
            code = name_code(attrs.get("last_name", ""))
            if code:
                identity_errors["last_name"] = [code]
        if "usual_name" in attrs:
            code = name_code(attrs.get("usual_name", ""), required=False)
            if code:
                identity_errors["usual_name"] = [code]
        if self.instance is None or "email" in attrs:
            raw_email = attrs.get("email", "")
            code = email_code(raw_email)
            if code:
                identity_errors["email"] = [code]
            else:
                attrs["email"] = str(raw_email or "").strip().lower()
        if self.instance is None or "date_of_birth" in attrs:
            code = dob_code(attrs.get("date_of_birth"))
            if code:
                identity_errors["date_of_birth"] = [code]
        if identity_errors:
            raise serializers.ValidationError(identity_errors)
        if "communication_language" in attrs and self.instance is not None:
            from .member_language import clean_language, may_edit_communication_language

            chosen = clean_language(attrs.get("communication_language"))
            attrs["communication_language"] = chosen
            if chosen != (self.instance.communication_language or ""):
                request = self.context.get("request")
                user = getattr(request, "user", None)
                if not may_edit_communication_language(user, self.instance, request):
                    from rest_framework.exceptions import PermissionDenied

                    raise PermissionDenied(detail="not_allowed")
        elif "communication_language" in attrs:
            from .member_language import clean_language

            attrs["communication_language"] = clean_language(attrs.get("communication_language"))
        if "is_competing" in attrs:
            from .competing import may_set_competing

            request = self.context.get("request")
            user = getattr(request, "user", None)
            if self.instance is None:
                role = getattr(user, "role", "")
                read_only = bool(getattr(request, "desk_read_only", False))
                if attrs.get("is_competing") and (read_only or role not in {"ltf_admin", "club_admin"}):
                    from rest_framework.exceptions import PermissionDenied

                    raise PermissionDenied(detail="not_allowed")
            elif attrs.get("is_competing") != self.instance.is_competing and not may_set_competing(
                user, self.instance, request
            ):
                from rest_framework.exceptions import PermissionDenied

                raise PermissionDenied(detail="not_allowed")
        return attrs

    def validate_wt_licenseid(self, value):
        normalized_value = Member.normalize_license_id(value)
        if not normalized_value:
            return ""
        queryset = Member.all_objects.filter(wt_licenseid=normalized_value)
        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError("WT license ID must be unique.")
        return normalized_value

    def _raise_license_conflict(self, exc: IntegrityError):
        text = str(exc)
        if "wt_licenseid" in text:
            raise serializers.ValidationError({"wt_licenseid": "WT license ID must be unique."}) from exc
        if "ltf_licenseid" in text:
            raise serializers.ValidationError({"ltf_licenseid": "LTF license ID must be unique."}) from exc
        raise exc

    def validate_belt_rank(self, value):
        normalized = str(value or "").strip()
        if not normalized:
            return ""
        if normalized not in OFFICIAL_GRADE_SET:
            raise serializers.ValidationError("Grade must be a standard belt rank.")
        return normalized

    def create(self, validated_data):
        competing = bool(validated_data.get("is_competing"))
        validated_data.pop("ltf_license_prefix", None)
        ssn = validated_data.pop("social_security_number", None)
        country = validated_data.pop("social_security_country", None)
        nationality_1 = validated_data.pop("nationality_1", None)
        nationality_2 = validated_data.pop("nationality_2", None)
        joined_at = validated_data.pop("joined_at", None)
        if not str(validated_data.get("belt_rank", "")).strip():
            validated_data["belt_rank"] = OFFICIAL_GRADES[0]
        validated_data.pop("ltf_licenseid", None)
        if "wt_licenseid" in validated_data:
            validated_data["wt_licenseid"] = Member.normalize_license_id(validated_data.get("wt_licenseid"))
        try:
            member = super().create(validated_data)
        except IntegrityError as exc:
            self._raise_license_conflict(exc)
        request = self.context.get("request")
        user = getattr(request, "user", None)
        write_ssn, write_nationality = _identity_writes(
            user, member, ssn, country, nationality_1, nationality_2
        )
        _store_member_identity(
            member,
            ssn=str(ssn or ""),
            country=str(country or "LU"),
            nationality_1=nationality_1,
            nationality_2=nationality_2,
            write_ssn=write_ssn,
            write_nationality=write_nationality,
            reveal_taken=_reveal_ssn_taken(user, member.club_id),
        )
        _stamp_joined_at(member, joined_at)
        if competing:
            from .competing import notify_competing_turned_on

            notify_competing_turned_on(member)
        return member

    def update(self, instance, validated_data):
        validated_data.pop("joined_at", None)
        turning_on = bool(validated_data.get("is_competing")) and not instance.is_competing
        validated_data.pop("ltf_license_prefix", None)
        validated_data.pop("ltf_licenseid", None)
        ssn = validated_data.pop("social_security_number", None)
        country = validated_data.pop("social_security_country", None)
        nationality_1 = validated_data.pop("nationality_1", None)
        nationality_2 = validated_data.pop("nationality_2", None)
        previous_belt_rank = str(instance.belt_rank or "").strip()
        try:
            updated_member = super().update(instance, validated_data)
        except IntegrityError as exc:
            self._raise_license_conflict(exc)
        new_belt_rank = str(updated_member.belt_rank or "").strip()

        if new_belt_rank and new_belt_rank != previous_belt_rank:
            from .services import add_grade_promotion

            request = self.context.get("request")
            actor = request.user if request and request.user.is_authenticated else None
            add_grade_promotion(
                updated_member,
                to_grade=new_belt_rank,
                from_grade=previous_belt_rank,
                actor=actor,
                metadata={"source": "member_serializer.update"},
                sync_member=False,
            )
        request = self.context.get("request")
        user = getattr(request, "user", None)
        write_ssn, write_nationality = _identity_writes(
            user, updated_member, ssn, country, nationality_1, nationality_2
        )
        _store_member_identity(
            updated_member,
            ssn=ssn,
            country=str(country or ""),
            nationality_1=nationality_1,
            nationality_2=nationality_2,
            write_ssn=write_ssn,
            write_nationality=write_nationality,
            reveal_taken=_reveal_ssn_taken(user, updated_member.club_id),
        )
        if turning_on:
            from .competing import notify_competing_turned_on

            notify_competing_turned_on(updated_member)
        return updated_member

    def get_profile_picture_url(self, obj: Member):
        request = self.context.get("request")
        if not (obj.profile_picture_processed or obj.profile_picture_original):
            return None
        path = _picture_path(obj, "processed")
        return request.build_absolute_uri(path) if request else path

    def get_profile_picture_thumbnail_url(self, obj: Member):
        request = self.context.get("request")
        if not (
            obj.profile_picture_thumbnail
            or obj.profile_picture_processed
            or obj.profile_picture_original
        ):
            return None
        path = _picture_path(obj, "thumbnail")
        return request.build_absolute_uri(path) if request else path

    def _tourist_threshold(self) -> int:
        cached = getattr(self, "_club_tourist_threshold", None)
        if cached is None:
            cached = get_club_tourist_threshold()
            self._club_tourist_threshold = cached
        return cached

    def get_completed_transfer_count(self, obj: Member):
        count = getattr(obj, "completed_transfer_count", None)
        if count is None:
            return obj.transfers.filter(status=MemberTransfer.Status.COMPLETED).count()
        return int(count)

    def get_is_club_tourist(self, obj: Member):
        return is_club_tourist(self.get_completed_transfer_count(obj), self._tourist_threshold())

    def _current_staff_row(self, obj: Member):
        rows = getattr(obj, "current_ltf_staff_rows", None)
        if rows is not None:
            return rows[0] if rows else None
        from .ltf_staff import current_staff_function

        return current_staff_function(obj)

    def get_ltf_staff(self, obj: Member):
        row = self._current_staff_row(obj)
        if row is None:
            return None
        return {
            "id": row.id,
            "function": row.function,
            "started_on": row.started_on,
            "ended_on": row.ended_on,
        }

    def get_is_ltf_staff(self, obj: Member):
        return self._current_staff_row(obj) is not None

    def get_linked_user(self, obj: Member):
        if not obj.user_id or obj.user is None:
            return None
        return {
            "id": obj.user_id,
            "username": obj.user.username,
            "role": obj.user.role,
        }

    def get_account_state(self, obj: Member):
        from .user_accounts import account_state_value

        return account_state_value(obj)

    def get_card_verified(self, obj: Member):
        value = getattr(obj, "card_verified", None)
        if value is None:
            return False
        return bool(value)

    def get_card_verified_at(self, obj: Member):
        value = getattr(obj, "card_verified_at", None)
        if value is None:
            return None
        return value.isoformat() if hasattr(value, "isoformat") else value

    def get_minor_account(self, obj: Member):
        user = getattr(obj, "user", None)
        return bool(getattr(user, "minor_account", False))

    def _review_state(self, obj: Member):
        cached = getattr(obj, "_review_state_cache", None)
        if cached is None:
            from .notices import picture_badge, review_state_for

            request = self.context.get("request")
            state, reason = review_state_for(request, obj)
            cached = (picture_badge(request, obj), state, reason)
            obj._review_state_cache = cached
        return cached

    def get_picture_review(self, obj: Member):
        return self._review_state(obj)[0]

    def get_review_state(self, obj: Member):
        return self._review_state(obj)[1]

    def get_rejection_reason(self, obj: Member):
        return self._review_state(obj)[2]

    def get_is_home_club_admin(self, obj: Member):
        annotated = getattr(obj, "is_home_club_admin", None)
        if annotated is not None:
            return bool(annotated)
        if not obj.user_id or not obj.club_id:
            return False
        return obj.club.admins.filter(pk=obj.user_id).exists()

    def _measurements_visible(self, obj: Member) -> bool:
        clubs = self.context.get("measurement_club_ids") or set()
        return bool(obj.club_id and obj.club_id in clubs)

    def get_latest_weight_kg(self, obj: Member):
        value = getattr(obj, "latest_weight_kg", None)
        if value is None:
            return None
        return f"{value:.2f}"

    def get_latest_weight_on(self, obj: Member):
        value = getattr(obj, "latest_weight_on", None)
        return value.isoformat() if value else None

    def get_latest_height_cm(self, obj: Member):
        value = getattr(obj, "latest_height_cm", None)
        return None if value is None else int(value)

    def get_latest_height_on(self, obj: Member):
        value = getattr(obj, "latest_height_on", None)
        return value.isoformat() if value else None

    def get_teams(self, obj: Member):
        rows = getattr(obj, "club_team_rows", None)
        if rows is None:
            if not self._measurements_visible(obj):
                return []
            rows = obj.team_memberships.select_related("team").order_by("team__name", "team_id")
        return [
            {"id": row.team_id, "name": row.team.name, "discipline": row.team.discipline, "role": row.role}
            for row in rows
        ]

    def _media_record(self, obj: Member):
        return _identity_record(obj)

    def get_media_social(self, obj: Member) -> bool:
        record = self._media_record(obj)
        if record is None:
            return False
        return bool(record.publish_social)

    def get_media_web(self, obj: Member) -> bool:
        record = self._media_record(obj)
        return bool(record and record.publish_webpage)

    def get_media_print(self, obj: Member) -> bool:
        record = self._media_record(obj)
        return bool(record and record.publish_print)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data.pop("is_competing", None)
        from .competing import competing_payload, viewer_scope

        if not hasattr(self, "_competing_scope"):
            request = self.context.get("request")
            self._competing_scope = viewer_scope(getattr(request, "user", None), request)
        data.update(competing_payload(instance, self._competing_scope))
        if not self._measurements_visible(instance):
            for key in ("latest_weight_kg", "latest_weight_on", "latest_height_cm", "latest_height_on", "teams"):
                data.pop(key, None)
        view = self.context.get("view")
        if getattr(view, "action", None) != "retrieve":
            return data
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if not _may_see_member_identity(user, instance):
            return data
        from members.ssn_mask import mask_social_security_number

        record = _identity_record(instance)
        data["social_security_number"] = mask_social_security_number(
            getattr(record, "social_security_number", "") or ""
        )
        data["social_security_country"] = getattr(record, "social_security_country", "") or ""
        data["nationality_1"] = getattr(record, "nationality_1", "") or ""
        data["nationality_2"] = getattr(record, "nationality_2", "") or ""
        return data

    def get_current_licenses(self, obj: Member):
        prefetched = getattr(obj, "current_licenses_prefetched", None)
        if prefetched is None:
            licenses = list(
                obj.licenses.filter(
                    status__in=[
                        License.Status.PENDING,
                        License.Status.ACTIVE,
                        License.Status.SUSPENDED,
                        License.Status.REVOKED,
                    ]
                )
                .select_related("license_type")
                .order_by("-year", "id")
            )
        else:
            licenses = list(prefetched)
        from disciplinary.holds import investigation_open_for_member, sanction_mark_for_license
        from licenses.display_status import license_display

        investigating = getattr(obj, "under_investigation", None)
        if investigating is None:
            investigating = investigation_open_for_member(obj.id)
        rows = []
        for license_record in licenses:
            if license_record.status == License.Status.REVOKED:
                holds = list(license_record.holds.all())
                if not holds:
                    continue
            shown, day = license_display(license_record)
            mark = sanction_mark_for_license(license_record)
            until = mark.get("until") if mark else None
            rows.append(
                {
                    "id": license_record.id,
                    "year": license_record.year,
                    "status": license_record.status,
                    "display_status": shown,
                    "scheduled_activation_date": day.isoformat() if day else None,
                    "license_type": license_record.license_type_id,
                    "license_type_name": license_record.license_type.name,
                    "under_investigation": investigating,
                    "sanction_until": until.isoformat() if until else None,
                    "sanction_open_ended": bool(mark and mark.get("open_ended")),
                }
            )
        return rows


class GradePromotionHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = GradePromotionHistory
        fields = [
            "id",
            "member",
            "club",
            "examiner_user",
            "from_grade",
            "to_grade",
            "promotion_date",
            "exam_date",
            "proof_ref",
            "notes",
            "created_by",
            "metadata",
            "created_at",
        ]
        read_only_fields = ["created_at", "club", "examiner_user", "from_grade"]


class GradePromotionCreateSerializer(serializers.Serializer):
    to_grade = serializers.CharField(max_length=100)
    promotion_date = serializers.DateField(required=False)
    exam_date = serializers.DateField(required=False, allow_null=True)
    proof_ref = serializers.CharField(required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    created_by = serializers.CharField(required=False, allow_blank=True, max_length=255)
    metadata = serializers.JSONField(required=False)

    def validate_to_grade(self, value):
        return _normalize_official_grade(value)


class GradePromotionUpdateSerializer(serializers.Serializer):
    to_grade = serializers.CharField(max_length=100, required=False)
    promotion_date = serializers.DateField(required=False)
    exam_date = serializers.DateField(required=False, allow_null=True)
    proof_ref = serializers.CharField(required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    created_by = serializers.CharField(required=False, allow_blank=True, max_length=255)
    metadata = serializers.JSONField(required=False)

    def validate_to_grade(self, value):
        return _normalize_official_grade(value)


class LicenseHistoryEventSerializer(serializers.ModelSerializer):
    license_type_name = serializers.SerializerMethodField()
    license_status = serializers.SerializerMethodField()
    license_start_date = serializers.SerializerMethodField()
    license_end_date = serializers.SerializerMethodField()
    license_issued_at = serializers.SerializerMethodField()
    display_status = serializers.SerializerMethodField()
    scheduled_activation_date = serializers.SerializerMethodField()
    under_investigation = serializers.SerializerMethodField()
    sanction_until = serializers.SerializerMethodField()
    sanction_open_ended = serializers.SerializerMethodField()

    class Meta:
        model = LicenseHistoryEvent
        fields = [
            "id",
            "member",
            "license",
            "club",
            "order",
            "payment",
            "actor",
            "event_type",
            "event_at",
            "reason",
            "metadata",
            "license_year",
            "status_before",
            "status_after",
            "license_status",
            "license_start_date",
            "license_end_date",
            "license_issued_at",
            "display_status",
            "scheduled_activation_date",
            "under_investigation",
            "sanction_until",
            "sanction_open_ended",
            "club_name_snapshot",
            "license_type_name",
            "created_at",
        ]

    def _license(self, obj: LicenseHistoryEvent):
        return getattr(obj, "license", None)

    def _shown(self, obj: LicenseHistoryEvent) -> tuple[str, str | None]:
        from licenses.display_status import license_display

        license_record = self._license(obj)
        if license_record is None:
            return obj.status_after, None
        shown, day = license_display(license_record)
        return shown, day.isoformat() if day else None

    def get_display_status(self, obj: LicenseHistoryEvent) -> str:
        shown, _day = self._shown(obj)
        return shown

    def get_scheduled_activation_date(self, obj: LicenseHistoryEvent) -> str | None:
        _shown, day = self._shown(obj)
        return day

    def get_license_status(self, obj: LicenseHistoryEvent) -> str:
        license_record = self._license(obj)
        if license_record is None:
            return obj.status_after
        return str(license_record.status or "")

    def get_license_start_date(self, obj: LicenseHistoryEvent) -> str | None:
        license_record = self._license(obj)
        if license_record is None or license_record.start_date is None:
            return None
        return license_record.start_date.isoformat()

    def get_license_end_date(self, obj: LicenseHistoryEvent) -> str | None:
        license_record = self._license(obj)
        if license_record is None or license_record.end_date is None:
            return None
        return license_record.end_date.isoformat()

    def get_license_issued_at(self, obj: LicenseHistoryEvent) -> str | None:
        license_record = self._license(obj)
        if license_record is None or license_record.issued_at is None:
            return None
        return license_record.issued_at.isoformat()

    def get_under_investigation(self, obj: LicenseHistoryEvent) -> bool:
        cached = self.context.get("_history_under_investigation")
        if cached is None:
            from disciplinary.holds import investigation_open_for_member

            cached = investigation_open_for_member(obj.member_id)
            self.context["_history_under_investigation"] = cached
        return bool(cached)

    def _sanction_mark(self, obj: LicenseHistoryEvent) -> dict | None:
        license_record = self._license(obj)
        cache = self.context.setdefault("_history_sanction_marks", {})
        license_id = getattr(license_record, "id", None)
        if license_id in cache:
            return cache[license_id]
        from disciplinary.holds import sanction_mark_for_license

        mark = sanction_mark_for_license(license_record)
        cache[license_id] = mark
        return mark

    def get_sanction_until(self, obj: LicenseHistoryEvent) -> str | None:
        mark = self._sanction_mark(obj)
        until = mark.get("until") if mark else None
        return until.isoformat() if until else None

    def get_sanction_open_ended(self, obj: LicenseHistoryEvent) -> bool:
        mark = self._sanction_mark(obj)
        return bool(mark and mark.get("open_ended"))

    def get_license_type_name(self, obj: LicenseHistoryEvent) -> str:
        license_record = self._license(obj)
        if not license_record:
            return ""
        license_type = getattr(license_record, "license_type", None)
        if not license_type:
            return ""
        return str(getattr(license_type, "name", "") or "")


class MemberProfilePictureUploadSerializer(serializers.Serializer):
    original_image = serializers.FileField(required=False, allow_null=True)
    processed_image = serializers.FileField(required=True)
    photo_edit_metadata = serializers.JSONField(required=False)
    photo_consent_confirmed = serializers.BooleanField(required=True)

    def validate_photo_edit_metadata(self, value):
        if value in (None, ""):
            return {}
        if not isinstance(value, dict):
            raise serializers.ValidationError("photo_edit_metadata must be an object.")
        return value

    def validate(self, attrs):
        if not attrs.get("photo_consent_confirmed"):
            raise serializers.ValidationError(
                {"photo_consent_confirmed": "Photo consent confirmation is required."}
            )
        return attrs


class MemberProfilePictureSerializer(serializers.ModelSerializer):
    has_profile_picture = serializers.SerializerMethodField()
    profile_picture_original_url = serializers.SerializerMethodField()
    profile_picture_processed_url = serializers.SerializerMethodField()
    profile_picture_thumbnail_url = serializers.SerializerMethodField()
    photo_consent_attested_by = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Member
        fields = [
            "id",
            "has_profile_picture",
            "profile_picture_original_url",
            "profile_picture_processed_url",
            "profile_picture_thumbnail_url",
            "photo_edit_metadata",
            "photo_consent_attested_at",
            "photo_consent_attested_by",
            "updated_at",
        ]

    def _build_api_url(self, obj: Member, endpoint: str):
        has_any_photo = bool(
            obj.profile_picture_original
            or obj.profile_picture_processed
            or obj.profile_picture_thumbnail
        )
        if not has_any_photo:
            return None
        request = self.context.get("request")
        path = _picture_path(obj, endpoint)
        return request.build_absolute_uri(path) if request else path

    def get_has_profile_picture(self, obj: Member):
        return bool(obj.profile_picture_processed or obj.profile_picture_original)

    def get_profile_picture_original_url(self, obj: Member):
        # Keep "original" URL as a downloadable API endpoint.
        return self._build_api_url(obj, "download")

    def get_profile_picture_processed_url(self, obj: Member):
        return self._build_api_url(obj, "processed")

    def get_profile_picture_thumbnail_url(self, obj: Member):
        return self._build_api_url(obj, "thumbnail")

