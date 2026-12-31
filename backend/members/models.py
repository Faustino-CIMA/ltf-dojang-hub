from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from typing import TYPE_CHECKING, cast

from clubs.models import Club
from licenses.fields import EncryptedTextField


class MemberQuerySet(models.QuerySet):
    def parked(self):
        return self.filter(import_status="parked")


class ActiveMemberManager(models.Manager.from_queryset(MemberQuerySet)):
    """Hide parked imports from clubs, licenses, counts, and every other list."""

    def get_queryset(self):
        return super().get_queryset().exclude(import_status="parked")


class Member(models.Model):
    class Sex(models.TextChoices):
        MALE = "M", _("Male")
        FEMALE = "F", _("Female")

    class ImportStatus(models.TextChoices):
        ACTIVE = "active", _("Active")
        PARKED = "parked", _("Parked")

    class LicenseRole(models.TextChoices):
        ATHLETE = "Athlete", _("Athlete")
        COACH = "Coach", _("Coach")
        REFEREE = "Referee", _("Referee")
        OFFICIAL = "Official", _("Official")
        DOCTOR = "Doctor", _("Doctor")
        PHYSIOTHERAPIST = "Physiotherapist", _("Physiotherapist")
        VOLUNTEER = "Volunteer", _("Volunteer")
        STAFF = "Staff", _("Staff")
        MEDIA = "Media", _("Media")
        FAN = "Fan", _("Fan")

    @classmethod
    def canonicalize_license_role(cls, value) -> str:
        raw = str(value or "").strip()
        if not raw:
            return ""
        collapsed = " ".join(raw.lower().replace("_", " ").replace("-", " ").split())
        lookup = {str(choice.value).lower(): str(choice.value) for choice in cls.LicenseRole}
        return lookup.get(collapsed, "")

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="member_profile",
    )
    # Empty for LTF staff who are not in a club. A club member may also hold a staff function.
    club = models.ForeignKey(
        Club,
        on_delete=models.PROTECT,
        related_name="members",
        null=True,
        blank=True,
    )
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    # Everyday name. Not compared with the card and not locked by verification.
    usual_name = models.CharField(max_length=150, blank=True)
    # Blank only while the import is parked. A resolved member is male or female.
    sex = models.CharField(max_length=1, choices=Sex.choices, blank=True, default=Sex.MALE)
    import_status = models.CharField(
        max_length=16,
        choices=ImportStatus.choices,
        default=ImportStatus.ACTIVE,
    )
    # Comma-wrapped reason codes, for example ",no_club,gender_blank,".
    park_reason = models.CharField(max_length=160, blank=True)
    park_club_text = models.CharField(max_length=255, blank=True)
    park_detail = models.JSONField(default=dict, blank=True)
    email = models.EmailField(blank=True)
    # Blank means emails use the club language. en, fr, de, or lb once chosen.
    communication_language = models.CharField(max_length=8, blank=True, default="")
    wt_licenseid = models.CharField(max_length=20, blank=True)
    ltf_licenseid = models.CharField(max_length=20, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    belt_rank = models.CharField(max_length=100, blank=True)
    primary_license_role = models.CharField(
        max_length=32,
        choices=LicenseRole.choices,
        blank=True,
    )
    secondary_license_role = models.CharField(
        max_length=32,
        choices=LicenseRole.choices,
        blank=True,
    )
    profile_picture_original = models.ImageField(
        upload_to="members/profile_pictures/original/",
        null=True,
        blank=True,
    )
    profile_picture_processed = models.ImageField(
        upload_to="members/profile_pictures/processed/",
        null=True,
        blank=True,
    )
    profile_picture_thumbnail = models.ImageField(
        upload_to="members/profile_pictures/thumbnails/",
        null=True,
        blank=True,
    )
    profile_picture_pending_processed = models.ImageField(
        upload_to="members/profile_pictures/pending/",
        null=True,
        blank=True,
    )
    profile_picture_pending_thumbnail = models.ImageField(
        upload_to="members/profile_pictures/pending_thumbnails/",
        null=True,
        blank=True,
    )
    photo_edit_metadata = models.JSONField(default=dict, blank=True)
    photo_consent_attested_at = models.DateTimeField(null=True, blank=True)
    photo_consent_attested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="photo_consent_attestations",
    )
    is_active = models.BooleanField(default=True)
    is_competing = models.BooleanField(default=False)
    is_demo = models.BooleanField(
        default=False,
        help_text="Marks a fictional member created for the separate demo app.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ActiveMemberManager()
    all_objects = models.Manager.from_queryset(MemberQuerySet)()

    @classmethod
    def from_db(cls, db, field_names, values):
        instance = super().from_db(db, field_names, values)
        from accounts.offices import remember_loaded_user

        remember_loaded_user(instance, field_names)
        return instance

    class Meta:
        # The filtered manager is the default, so lists and counts skip parked
        # people. The base manager stays unfiltered: Django uses it to update
        # and delete a row, and a filtered base manager cannot see a parked one.
        default_manager_name = "objects"
        base_manager_name = "all_objects"
        indexes = [
            models.Index(fields=["club", "is_active"], name="member_club_active_idx"),
            models.Index(
                fields=["club", "last_name", "first_name"],
                name="member_club_name_idx",
            ),
            models.Index(
                fields=["import_status", "last_name", "first_name"],
                name="member_park_name_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(import_status="parked") | models.Q(sex__in=["M", "F"]),
                name="member_sex_required_unless_parked",
            ),
            models.CheckConstraint(
                condition=~models.Q(import_status="parked") | models.Q(is_active=False),
                name="member_parked_stays_inactive",
            ),
            models.CheckConstraint(
                condition=models.Q(secondary_license_role="")
                | ~models.Q(primary_license_role=""),
                name="member_secondary_role_requires_primary",
            ),
            models.CheckConstraint(
                condition=models.Q(primary_license_role="")
                | ~models.Q(primary_license_role=models.F("secondary_license_role")),
                name="member_primary_secondary_role_must_differ",
            ),
            models.UniqueConstraint(
                fields=["wt_licenseid"],
                condition=~models.Q(wt_licenseid=""),
                name="member_unique_nonblank_wt_licenseid",
            ),
            models.UniqueConstraint(
                fields=["ltf_licenseid"],
                condition=~models.Q(ltf_licenseid=""),
                name="member_unique_nonblank_ltf_licenseid",
            ),
        ]

    @staticmethod
    def normalize_first_name(value) -> str:
        first_name_value = str(value or "").strip()
        if not first_name_value:
            return ""
        formatted_words = []
        for word in first_name_value.split():
            if "-" in word:
                formatted_words.append("-".join(part.capitalize() for part in word.split("-")))
            else:
                formatted_words.append(word.capitalize())
        return " ".join(formatted_words)

    @staticmethod
    def normalize_last_name(value) -> str:
        last_name_value = str(value or "").strip()
        if not last_name_value:
            return ""
        formatted_words = []
        for word in last_name_value.split():
            if "-" in word:
                formatted_words.append("-".join(part.upper() for part in word.split("-")))
            else:
                formatted_words.append(word.upper())
        return " ".join(formatted_words)

    @staticmethod
    def normalize_license_id(value) -> str:
        """Trim and uppercase a license id. The prefix and the rest of the id stay as written."""
        return str(value or "").strip().upper()

    def clean(self):
        from members.person_data import member_identity_errors, raise_if

        self.wt_licenseid = self.normalize_license_id(self.wt_licenseid)
        self.ltf_licenseid = self.normalize_license_id(self.ltf_licenseid)
        errors = {}
        if self.wt_licenseid and self._license_id_taken("wt_licenseid", self.wt_licenseid):
            errors["wt_licenseid"] = _("WT license ID must be unique.")
        if self.ltf_licenseid and self._license_id_taken("ltf_licenseid", self.ltf_licenseid):
            errors["ltf_licenseid"] = _("LTF license ID must be unique.")
        if errors:
            raise ValidationError(errors)
        raise_if(member_identity_errors(self))

    def _license_id_taken(self, field: str, value: str) -> bool:
        queryset = Member.all_objects.filter(**{field: value})
        if self.pk:
            queryset = queryset.exclude(pk=self.pk)
        return queryset.exists()

    def _normalized_license_update_fields(self, update_fields):
        extra = []
        for name in ("wt_licenseid", "ltf_licenseid"):
            current = getattr(self, name, "") or ""
            normalized = self.normalize_license_id(current)
            if normalized != current:
                setattr(self, name, normalized)
                extra.append(name)
        if update_fields is None or not extra:
            return update_fields
        fields = list(update_fields)
        for name in extra:
            if name not in fields:
                fields.append(name)
        return fields

    def save(self, *args, **kwargs):
        from members.person_data import member_contact_errors, raise_if, should_check

        # Normalize names for consistent display/searching.
        self.first_name = self.normalize_first_name(self.first_name)
        self.last_name = self.normalize_last_name(self.last_name)
        kwargs["update_fields"] = self._normalized_license_update_fields(kwargs.get("update_fields"))
        identity = ("first_name", "last_name", "usual_name", "email")
        if should_check(self, identity, kwargs.get("update_fields")):
            raise_if(member_contact_errors(self))
            if self.email:
                self.email = str(self.email).strip().lower()
                update_fields = kwargs.get("update_fields")
                if update_fields is not None and "email" not in update_fields:
                    kwargs["update_fields"] = [*update_fields, "email"]
        primary_role = self.canonicalize_license_role(self.primary_license_role)
        if primary_role:
            self.primary_license_role = primary_role
        secondary_role = self.canonicalize_license_role(self.secondary_license_role)
        if secondary_role:
            self.secondary_license_role = secondary_role
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.first_name} {self.last_name}"


