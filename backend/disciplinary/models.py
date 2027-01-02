from __future__ import annotations

import hashlib
from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.db import models
from django.db.models import Q

from licenses.fields import EncryptedTextField

from .storage import read_encrypted, store_encrypted

DEFAULT_DEFENSE_DAYS = 14
DEFAULT_REVOCATION_BAN_DAYS = 90
DEFAULT_APPEAL_DAYS = 14


def regulation_upload_to(instance, filename: str) -> str:
    suffix = Path(filename).suffix.lower()[:10] or ".pdf"
    return f"disciplinary/private/regulation/{uuid4().hex}{suffix}"


def document_upload_to(instance, filename: str) -> str:
    suffix = Path(filename).suffix.lower()[:10]
    return f"disciplinary/private/documents/{instance.case_id}/{uuid4().hex}{suffix}"


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class DisciplinarySettings(models.Model):
    """One row. Loaded with get_or_create, never a bare create."""

    defense_days = models.PositiveSmallIntegerField(default=DEFAULT_DEFENSE_DAYS)
    revocation_ban_days = models.PositiveSmallIntegerField(default=DEFAULT_REVOCATION_BAN_DAYS)
    appeal_days = models.PositiveSmallIntegerField(default=DEFAULT_APPEAL_DAYS)
    current_regulation = models.ForeignKey(
        "DisciplinaryRegulationVersion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        verbose_name = "Disciplinary settings"
        verbose_name_plural = "Disciplinary settings"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls) -> "DisciplinarySettings":
        row, _created = cls.objects.get_or_create(pk=1)
        return row

    def __str__(self) -> str:
        return "Disciplinary settings"


class DisciplinaryRegulationVersion(models.Model):
    version = models.PositiveIntegerField(unique=True)
    effective_on = models.DateField()
    file = models.FileField(upload_to=regulation_upload_to, blank=True)
    sha256 = models.CharField(max_length=64)
    is_current = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="disciplinary_regulation_versions",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-version", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["is_current"],
                condition=Q(is_current=True),
                name="disciplinary_one_current_regulation",
            ),
        ]

    def store_pdf(self, data: bytes, filename: str) -> None:
        store_encrypted(self.file, filename, data)
        self.sha256 = sha256_hex(data)

    def read_pdf(self) -> bytes:
        return read_encrypted(self.file)

    def __str__(self) -> str:
        return f"Regulation v{self.version}"


