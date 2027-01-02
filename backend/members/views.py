import mimetypes
from pathlib import Path

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Count, Exists, F, Min, OuterRef, Prefetch, Q, Subquery
from django.http import FileResponse, HttpResponse
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from config.ordering import apply_list_ordering
from config.pagination import OptionalPaginationListMixin
from clubmgmt.models import CommitteeMandate
from clubmgmt.serializers import CommitteeTermHistorySerializer

from clubmgmt.body_measurements import annotate_latest_measurements, measurement_club_ids
from clubmgmt.teams import ClubTeamMembership

from .models import GradePromotionHistory, LtfStaffFunction, Member, MemberTransfer, MemberVerification
from ops.request_utils import write_ops_audit

from .serializers import (
    GradePromotionCreateSerializer,
    GradePromotionHistorySerializer,
    GradePromotionUpdateSerializer,
    LicenseHistoryEventSerializer,
    MemberProfilePictureSerializer,
    MemberProfilePictureUploadSerializer,
    MemberSerializer,
    _may_see_member_identity,
)
from accounts.permissions import IsLtfAdmin, IsLtfFinanceOrLtfAdmin
from clubs.models import Club

from .verification_views import MemberVerificationActions
from .ltf_staff import (
    LtfStaffError,
    canonical_staff_function,
    current_staff_q,
    create_staff_member,
    delete_staff,
    issue_staff_license,
    revoke_staff_license,
    update_staff_member,
)
from .services import (
    face_check_for_review,
    add_grade_promotion,
    clear_member_profile_picture,
    delete_grade_promotion,
    process_member_profile_picture,
    rewrite_existing_lux_ltf_license_ids,
    update_grade_promotion,
)
from licenses.card_preview_image import preview_cache_key, render_cached_card_png
from licenses.card_rendering import (
    CardRenderError,
    build_preview_data,
    resolve_printable_license,
    resolve_published_standard_card_version,
)
from licenses.models import License, LicenseHistoryEvent, LicenseType


def _apply_member_issue_filter(queryset, issue):
    issue = (issue or "").strip()
    if issue == "missing_ltf_licenseid":
        return queryset.filter(is_active=True).filter(
            Q(ltf_licenseid__isnull=True) | Q(ltf_licenseid="")
        )
    if issue == "no_valid_license":
        has_valid_license = License.objects.filter(
            member_id=OuterRef("pk"),
            status__in=[License.Status.ACTIVE, License.Status.PENDING],
        )
        return (
            queryset.filter(is_active=True)
            .annotate(has_valid_license=Exists(has_valid_license))
            .filter(has_valid_license=False)
        )
    return queryset


def _finance_only_view(user) -> bool:
    """Finance sees payment history. The LTF Admin desk still sees the full record."""
    from accounts.desks import current_desk

    desk = current_desk()
    if desk == "ltf_admin":
        return False
    if desk == "ltf_finance":
        return True
    return getattr(user, "role", None) == "ltf_finance"


def _with_card_verified(queryset):
    verified = MemberVerification.objects.filter(
        member_id=OuterRef("pk"),
        status=MemberVerification.Status.VERIFIED,
    )
    return queryset.annotate(
        card_verified=Exists(verified),
        card_verified_at=Subquery(verified.values("verified_at")[:1]),
    )