class LtfStaffFunction(models.Model):
    """A dated LTF job. It can sit on a club member or on someone with no club."""

    class Function(models.TextChoices):
        SECRETARY = "secretary", _("Secretary")
        COACH = "coach", _("LTF Coach")
        MEDIC = "medic", _("LTF Medic")
        MEDIA = "media", _("LTF Media")
        OTHER = "other", _("Other staff")

    member = models.ForeignKey(
        Member,
        on_delete=models.CASCADE,
        related_name="ltf_staff_functions",
    )
    function = models.CharField(max_length=32, choices=Function.choices)
    started_on = models.DateField(null=True, blank=True)
    # Exclusive end, matching committee terms: the function is held while day < ended_on.
    ended_on = models.DateField(null=True, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recorded_ltf_staff_functions",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-started_on", "-id"]
        indexes = [
            models.Index(fields=["member", "ended_on"], name="ltf_staff_member_end_idx"),
        ]

    def clean(self):
        if self.started_on and self.ended_on and self.ended_on < self.started_on:
            raise ValidationError({"ended_on": _("End must be on or after the start.")})

    def __str__(self):
        return f"{self.member} · {self.function}"


class MemberLicenseIdCounter(models.Model):
    class Prefix(models.TextChoices):
        LUX = "LUX", _("LUX")
        LTF = "LTF", _("LTF")

    prefix = models.CharField(max_length=8, choices=Prefix.choices, unique=True)
    next_value = models.PositiveBigIntegerField(default=1)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.prefix} -> {self.next_value}"