class DisciplinaryCase(models.Model):
    class Kind(models.TextChoices):
        DISCIPLINARY = "disciplinary", "Disciplinary"
        COMPLAINT = "complaint", "Complaint"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        NOTIFIED = "notified", "Notified"
        DEFENSE_OPEN = "defense_open", "Defense open"
        DEFENSE_CLOSED = "defense_closed", "Defense closed"
        DECIDED = "decided", "Decided"
        APPEAL_OPEN = "appeal_open", "Appeal open"
        APPEAL_DECIDED = "appeal_decided", "Appeal decided"
        CLOSED = "closed", "Closed"
        WITHDRAWN = "withdrawn", "Withdrawn"

    class ProposedSanction(models.TextChoices):
        NONE = "none", "None"
        SUSPENSION = "suspension", "Suspension"
        REVOCATION = "revocation", "Revocation"

    class Decision(models.TextChoices):
        NO_SANCTION = "no_sanction", "No sanction"
        SUSPENSION = "suspension", "Suspension"
        REVOCATION = "revocation", "Revocation"

    class AppealDecision(models.TextChoices):
        UPHELD = "upheld", "Upheld"
        VARIED = "varied", "Varied"
        OVERTURNED = "overturned", "Overturned"

    class BanMode(models.TextChoices):
        FIXED = "fixed", "Fixed days"
        OPEN_ENDED = "open_ended", "Until lifted by LTF"

    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.DISCIPLINARY)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    subject_member = models.ForeignKey(
        "members.Member",
        on_delete=models.PROTECT,
        related_name="disciplinary_cases",
    )
    subject_club = models.ForeignKey(
        "clubs.Club",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="disciplinary_cases",
    )
    complainant_member = models.ForeignKey(
        "members.Member",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="disciplinary_complaints",
    )
    complainant_person = models.ForeignKey(
        "clubmgmt.Person",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="disciplinary_complaints",
    )
    complainant_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="disciplinary_complaints",
    )
    opened_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="disciplinary_cases_opened",
    )
    opened_at = models.DateTimeField(auto_now_add=True)
    summary = EncryptedTextField(blank=True)
    proposed_sanction = models.CharField(
        max_length=20,
        choices=ProposedSanction.choices,
        default=ProposedSanction.NONE,
    )
    suspend_immediately = models.BooleanField(default=False)
    auto_suspend_after_defense = models.BooleanField(default=False)
    defense_days = models.PositiveSmallIntegerField(default=DEFAULT_DEFENSE_DAYS)
    defense_due_on = models.DateField(null=True, blank=True)
    notified_at = models.DateTimeField(null=True, blank=True)
    defense_closed_at = models.DateTimeField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    decision = models.CharField(max_length=20, choices=Decision.choices, blank=True)
    decision_reason = EncryptedTextField(blank=True)
    suspension_starts_on = models.DateField(null=True, blank=True)
    suspension_ends_on = models.DateField(null=True, blank=True)
    revocation_ban_until = models.DateField(null=True, blank=True)
    revocation_ban_mode = models.CharField(
        max_length=20,
        choices=BanMode.choices,
        default=BanMode.FIXED,
    )
    subject_ssn_key = models.CharField(max_length=64, blank=True)
    previous_ssn_keys = models.JSONField(default=list, blank=True)
    appeal_days = models.PositiveSmallIntegerField(default=DEFAULT_APPEAL_DAYS)
    appeal_due_on = models.DateField(null=True, blank=True)
    appeal_decision = models.CharField(max_length=20, choices=AppealDecision.choices, blank=True)
    appeal_decision_reason = EncryptedTextField(blank=True)
    appeal_decided_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    withdrawn_at = models.DateTimeField(null=True, blank=True)
    revocation_ban_days = models.PositiveSmallIntegerField(default=DEFAULT_REVOCATION_BAN_DAYS)
    guardian_email_missing = models.BooleanField(default=False)
    response_token_hash = models.CharField(max_length=64, blank=True)
    lifted_at = models.DateTimeField(null=True, blank=True)
    lifted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="disciplinary_sanctions_lifted",
    )
    lift_reason = EncryptedTextField(blank=True)
    regulation_version = models.ForeignKey(
        DisciplinaryRegulationVersion,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cases",
    )
    license = models.ForeignKey(
        "licenses.License",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="disciplinary_cases",
    )

    class Meta:
        ordering = ["-opened_at", "-id"]

    def __str__(self) -> str:
        return f"Case {self.pk} {self.kind} {self.status}"


class DisciplinaryParty(models.Model):
    class Role(models.TextChoices):
        SUBJECT = "subject", "Subject"
        GUARDIAN = "guardian", "Guardian"
        COMPLAINANT = "complainant", "Complainant"
        REVIEWER = "reviewer", "Reviewer"

    case = models.ForeignKey(DisciplinaryCase, on_delete=models.CASCADE, related_name="parties")
    role = models.CharField(max_length=20, choices=Role.choices)
    member = models.ForeignKey(
        "members.Member",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="disciplinary_parties",
    )
    person = models.ForeignKey(
        "clubmgmt.Person",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="disciplinary_parties",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="disciplinary_parties",
    )

    class Meta:
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.case_id} {self.role}"