class MemberViewSet(OptionalPaginationListMixin, viewsets.ModelViewSet, MemberVerificationActions):
    serializer_class = MemberSerializer
    permission_classes = [permissions.IsAuthenticated]

    @action(detail=True, methods=["post"], url_path="social-security-number/reveal")
    def reveal_social_security_number(self, request, pk=None):
        member = self.get_object()
        user = request.user
        own = bool(getattr(user, "is_authenticated", False) and member.user_id and member.user_id == user.pk)
        if not own and not _may_see_member_identity(user, member):
            return Response(status=status.HTTP_403_FORBIDDEN)
        if not own:
            write_ops_audit(
                request,
                action="member.social_security_shown",
                message="Social security number was shown.",
                target_type="member",
                target_id=member.pk,
            )
        from clubmgmt.models import MemberRecord

        record = MemberRecord.objects.filter(member=member).only("social_security_number").first()
        number = record.social_security_number if record is not None else ""
        return Response({"social_security_number": number})

    _COACH_ALLOWED_UPDATE_FIELDS = {"belt_rank"}
    _STAFF_ACTIONS = {
        "create_ltf_staff",
        "ltf_staff",
        "issue_ltf_staff_license",
        "revoke_ltf_staff_license",
    }

    def get_permissions(self):
        if self.action in self._STAFF_ACTIONS:
            return [IsLtfAdmin()]
        user = self.request.user
        if self.action in ["create", "destroy"]:
            if user and user.is_authenticated and user.role in [
                "ltf_admin",
                "ltf_finance",
                "coach",
            ]:
                return [permissions.IsAdminUser()]
        if self.action in ["update", "partial_update"]:
            if user and user.is_authenticated and user.role in ["ltf_admin", "ltf_finance"]:
                return [permissions.IsAdminUser()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Member.objects.none()
        user = self.request.user
        if not user or not user.is_authenticated:
            return Member.objects.none()

        from accounts.desks import holds_desk

        if holds_desk(user, "ltf_admin") or holds_desk(user, "ltf_finance"):
            queryset = Member.objects.select_related(
                "club", "user", "photo_consent_attested_by", "club_record", "medico_outcome"
            )
        elif user.role == "club_admin":
            queryset = Member.objects.select_related(
                "club", "user", "photo_consent_attested_by", "club_record", "medico_outcome"
            ).filter(
                club__admins=user
            )
        elif user.role == "coach":
            queryset = Member.objects.select_related(
                "club", "user", "photo_consent_attested_by", "club_record", "medico_outcome"
            ).filter(
                Q(club__admins=user) | Q(club__trainers=user)
            ).distinct()
        else:
            queryset = Member.objects.select_related(
                "club", "user", "photo_consent_attested_by", "club_record", "medico_outcome"
            ).filter(user=user)

        roster = (self.request.query_params.get("roster") or "").strip()
        if roster == "club":
            queryset = queryset.filter(club__isnull=False)
        elif roster == "staff":
            queryset = queryset.filter(
                Exists(
                    LtfStaffFunction.objects.filter(member_id=OuterRef("pk")).filter(
                        current_staff_q()
                    )
                )
            )

        staff_function = canonical_staff_function(
            (self.request.query_params.get("staff_function") or "").strip()
        )
        if staff_function:
            if staff_function not in LtfStaffFunction.Function.values:
                queryset = queryset.none()
            else:
                queryset = queryset.filter(
                    Exists(
                        LtfStaffFunction.objects.filter(
                            member_id=OuterRef("pk"),
                            function=staff_function,
                        ).filter(current_staff_q())
                    )
                )

        club_id = self.request.query_params.get("club_id")
        if club_id:
            queryset = queryset.filter(club_id=club_id)

        ids_param = self.request.query_params.get("ids", "").strip()
        if ids_param:
            member_ids: list[int] = []
            for value in ids_param.split(","):
                value = value.strip()
                if not value:
                    continue
                try:
                    member_ids.append(int(value))
                except ValueError:
                    continue
            if member_ids:
                queryset = queryset.filter(id__in=member_ids)
            else:
                queryset = queryset.none()

        is_active_param = self.request.query_params.get("is_active", "").strip().lower()
        if is_active_param in {"1", "true", "yes"}:
            queryset = queryset.filter(is_active=True)
        elif is_active_param in {"0", "false", "no"}:
            queryset = queryset.filter(is_active=False)
        elif user.role in ["ltf_admin", "ltf_finance"]:
            # The list defaults to active members. An explicit inactive
            # filter must still be able to see the other rows.
            queryset = queryset.filter(is_active=True)

        search_value = self.request.query_params.get("q", "").strip()
        if search_value:
            queryset = queryset.filter(
                Q(first_name__icontains=search_value)
                | Q(last_name__icontains=search_value)
                | Q(email__icontains=search_value)
                | Q(ltf_licenseid__icontains=search_value)
                | Q(wt_licenseid__icontains=search_value)
                | Q(belt_rank__icontains=search_value)
            )

        if self.action == "list":
            queryset = _apply_member_issue_filter(
                queryset, self.request.query_params.get("issue")
            )

        from disciplinary.holds import OPEN_INVESTIGATION
        from disciplinary.models import DisciplinaryCase

        queryset = queryset.annotate(
            completed_transfer_count=Count(
                "transfers",
                filter=Q(transfers__status=MemberTransfer.Status.COMPLETED),
            ),
            under_investigation=Exists(
                DisciplinaryCase.objects.filter(
                    subject_member_id=OuterRef("pk"),
                    status__in=OPEN_INVESTIGATION,
                )
            ),
        )
        queryset = queryset.prefetch_related(
            Prefetch(
                "licenses",
                queryset=License.objects.filter(
                    status__in=[
                        License.Status.PENDING,
                        License.Status.ACTIVE,
                        License.Status.SUSPENDED,
                        License.Status.REVOKED,
                    ]
                )
                .select_related("license_type")
                .prefetch_related("order_items__order", "holds")
                .order_by("-year", "id"),
                to_attr="current_licenses_prefetched",
            ),
            Prefetch(
                "ltf_staff_functions",
                queryset=LtfStaffFunction.objects.filter(current_staff_q()).order_by(
                    "-started_on", "-id"
                ),
                to_attr="current_ltf_staff_rows",
            ),
        )
        from .user_accounts import ACCOUNT_STATES, annotate_account_state

        queryset = annotate_account_state(queryset)
        admin_of_home_club = Club.admins.through.objects.filter(
            club_id=OuterRef("club_id"),
            user_id=OuterRef("user_id"),
        )
        queryset = queryset.annotate(is_home_club_admin=Exists(admin_of_home_club))
        if self.action == "list":
            account = (self.request.query_params.get("account") or "").strip()
            if account in ACCOUNT_STATES:
                queryset = queryset.filter(account_state=account)
        ordering = self.request.query_params.get("ordering") if self.action == "list" else None
        allowed = {
            "name": ("last_name", "first_name", "id"),
            "club": ("club__name", "last_name", "first_name", "id"),
            "ltf_licenseid": ("ltf_licenseid", "last_name", "first_name", "id"),
            "wt_licenseid": ("wt_licenseid", "last_name", "first_name", "id"),
            "belt_rank": ("belt_rank", "last_name", "first_name", "id"),
            "is_active": ("is_active", "last_name", "first_name", "id"),
            "sex": ("sex", "last_name", "first_name", "id"),
            "date_of_birth": ("date_of_birth", "last_name", "first_name", "id"),
            "email": ("email", "last_name", "first_name", "id"),
            "account": ("account_state", "last_name", "first_name", "id"),
        }
        visible_clubs = measurement_club_ids(user)
        if visible_clubs:
            queryset = queryset.prefetch_related(
                Prefetch(
                    "team_memberships",
                    queryset=ClubTeamMembership.objects.filter(team__club_id__in=visible_clubs)
                    .select_related("team")
                    .order_by("team__name", "team_id"),
                    to_attr="club_team_rows",
                )
            )
        if self.action == "list" and visible_clubs:
            raw_teams = (self.request.query_params.get("teams") or "").strip()
            if raw_teams == "none":
                club_param = (self.request.query_params.get("club_id") or "").strip()
                apply_none = True
                if club_param:
                    try:
                        apply_none = int(club_param) in visible_clubs
                    except ValueError:
                        apply_none = False
                if apply_none:
                    on_current_team = ClubTeamMembership.objects.filter(
                        member_id=OuterRef("pk"),
                        team__club_id=OuterRef("club_id"),
                        team__club_id__in=visible_clubs,
                        team__archived_at__isnull=True,
                    )
                    queryset = queryset.filter(~Exists(on_current_team))
            elif raw_teams:
                team_ids = []
                for value in raw_teams.split(","):
                    try:
                        team_ids.append(int(value))
                    except ValueError:
                        continue
                if team_ids:
                    queryset = queryset.filter(
                        team_memberships__team_id__in=team_ids,
                        team_memberships__team__club_id__in=visible_clubs,
                    ).distinct()
                else:
                    queryset = queryset.none()
            queryset = annotate_latest_measurements(queryset, visible_clubs)
            raw_ordering = (ordering or "").strip()
            descending = raw_ordering.startswith("-")
            sort_key = raw_ordering[1:] if descending else raw_ordering
            measurement_fields = {"latest_weight": "latest_weight_kg", "latest_height": "latest_height_cm"}
            if sort_key in measurement_fields or sort_key == "teams":
                if sort_key == "teams":
                    queryset = queryset.annotate(
                        team_sort=Min(
                            "team_memberships__team__name",
                            filter=Q(team_memberships__team__club_id__in=visible_clubs),
                        )
                    )
                    field = F("team_sort")
                else:
                    field = F(measurement_fields[sort_key])
                directed = field.desc(nulls_last=True) if descending else field.asc(nulls_last=True)
                from accounts.desks import scope_to_active_club

                return scope_to_active_club(self.request, _with_card_verified(queryset), "club_id").order_by(
                    directed, "last_name", "first_name", "id"
                )
        from accounts.desks import scope_to_active_club

        return apply_list_ordering(
            scope_to_active_club(self.request, _with_card_verified(queryset), "club_id"),
            ordering,
            allowed=allowed,
            default=("last_name", "first_name", "id"),
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        user = getattr(self.request, "user", None)
        context["measurement_club_ids"] = measurement_club_ids(user)
        return context

    def destroy(self, request, *args, **kwargs):
        from .deletion import MemberDeleteBlocked, delete_member_if_allowed

        member = self.get_object()
        try:
            delete_member_if_allowed(member)
        except MemberDeleteBlocked as blocked:
            return Response(
                {"code": "member_delete_blocked", "blocks": blocked.blocks},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)

    def _is_coach(self, user) -> bool:
        return bool(user and user.is_authenticated and user.role == "coach")

    def _coach_update_allowed(self, request) -> bool:
        if not self._is_coach(request.user):
            return True
        payload_fields = set(request.data.keys())
        return bool(payload_fields) and payload_fields.issubset(self._COACH_ALLOWED_UPDATE_FIELDS)

    def _coach_update_forbidden_response(self):
        return Response(
            {"detail": "Not allowed. Coaches can only update belt rank."},
            status=status.HTTP_403_FORBIDDEN,
        )

    def update(self, request, *args, **kwargs):
        if not self._coach_update_allowed(request):
            return self._coach_update_forbidden_response()
        return super().update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        if not self._coach_update_allowed(request):
            return self._coach_update_forbidden_response()
        return super().partial_update(request, *args, **kwargs)

    @action(detail=False, methods=["get"], url_path="communication-languages")
    def communication_languages(self, request):
        from .member_language import language_rows_for

        rows = [
            {
                "id": member.id,
                "last_name": member.last_name,
                "first_name": member.first_name,
                "communication_language": member.communication_language or "",
            }
            for member in language_rows_for(request.user)
        ]
        return Response({"members": rows})

    @action(detail=True, methods=["put"], url_path="communication-language")
    def communication_language(self, request, pk=None):
        from .member_language import clean_language, may_edit_communication_language

        member = Member.objects.select_related("club").filter(pk=pk).first()
        if member is None or not may_edit_communication_language(request.user, member, request):
            return Response({"detail": "not_allowed"}, status=status.HTTP_403_FORBIDDEN)
        raw = request.data.get("communication_language", "")
        if str(raw or "").strip() and not clean_language(raw):
            return Response({"detail": "not_allowed"}, status=status.HTTP_400_BAD_REQUEST)
        member.communication_language = clean_language(raw)
        member.save(update_fields=["communication_language"])
        return Response(
            {
                "id": member.id,
                "last_name": member.last_name,
                "first_name": member.first_name,
                "communication_language": member.communication_language,
            }
        )

    @action(detail=True, methods=["put"], url_path="medico-outcome")
    def medico_outcome(self, request, pk=None):
        from datetime import date

        from .competing import may_set_competing, store_outcome
        from .serializers import MemberSerializer

        member = self.get_object()
        if not may_set_competing(request.user, member, request):
            return Response({"detail": "not_allowed"}, status=status.HTTP_403_FORBIDDEN)
        try:
            digit = int(request.data.get("digit"))
            examined = date.fromisoformat(str(request.data.get("examined_on") or "")[:10])
            year = int(request.data.get("reexam_year"))
        except (TypeError, ValueError):
            return Response({"detail": "not_allowed"}, status=status.HTTP_400_BAD_REQUEST)
        if digit not in (0, 1, 2, 3):
            return Response({"detail": "not_allowed"}, status=status.HTTP_400_BAD_REQUEST)
        store_outcome(member, digit, examined, year)
        return Response(MemberSerializer(member, context={"request": request}).data)

    def _staff_response(self, error: LtfStaffError):
        body = {"detail": error.detail}
        if error.fields:
            body["fields"] = error.fields
        return Response(body, status=error.status_code)

    def _staff_payload(self, data) -> dict:
        payload = {
            "member_id": data.get("member_id"),
            "first_name": data.get("first_name"),
            "last_name": data.get("last_name"),
            "email": data.get("email"),
            "sex": data.get("sex"),
            "date_of_birth": data.get("date_of_birth"),
            "function": data.get("function"),
            "started_on": data.get("started_on"),
            "ended_on": data.get("ended_on"),
            "user_id": data.get("user_id"),
            "username": data.get("username"),
            "create_login_role": data.get("create_login_role"),
            "license_year": data.get("license_year"),
        }
        if "club" in data:
            raw_club = data.get("club")
            if raw_club in (None, "", "null"):
                payload["club"] = None
            else:
                club = Club.objects.filter(id=raw_club).first()
                if club is None:
                    raise LtfStaffError("club_not_found")
                payload["club"] = club
        if data.get("license_type"):
            license_type = LicenseType.objects.filter(id=data.get("license_type")).first()
            if license_type is None:
                raise LtfStaffError("license_type_not_found")
            payload["license_type"] = license_type
        sex = payload.get("sex")
        if sex not in (None, "", Member.Sex.MALE, Member.Sex.FEMALE):
            raise LtfStaffError("invalid_sex")
        return payload

    def _serialize_member(self, member: Member):
        member = self.get_queryset().filter(pk=member.pk).first() or member
        return MemberSerializer(member, context=self.get_serializer_context()).data

    @action(detail=False, methods=["post"], url_path="ltf-staff")
    def create_ltf_staff(self, request):
        try:
            payload = self._staff_payload(request.data)
            with transaction.atomic():
                member, _meta = create_staff_member(
                    payload,
                    actor=request.user,
                    locale=request.data.get("locale"),
                )
        except LtfStaffError as error:
            return self._staff_response(error)
        return Response(self._serialize_member(member), status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["patch", "delete"], url_path="ltf-staff")
    def ltf_staff(self, request, pk=None):
        member = self.get_object()
        try:
            if request.method == "DELETE":
                with transaction.atomic():
                    result = delete_staff(member)
                return Response(result)
            payload = self._staff_payload(request.data)
            with transaction.atomic():
                member = update_staff_member(
                    member,
                    payload,
                    actor=request.user,
                    locale=request.data.get("locale"),
                )
        except LtfStaffError as error:
            return self._staff_response(error)
        return Response(self._serialize_member(member))

    @action(detail=True, methods=["post"], url_path="ltf-staff-license")
    def issue_ltf_staff_license(self, request, pk=None):
        member = self.get_object()
        try:
            license_type = LicenseType.objects.filter(id=request.data.get("license_type")).first()
            if license_type is None:
                raise LtfStaffError("license_type_not_found")
            with transaction.atomic():
                license_record = issue_staff_license(
                    member,
                    license_type=license_type,
                    year=request.data.get("year") or request.data.get("license_year"),
                    actor=request.user,
                )
        except LtfStaffError as error:
            return self._staff_response(error)
        return Response(
            {"id": license_record.id, "year": license_record.year, "status": license_record.status},
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"], url_path="revoke-ltf-staff-license")
    def revoke_ltf_staff_license(self, request, pk=None):
        member = self.get_object()
        try:
            with transaction.atomic():
                license_record = revoke_staff_license(
                    member,
                    actor=request.user,
                    reason=str(request.data.get("reason") or ""),
                )
        except LtfStaffError as error:
            return self._staff_response(error)
        return Response({"id": license_record.id, "status": license_record.status})

    def _is_grade_manager(self, user) -> bool:
        return user and user.is_authenticated and user.role in [
            "club_admin",
            "coach",
        ]

    def _is_photo_manager(self, user) -> bool:
        return user and user.is_authenticated and user.role in [
            "club_admin",
            "member",
        ]

    @action(detail=True, methods=["get"], url_path="license-card-preview")
    def license_card_preview(self, request, *args, **kwargs):
        member = self.get_object()
        license_id_raw = str(request.query_params.get("license_id") or "").strip()
        side = str(request.query_params.get("side") or "front").strip() or "front"
        license_record = None
        if license_id_raw:
            try:
                license_record = member.licenses.filter(id=int(license_id_raw)).first()
            except (TypeError, ValueError):
                license_record = None
        if license_record is None:
            license_record = resolve_printable_license(member)
        from disciplinary.holds import license_print_blocked, print_refusal_message

        if license_print_blocked(license_record):
            return Response(
                {"detail": print_refusal_message(), "code": "license_not_valid"},
                status=status.HTTP_409_CONFLICT,
            )
        version = resolve_published_standard_card_version()
        if version is None:
            return Response(
                {"detail": "No published license card template is available."},
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            preview_payload = build_preview_data(
                template_version=version,
                side=side,
                member_id=member.id,
                license_id=license_record.id if license_record else None,
                club_id=member.club_id,
                include_bleed_guide=False,
                include_safe_area_guide=False,
                request=request,
            )
        except CardRenderError as exc:
            return Response({"detail": exc.detail}, status=exc.status_code)
        active_side = preview_payload.get("active_side", "front")
        if str(request.query_params.get("output") or "").strip().lower() == "png":
            png = render_cached_card_png(
                preview_payload,
                cache_key=preview_cache_key(
                    preview_data=preview_payload,
                    template_updated_at=version.updated_at,
                ),
            )
            response = HttpResponse(png, content_type="image/png")
            response["Cache-Control"] = "private, no-store"
            return response
        return Response(
            {
                "template_version_id": preview_payload["template_version_id"],
                "template_id": preview_payload["template_id"],
                "template_name": version.template.name,
                "license_id": license_record.id if license_record else None,
                "active_side": active_side,
                "available_sides": preview_payload.get("available_sides", ["front"]),
                "side_summary": preview_payload.get("side_summary", {}),
                "card_format": preview_payload["card_format"],
                "render_metadata": preview_payload.get("render_metadata", {}),
            }
        )

    @action(detail=True, methods=["get"], url_path="license-history")
    def license_history(self, request, *args, **kwargs):
        member = self.get_object()
        queryset = (
            LicenseHistoryEvent.objects.select_related(
                "license",
                "license__license_type",
                "license__member",
                "club",
                "order",
                "payment",
                "actor",
            ).prefetch_related("license__order_items__order", "license__holds")
            .filter(member=member)
            .order_by("-event_at", "-id")
        )
        if _finance_only_view(request.user):
            queryset = queryset.filter(Q(order__isnull=False) | Q(payment__isnull=False))
        serializer = LicenseHistoryEventSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["get"], url_path="grade-history")
    def grade_history(self, request, *args, **kwargs):
        if _finance_only_view(request.user):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        member = self.get_object()
        queryset = (
            GradePromotionHistory.objects.select_related("club", "examiner_user")
            .filter(member=member)
            .order_by("-promotion_date", "-created_at")
        )
        serializer = GradePromotionHistorySerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["get"], url_path="club-transfers")
    def club_transfers(self, request, *args, **kwargs):
        from .transfers import TransferError, list_member_club_transfers

        member = self.get_object()
        try:
            return Response(list_member_club_transfers(user=request.user, member_id=member.id))
        except TransferError as error:
            return Response(error.payload, status=error.status_code)

    @action(detail=True, methods=["get"], url_path="history")
    def history(self, request, *args, **kwargs):
        member = self.get_object()
        license_queryset = (
            LicenseHistoryEvent.objects.select_related(
                "license",
                "license__license_type",
                "license__member",
                "club",
                "order",
                "payment",
                "actor",
            ).prefetch_related("license__order_items__order", "license__holds")
            .filter(member=member)
            .order_by("-event_at", "-id")
        )
        if _finance_only_view(request.user):
            license_queryset = license_queryset.filter(
                Q(order__isnull=False) | Q(payment__isnull=False)
            )
            grade_payload = []
            committee_payload = []
        else:
            grade_queryset = (
                GradePromotionHistory.objects.select_related("club", "examiner_user")
                .filter(member=member)
                .order_by("-promotion_date", "-created_at")
            )
            grade_payload = GradePromotionHistorySerializer(grade_queryset, many=True).data
            term_queryset = (
                CommitteeMandate.objects.select_related("committee", "committee__club")
                .filter(member=member)
                .order_by("-started_on", "-id")
            )
            committee_payload = CommitteeTermHistorySerializer(term_queryset, many=True).data

        return Response(
            {
                "member_id": member.id,
                "license_history": LicenseHistoryEventSerializer(
                    license_queryset, many=True
                ).data,
                "grade_history": grade_payload,
                "committee_history": committee_payload,
            }
        )

    @action(detail=True, methods=["post"], url_path="promote-grade")
    def promote_grade(self, request, *args, **kwargs):
        if not self._is_grade_manager(request.user):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)

        member = self.get_object()
        serializer = GradePromotionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        to_grade = serializer.validated_data["to_grade"]
        notes = serializer.validated_data.get("notes", "")
        proof_ref = serializer.validated_data.get("proof_ref", "")
        created_by = serializer.validated_data.get("created_by", "")
        metadata = serializer.validated_data.get("metadata", {}) or {}
        promotion_date = serializer.validated_data.get("promotion_date")
        exam_date = serializer.validated_data.get("exam_date")

        consent_user = member.user
        if (notes or proof_ref) and consent_user and not consent_user.consent_given:
            return Response(
                {"detail": "Member consent is required for storing grade notes/proof."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            history_entry = add_grade_promotion(
                member,
                actor=request.user if request.user.is_authenticated else None,
                to_grade=to_grade,
                notes=notes,
                proof_ref=proof_ref,
                created_by=created_by,
                promotion_date=promotion_date,
                exam_date=exam_date,
                metadata={
                    **metadata,
                    "consent_required": bool(notes or proof_ref),
                    "consent_confirmed": bool(consent_user and consent_user.consent_given),
                    "source": "member.promote_grade",
                },
            )
        except DjangoValidationError as exc:
            detail = (
                exc.message_dict
                if hasattr(exc, "message_dict")
                else exc.messages
                if hasattr(exc, "messages")
                else str(exc)
            )
            raise DRFValidationError(detail) from exc

        return Response(
            GradePromotionHistorySerializer(history_entry).data,
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=True,
        methods=["patch", "delete"],
        url_path=r"grade-history/(?P<history_id>[^/.]+)",
    )
    def update_grade_history(self, request, history_id=None, *args, **kwargs):
        if not self._is_grade_manager(request.user):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)

        member = self.get_object()
        history_entry = (
            GradePromotionHistory.objects.select_related("member")
            .filter(member=member, id=history_id)
            .first()
        )
        if not history_entry:
            return Response({"detail": "Grade history entry not found."}, status=status.HTTP_404_NOT_FOUND)

        if request.method == "DELETE":
            delete_grade_promotion(history_entry)
            return Response(status=status.HTTP_204_NO_CONTENT)

        serializer = GradePromotionUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        notes = serializer.validated_data.get("notes")
        proof_ref = serializer.validated_data.get("proof_ref")
        consent_user = member.user
        if (notes or proof_ref) and consent_user and not consent_user.consent_given:
            return Response(
                {"detail": "Member consent is required for storing grade notes/proof."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            updated_entry = update_grade_promotion(
                history_entry,
                to_grade=serializer.validated_data.get("to_grade"),
                promotion_date=serializer.validated_data.get("promotion_date"),
                exam_date=serializer.validated_data.get("exam_date"),
                proof_ref=proof_ref,
                notes=notes,
                created_by=serializer.validated_data.get("created_by"),
                metadata=serializer.validated_data.get("metadata"),
            )
        except DjangoValidationError as exc:
            detail = (
                exc.message_dict
                if hasattr(exc, "message_dict")
                else exc.messages
                if hasattr(exc, "messages")
                else str(exc)
            )
            raise DRFValidationError(detail) from exc

        return Response(GradePromotionHistorySerializer(updated_entry).data)

    @action(
        detail=True,
        methods=["get", "post", "delete"],
        url_path="profile-picture",
        parser_classes=[MultiPartParser, FormParser],
    )
    def profile_picture(self, request, *args, **kwargs):
        member = self.get_object()

        if request.method == "GET":
            serializer = MemberProfilePictureSerializer(member, context={"request": request})
            return Response(serializer.data)

        if not self._is_photo_manager(request.user):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)

        if request.method == "DELETE":
            if getattr(request.user, "minor_account", False):
                return Response({"detail": "minor_account_limited"}, status=status.HTTP_403_FORBIDDEN)
            clear_member_profile_picture(member, clear_consent_attestation=True)
            return Response(status=status.HTTP_204_NO_CONTENT)

        serializer = MemberProfilePictureUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            waiting = bool(getattr(request.user, "minor_account", False))
            updated_member = process_member_profile_picture(
                member,
                processed_image=serializer.validated_data["processed_image"],
                original_image=serializer.validated_data.get("original_image"),
                photo_edit_metadata=serializer.validated_data.get("photo_edit_metadata", {}),
                actor=request.user if request.user.is_authenticated else None,
                review=waiting,
            )
        except DjangoValidationError as exc:
            detail = (
                exc.message_dict
                if hasattr(exc, "message_dict")
                else exc.messages
                if hasattr(exc, "messages")
                else str(exc)
            )
            raise DRFValidationError(detail) from exc

        response_serializer = MemberProfilePictureSerializer(
            updated_member, context={"request": request}
        )
        payload = response_serializer.data
        if waiting:
            payload["review_pending"] = True
            return Response(payload, status=status.HTTP_202_ACCEPTED)
        return Response(payload, status=status.HTTP_201_CREATED)

    def _review_or_refuse(self, request, member):
        from .notices import can_decide

        if not can_decide(request, member):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        return None

    @action(detail=True, methods=["get", "post"], url_path="picture-review")
    def picture_review(self, request, *args, **kwargs):
        member = self.get_object()
        refused = self._review_or_refuse(request, member)
        if refused is not None:
            return refused
        if request.method == "GET":
            current = ""
            if member.profile_picture_processed or member.profile_picture_original:
                current = request.build_absolute_uri(f"/api/members/{member.id}/profile-picture/processed/")
            pending = ""
            if member.profile_picture_pending_processed:
                pending = request.build_absolute_uri(f"/api/members/{member.id}/picture-review/pending/")
            return Response(
                {
                    "id": member.id,
                    "first_name": member.first_name,
                    "last_name": member.last_name,
                    "current_url": current,
                    "pending_url": pending,
                    "face_check": face_check_for_review(member.photo_edit_metadata),
                }
            )
        decision = str(request.data.get("decision") or "").strip()
        reason = str(request.data.get("reason") or "").strip()[:500]
        from .notices import resolve_picture_notice
        from .services import approve_pending_profile_picture, clear_pending_profile_picture
        from ops.request_utils import write_ops_audit

        try:
            if decision == "approve":
                approve_pending_profile_picture(member, request.user)
            elif decision == "reject":
                clear_pending_profile_picture(member)
            else:
                return Response({"detail": "Choose approve or reject."}, status=status.HTTP_400_BAD_REQUEST)
        except DjangoValidationError as exc:
            raise DRFValidationError(getattr(exc, "messages", None) or str(exc)) from exc
        notice = resolve_picture_notice(member, request.user, decision, reason)
        if decision == "reject":
            from accounts.email_utils import send_picture_rejected_email
            from clubs.document_copy import document_language

            from .notices import open_picture_rejected_notice

            open_picture_rejected_notice(member, notice.reason)
            locale = document_language(request.data.get("locale"))
            child = member.user if getattr(member, "user_id", None) else None
            guardian = str(getattr(child, "guardian_notice_email", "") or "").strip()
            child_name = f"{member.first_name} {member.last_name}".strip()
            send_picture_rejected_email(
                to_email=guardian,
                language=locale,
                name=child_name,
                reason=notice.reason,
                member_id=member.id,
            )
        write_ops_audit(
            request,
            action="members.picture_review",
            target_type="member",
            target_id=member.id,
            message="Approved a profile picture." if decision == "approve" else "Rejected a profile picture.",
            metadata={"member_id": member.id, "club_id": member.club_id, "decision": decision},
        )
        return Response({"id": member.id, "decision": decision, "notice_id": notice.id})

    @action(detail=True, methods=["get"], url_path="picture-review/pending")
    def picture_review_pending(self, request, *args, **kwargs):
        member = self.get_object()
        refused = self._review_or_refuse(request, member)
        if refused is not None:
            return refused
        return self._stream_member_image_file(
            member=member,
            image_field=member.profile_picture_pending_processed,
            not_found_detail="No picture is waiting.",
            missing_detail="The waiting picture file is missing.",
            fallback_name=f"member-{member.id}-pending.jpg",
            as_attachment=False,
        )

    @action(detail=True, methods=["get"], url_path="profile-picture/download")
    def download_profile_picture(self, request, *args, **kwargs):
        member = self.get_object()
        return self._stream_member_image_file(
            member=member,
            image_field=member.profile_picture_processed or member.profile_picture_original,
            not_found_detail="Profile picture not found.",
            missing_detail="Profile picture file is missing.",
            fallback_name=f"member-{member.id}-profile.jpg",
            as_attachment=True,
        )

    @action(detail=True, methods=["get"], url_path="profile-picture/processed")
    def profile_picture_processed(self, request, *args, **kwargs):
        member = self.get_object()
        return self._stream_member_image_file(
            member=member,
            image_field=member.profile_picture_processed or member.profile_picture_original,
            not_found_detail="Profile picture not found.",
            missing_detail="Profile picture file is missing.",
            fallback_name=f"member-{member.id}-profile.jpg",
            as_attachment=False,
        )

    @action(detail=True, methods=["get"], url_path="profile-picture/thumbnail")
    def profile_picture_thumbnail(self, request, *args, **kwargs):
        member = self.get_object()
        return self._stream_member_image_file(
            member=member,
            image_field=(
                member.profile_picture_thumbnail
                or member.profile_picture_processed
                or member.profile_picture_original
            ),
            not_found_detail="Profile picture thumbnail not found.",
            missing_detail="Profile picture thumbnail file is missing.",
            fallback_name=f"member-{member.id}-profile-thumb.jpg",
            as_attachment=False,
        )

    def _stream_member_image_file(
        self,
        *,
        member: Member,
        image_field,
        not_found_detail: str,
        missing_detail: str,
        fallback_name: str,
        as_attachment: bool,
    ):
        if not image_field:
            return Response({"detail": not_found_detail}, status=status.HTTP_404_NOT_FOUND)

        try:
            image_field.open("rb")
        except FileNotFoundError:
            return Response({"detail": missing_detail}, status=status.HTTP_404_NOT_FOUND)

        response_name = Path(str(image_field.name or "")).name or fallback_name
        content_type = mimetypes.guess_type(response_name)[0] or "application/octet-stream"
        response = FileResponse(
            image_field,
            as_attachment=as_attachment,
            filename=response_name,
            content_type=content_type,
        )
        response["Cache-Control"] = "no-store"
        return response


def _ltf_medico_notices(notices):
    """LTF Admin sees a club medico reminder only when a competing athlete still needs the exam."""
    from clubmgmt.medico_reminder import reminder_rows
    from clubs.models import Club

    from .models import AdminNotice

    keep = []
    club_ids = {
        notice.club_id
        for notice in notices
        if notice.kind == AdminNotice.Kind.MEDICO_REMINDER and notice.club_id
    }
    clubs = {club.id: club for club in Club.objects.filter(pk__in=club_ids)}
    needed = {club_id for club_id, club in clubs.items() if reminder_rows(club)}
    for notice in notices:
        if notice.kind == AdminNotice.Kind.MEDICO_REMINDER and notice.club_id not in needed:
            continue
        keep.append(notice.id)
    return notices.filter(pk__in=keep)


def _notice_rows(notices):
    from .models import AdminNotice

    rows = []
    ordered = notices if isinstance(notices, list) else list(notices.order_by("-opened_at", "-id"))
    if isinstance(notices, list):
        ordered = sorted(notices, key=lambda notice: (notice.opened_at, notice.id), reverse=True)
    for notice in ordered:
        member = notice.member
        name = ""
        if member is not None:
            name = f"{member.last_name} {member.first_name}".strip()
        show_reason = notice.kind in {
            AdminNotice.Kind.MODULE_SWITCHED_OFF,
            AdminNotice.Kind.LICENSE_CANCELLATION_APPROVED,
            AdminNotice.Kind.LICENSE_CANCELLATION_DECLINED,
            AdminNotice.Kind.DISCIPLINARY_CLUB,
        }
        rows.append(
            {
                "id": notice.id,
                "kind": notice.kind,
                "member_id": notice.member_id,
                "name": name,
                "club_id": notice.club_id,
                "opened_at": notice.opened_at,
                "reason": notice.reason if show_reason else "",
                "module_id": notice.decision if notice.kind == AdminNotice.Kind.MODULE_SWITCHED_OFF else "",
                "case_id": notice.disciplinary_case_id,
            }
        )
    return rows


class AdminNoticeListView(APIView):
    """Open admin notices. Photo review is the first kind. Others can be added later."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        from accounts.desks import current_desk

        from .models import AdminNotice
        from .notices import MEDICO_REMINDER, PICTURE_REVIEW, member_rejection_notices, open_notices_for, reviewer_mode

        desk = current_desk()
        role = getattr(request.user, "role", None)
        finance_desk = desk == "ltf_finance" or (desk is None and role == "ltf_finance")
        if finance_desk and not getattr(request, "desk_read_only", False):
            from licenses.finance_attention import finance_attention_notices

            return Response(finance_attention_notices())
        disciplinary_desk = desk == "disciplinary"
        if disciplinary_desk:
            from disciplinary.access import operates_disciplinary_desk
            from disciplinary.notices import reviewer_notices

            if not operates_disciplinary_desk(request.user):
                notices = AdminNotice.objects.none()
            else:
                notices = reviewer_notices()
            return Response(_notice_rows(notices))
        if reviewer_mode(request) in {"decide_all", "decide_clubs"}:
            from clubmgmt.billing_reminder import sync_fee_notices_for

            from .notices import FEE_REMINDER

            mode = reviewer_mode(request)
            kinds = [
                PICTURE_REVIEW,
                MEDICO_REMINDER,
                AdminNotice.Kind.LICENSE_CANCELLATION_APPROVED,
                AdminNotice.Kind.LICENSE_CANCELLATION_DECLINED,
            ]
            if mode == "decide_clubs":
                sync_fee_notices_for(request)
                kinds.append(FEE_REMINDER)
                kinds.append(AdminNotice.Kind.MODULE_SWITCHED_OFF)
            notices = open_notices_for(request).filter(kind__in=kinds)
            if mode == "decide_all":
                notices = _ltf_medico_notices(notices)
                from disciplinary.access import operates_disciplinary_desk
                from disciplinary.notices import reviewer_notices

                if operates_disciplinary_desk(request.user):
                    notices = list(notices) + list(reviewer_notices())
                else:
                    notices = list(notices)
            elif mode == "decide_clubs":
                from disciplinary.access import club_committee_club_ids
                from disciplinary.notices import club_notices
                from accounts.desks import current_active_club

                club_ids = set()
                active = current_active_club()
                if active:
                    club_ids.add(active)
                club_ids.update(club_committee_club_ids(request.user, request))
                notices = list(notices) + list(club_notices(club_ids))
        else:
            notices = list(member_rejection_notices(request.user))
            from disciplinary.notices import subject_notices_for

            notices = notices + list(subject_notices_for(request.user))
        return Response(_notice_rows(notices))


class RewriteLtfLicensePrefixView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsLtfFinanceOrLtfAdmin]

    def get(self, request):
        return Response(rewrite_existing_lux_ltf_license_ids(apply=False))

    def post(self, request):
        return Response(rewrite_existing_lux_ltf_license_ids(apply=True))