class GradePromotionHistory(models.Model):
    member = models.ForeignKey(
        Member, on_delete=models.CASCADE, related_name="grade_history"
    )
    club = models.ForeignKey(
        Club, on_delete=models.PROTECT, related_name="grade_history"
    )
    examiner_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="examined_grade_promotions",
    )
    from_grade = models.CharField(max_length=100, blank=True)
    to_grade = models.CharField(max_length=100)
    promotion_date = models.DateField(default=timezone.localdate)
    exam_date = models.DateField(null=True, blank=True)
    proof_ref = models.CharField(max_length=255, blank=True)
    notes = models.TextField(blank=True)
    created_by = models.CharField(max_length=255, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-promotion_date", "-created_at"]
        indexes = [
            models.Index(fields=["member", "-promotion_date"]),
            models.Index(fields=["club", "-promotion_date"]),
        ]

    if TYPE_CHECKING:
        objects: models.Manager
        member_id: int | None
        club_id: int | None

    def clean(self):
        member_id = cast(int | None, getattr(self, "member_id", None))
        club_id = cast(int | None, getattr(self, "club_id", None))
        member_club_id = cast(
            int | None, getattr(getattr(self, "member", None), "club_id", None)
        )

        if (
            member_id
            and club_id
            and member_club_id is not None
            and member_club_id != club_id
        ):
            raise ValidationError(_("Member does not belong to this club."))
        if self.exam_date and self.exam_date > self.promotion_date:
            raise ValidationError(_("Exam date cannot be after promotion date."))
        if member_id and self._state.adding:
            latest = (
                GradePromotionHistory.objects.filter(member_id=member_id)
                .order_by("-promotion_date", "-created_at")
                .first()
            )
            if latest and self.promotion_date < latest.promotion_date:
                raise ValidationError(
                    _(
                        "Promotion date cannot be earlier than the latest recorded promotion date."
                    )
                )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(_("Grade promotion history is append-only."))

    def __str__(self):
        return f"{self.member} · {self.from_grade} -> {self.to_grade}"


class MemberTransfer(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        COMPLETED = "completed", "Completed"
        REJECTED = "rejected", "Rejected"
        CANCELLED = "cancelled", "Cancelled"

    member = models.ForeignKey(
        Member, on_delete=models.SET_NULL, related_name="transfers", null=True, blank=True
    )
    from_club = models.ForeignKey(
        Club, on_delete=models.PROTECT, related_name="outgoing_member_transfers"
    )
    to_club = models.ForeignKey(
        Club, on_delete=models.PROTECT, related_name="incoming_member_transfers"
    )
    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="initiated_member_transfers",
    )
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="decided_member_transfers",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    fee_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    fee_currency = models.CharField(max_length=3, default="EUR")
    note = models.TextField(blank=True)
    ltf_notified = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "-created_at"], name="mtr_status_created_idx"),
            models.Index(fields=["from_club", "status"], name="mtr_from_status_idx"),
            models.Index(fields=["to_club", "status"], name="mtr_to_status_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["member"],
                condition=models.Q(status="pending"),
                name="unique_pending_member_transfer",
            ),
            models.CheckConstraint(
                condition=~models.Q(from_club=models.F("to_club")),
                name="member_transfer_clubs_must_differ",
            ),
        ]

    def __str__(self):
        return f"{self.member} {self.from_club} -> {self.to_club} ({self.status})"