class DisciplinaryDocument(models.Model):
    class Kind(models.TextChoices):
        NOTICE = "notice", "Notice"
        EVIDENCE = "evidence", "Evidence"
        DEFENSE = "defense", "Defense"
        APPEAL = "appeal", "Appeal"
        DECISION = "decision", "Decision"
        REGULATION_SNAPSHOT = "regulation_snapshot", "Regulation snapshot"

    case = models.ForeignKey(DisciplinaryCase, on_delete=models.CASCADE, related_name="documents")
    kind = models.CharField(max_length=32, choices=Kind.choices)
    file = models.FileField(upload_to=document_upload_to, blank=True)
    original_name = models.CharField(max_length=255, blank=True)
    sha256 = models.CharField(max_length=64)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="disciplinary_documents",
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def store_bytes(self, data: bytes, filename: str) -> None:
        store_encrypted(self.file, filename, data)
        self.original_name = Path(filename).name[:255]
        self.sha256 = sha256_hex(data)

    def read_bytes(self) -> bytes:
        return read_encrypted(self.file)

    def __str__(self) -> str:
        return f"{self.case_id} {self.kind}"


class DisciplinaryDefense(models.Model):
    """One current defense submission per case."""

    case = models.OneToOneField(DisciplinaryCase, on_delete=models.CASCADE, related_name="defense")
    text = EncryptedTextField(blank=True)
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="disciplinary_defenses",
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    on_behalf_of_minor = models.BooleanField(default=False)
    recorded_by_ltf = models.BooleanField(default=False)
    replacement_count = models.PositiveSmallIntegerField(default=0)

    def __str__(self) -> str:
        return f"Defense {self.case_id}"


class DisciplinaryAppeal(models.Model):
    """One current appeal per case."""

    case = models.OneToOneField(DisciplinaryCase, on_delete=models.CASCADE, related_name="appeal")
    text = EncryptedTextField(blank=True)
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="disciplinary_appeals",
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    on_behalf_of_minor = models.BooleanField(default=False)
    recorded_by_ltf = models.BooleanField(default=False)
    replacement_count = models.PositiveSmallIntegerField(default=0)

    def __str__(self) -> str:
        return f"Appeal {self.case_id}"


class LicenseHold(models.Model):
    """One sanction hold. Ordering and the public verify page read this plus License.status."""

    class Kind(models.TextChoices):
        PROVISIONAL_SUSPENSION = "provisional_suspension", "Provisional suspension"
        SUSPENSION = "suspension", "Suspension"
        REVOCATION = "revocation", "Revocation"

    member = models.ForeignKey("members.Member", on_delete=models.CASCADE, related_name="license_holds")
    license = models.ForeignKey(
        "licenses.License",
        on_delete=models.CASCADE,
        related_name="holds",
    )
    case = models.ForeignKey(DisciplinaryCase, on_delete=models.CASCADE, related_name="holds")
    kind = models.CharField(max_length=32, choices=Kind.choices)
    ssn_key = models.CharField(max_length=64, blank=True)
    starts_on = models.DateField()
    ends_on = models.DateField(null=True, blank=True)
    lifted_at = models.DateTimeField(null=True, blank=True)
    lifted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="license_holds_lifted",
    )
    lift_reason = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-starts_on", "-id"]

    def __str__(self) -> str:
        return f"Hold {self.kind} {self.license_id}"


class DisciplinaryCaseEvent(models.Model):
    """Case history. The reason is stored; the social security number is not."""

    class Action(models.TextChoices):
        OPENED = "opened", "Opened"
        LIFTED = "lifted", "Lifted"
        BAN_CLOSED = "ban_closed", "Ban closed"
        SSN_ATTACHED = "ssn_attached", "SSN key attached"

    case = models.ForeignKey(DisciplinaryCase, on_delete=models.CASCADE, related_name="events")
    action = models.CharField(max_length=20, choices=Action.choices)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="disciplinary_case_events",
    )
    reason = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.case_id} {self.action}"