class MemberTransferMessage(models.Model):
    transfer = models.ForeignKey(
        MemberTransfer, on_delete=models.CASCADE, related_name="messages"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="member_transfer_messages",
    )
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Message on transfer {self.transfer_id}"


class AdminNotice(models.Model):
    """One open item for an admin. Other tasks can add a kind later."""

    class Kind(models.TextChoices):
        PICTURE_REVIEW = "picture_review", _("Picture review")
        PICTURE_REJECTED = "picture_rejected", _("Picture rejected")
        MEDICO_EXAM = "medico_exam", _("Medico exam")
        MEDICO_REMINDER = "medico_reminder", _("Medico reminder")
        FEE_REMINDER = "fee_reminder", _("Fee reminder")
        MODULE_SWITCHED_OFF = "module_switched_off", _("Module switched off")
        LICENSE_CANCELLATION_APPROVED = "license_cancellation_approved", _("License cancellation approved")
        LICENSE_CANCELLATION_DECLINED = "license_cancellation_declined", _("License cancellation declined")
        DISCIPLINARY_REVIEW = "disciplinary_review", _("Disciplinary review")
        DISCIPLINARY_SUBJECT = "disciplinary_subject", _("Disciplinary notice")
        DISCIPLINARY_CLUB = "disciplinary_club", _("Disciplinary club notice")

    kind = models.CharField(max_length=40, choices=Kind.choices)
    club = models.ForeignKey(
        Club,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="admin_notices",
    )
    member = models.ForeignKey(
        Member,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="admin_notices",
    )
    opened_at = models.DateTimeField(default=timezone.now)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="admin_notices_resolved",
    )
    decision = models.CharField(max_length=20, blank=True)
    reason = models.TextField(blank=True)
    disciplinary_case = models.ForeignKey(
        "disciplinary.DisciplinaryCase",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="admin_notices",
    )

    class Meta:
        ordering = ["-opened_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["member", "kind"],
                condition=models.Q(resolved_at__isnull=True, disciplinary_case__isnull=True),
                name="one_open_admin_notice_per_member_kind",
            ),
            models.UniqueConstraint(
                fields=["disciplinary_case", "kind"],
                condition=models.Q(resolved_at__isnull=True, disciplinary_case__isnull=False),
                name="one_open_disciplinary_notice_per_case_kind",
            ),
        ]


class MemberVerification(models.Model):
    """One verification row. No card image and no social security number."""

    class Status(models.TextChoices):
        UNVERIFIED = "unverified", _("Unverified")
        VERIFIED = "verified", _("Verified")

    class Method(models.TextChoices):
        CARD = "card", _("Card check")
        MANUAL = "manual", _("Manual")

    member = models.OneToOneField(
        Member,
        on_delete=models.CASCADE,
        related_name="verification",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.UNVERIFIED,
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="member_verifications",
    )
    method = models.CharField(max_length=20, blank=True)
    locked_fields = models.JSONField(default=list, blank=True)

    def __str__(self) -> str:
        return f"{self.member_id} {self.status}"


class MemberVerificationEvent(models.Model):
    """Who verified or unlocked a member. The social security number is not stored."""

    class Action(models.TextChoices):
        VERIFY = "verify", _("Verify")
        UNLOCK = "unlock", _("Unlock")

    member = models.ForeignKey(
        Member,
        on_delete=models.CASCADE,
        related_name="verification_events",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="member_verification_events",
    )
    action = models.CharField(max_length=20, choices=Action.choices)
    reason = models.TextField(blank=True)
    fields = models.JSONField(default=list, blank=True)
    old_first_name = models.CharField(max_length=150, blank=True)
    new_first_name = models.CharField(max_length=150, blank=True)
    old_last_name = models.CharField(max_length=150, blank=True)
    new_last_name = models.CharField(max_length=150, blank=True)
    old_date_of_birth = models.DateField(null=True, blank=True)
    new_date_of_birth = models.DateField(null=True, blank=True)
    old_sex = models.CharField(max_length=1, blank=True)
    new_sex = models.CharField(max_length=1, blank=True)
    ssn_changed = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["member", "-created_at"], name="member_verif_event_member"),
        ]


class VerificationChallenge(models.Model):
    """A one-time desktop code. The raw token is not stored, and neither is a card image."""

    member = models.ForeignKey(
        Member,
        on_delete=models.CASCADE,
        related_name="verification_challenges",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verification_challenges",
    )
    session_key = models.CharField(max_length=128, blank=True)
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=["member", "session_key"], name="member_verif_chal_session"),
        ]


class ClubDataExportJob(models.Model):
    """A prepared club data file. The PDF is built in the background."""

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    club = models.ForeignKey("clubs.Club", on_delete=models.CASCADE, related_name="data_export_jobs")
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="data_export_jobs",
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.QUEUED)
    progress = models.PositiveSmallIntegerField(default=0)
    file_format = models.CharField(max_length=8)
    locale = models.CharField(max_length=8, default="en")
    sheets = models.JSONField(default=list)
    artifact = models.FileField(upload_to="club-data-exports/%Y/%m/", blank=True)
    error_detail = models.CharField(max_length=240, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class ClubDataImportUpload(models.Model):
    """A private club file waiting to be checked. It is not a committed import."""

    club = models.ForeignKey("clubs.Club", on_delete=models.CASCADE, related_name="data_import_uploads")
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="data_import_uploads",
    )
    stored = models.FileField(upload_to="club-data-imports/%Y/%m/")
    original_name = models.CharField(max_length=180, blank=True)
    file_format = models.CharField(max_length=8)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class ClubDataSavedMapping(models.Model):
    """A column mapping remembered for one club and one header shape."""

    club = models.ForeignKey("clubs.Club", on_delete=models.CASCADE, related_name="data_import_mappings")
    name = models.CharField(max_length=80)
    sheet_key = models.CharField(max_length=32)
    headers = models.JSONField(default=list)
    mapping = models.JSONField(default=dict)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="data_import_mappings",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class ClubDataImportBatch(models.Model):
    """One saved import. Undo can run once, for 72 hours, and never deletes a grade."""

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    club = models.ForeignKey("clubs.Club", on_delete=models.CASCADE, related_name="data_import_batches")
    upload = models.ForeignKey(
        "members.ClubDataImportUpload",
        on_delete=models.CASCADE,
        related_name="batches",
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="data_import_batches",
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.QUEUED)
    rows_done = models.PositiveIntegerField(default=0)
    rows_total = models.PositiveIntegerField(default=0)
    counts = models.JSONField(default=dict)
    late_errors = models.JSONField(default=list)
    snapshot = EncryptedTextField(blank=True)

    def read_snapshot(self) -> list:
        import json

        raw = self.snapshot
        if not raw:
            return []
        if isinstance(raw, list):
            return raw
        try:
            loaded = json.loads(raw)
        except (TypeError, ValueError):
            return []
        return loaded if isinstance(loaded, list) else []

    def store_snapshot(self, rows: list) -> None:
        import json

        self.snapshot = json.dumps(rows, default=str) if rows else ""
    mapping = models.JSONField(default=dict)
    actions = models.JSONField(default=dict)
    grades_included = models.BooleanField(default=False)
    numbers_included = models.BooleanField(default=False)
    error_detail = models.CharField(max_length=240, blank=True)
    undone_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
