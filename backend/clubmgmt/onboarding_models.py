import secrets
import uuid
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import models
from django.db.models import Q
from django.utils import timezone

from licenses.fields import EncryptedTextField, MissingFernetKey, decrypt_bytes, encrypt_bytes


def rules_upload_to(instance, filename: str) -> str:
    return f"club-onboarding/rules/{instance.club_id}/{filename}"


class ClubOnboardingSettings(models.Model):
    class Requirement(models.TextChoices):
        HIDDEN = "hidden", "Hidden"
        OPTIONAL = "optional", "Optional"
        REQUIRED = "required", "Required"

    club = models.OneToOneField("clubs.Club", on_delete=models.CASCADE, related_name="onboarding_settings")
    public_link_enabled = models.BooleanField(default=False)
    invites_enabled = models.BooleanField(default=False)
    equipment_note = models.TextField(blank=True)
    photo_requirement = models.CharField(
        max_length=16,
        choices=Requirement.choices,
        default=Requirement.OPTIONAL,
    )
    medico_requirement = models.CharField(
        max_length=16,
        choices=Requirement.choices,
        default=Requirement.OPTIONAL,
    )
    show_membership_fees = models.BooleanField(default=True)
    show_license_fee = models.BooleanField(default=True)
    club_rules_enabled = models.BooleanField(default=False)
    link_token = models.CharField(max_length=64, unique=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.link_token:
            self.link_token = secrets.token_urlsafe(32)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"Onboarding {self.club_id}"


class ClubRulesVersion(models.Model):
    club = models.ForeignKey("clubs.Club", on_delete=models.CASCADE, related_name="rules_versions")
    version = models.PositiveIntegerField()
    effective_on = models.DateField()
    file = models.FileField(upload_to=rules_upload_to, blank=True)
    url = models.URLField(max_length=500, blank=True)
    sha256 = models.CharField(max_length=64)
    is_current = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="club_rules_versions",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-version", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["club", "version"], name="clubmgmt_rules_version_uniq"),
            models.UniqueConstraint(
                fields=["club"],
                condition=Q(is_current=True),
                name="clubmgmt_one_current_rules",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.club_id} v{self.version}"


class JoinInvite(models.Model):
    """One-time join link. Only the hash of the token is stored."""

    club = models.ForeignKey("clubs.Club", on_delete=models.CASCADE, related_name="join_invites")
    token_hash = models.CharField(max_length=64, unique=True)
    email = models.EmailField(blank=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="join_invites_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]


def _private_path(instance, kind: str, filename: str) -> str:
    suffix = Path(filename).suffix.lower()[:10]
    return f"club-onboarding/private/{instance.storage_key}/{kind}{suffix}"


def medico_upload(instance, filename: str) -> str:
    return _private_path(instance, "medico", filename)


def signature_upload(instance, filename: str) -> str:
    return _private_path(instance, "signature", filename)


def pdf_upload(instance, filename: str) -> str:
    return _private_path(instance, "pdf", filename)


def photo_upload(instance, filename: str) -> str:
    return _private_path(instance, "photo", filename)


class OnboardingRetention(models.Model):
    """One row. How long an untouched submission waits before it is deleted."""

    purge_after_days = models.PositiveIntegerField(default=30)

    @classmethod
    def load(cls) -> "OnboardingRetention":
        row, _created = cls.objects.get_or_create(pk=1, defaults={"purge_after_days": 30})
        return row

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)


class OnboardingSubmission(models.Model):
    """Waiting application. Not a member, family, person, or login."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        WITHDRAWN = "withdrawn", "Withdrawn"

    club = models.ForeignKey("clubs.Club", on_delete=models.CASCADE, related_name="onboarding_submissions")
    storage_key = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    filed_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_reason = models.CharField(max_length=255, blank=True)
    ssn_country = models.CharField(max_length=2, blank=True)
    social_security_number = EncryptedTextField(blank=True)
    # HMAC of country plus compact number. Empty when the application has no number.
    ssn_key = models.CharField(max_length=64, blank=True)
    health_answers = EncryptedTextField(blank=True)
    medical_summary = EncryptedTextField(blank=True)
    audit_payload = EncryptedTextField(blank=True)
    medico_file = models.FileField(upload_to=medico_upload, blank=True)
    signature_file = models.FileField(upload_to=signature_upload, blank=True)
    photo_file = models.FileField(upload_to=photo_upload, blank=True)
    pdf_file = models.FileField(upload_to=pdf_upload, blank=True)
    pdf_sha256 = models.CharField(max_length=64, blank=True)
    regenerated_at = models.DateTimeField(null=True, blank=True)
    application = models.JSONField(blank=True, default=dict)

    class Meta:
        ordering = ["-filed_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["ssn_key"],
                condition=Q(status__in=["pending", "approved"]) & ~Q(ssn_key=""),
                name="clubmgmt_submission_one_ssn",
            )
        ]

    def save(self, *args, **kwargs):
        from licenses.fields import _get_fernets

        if not _get_fernets():
            raise MissingFernetKey()
        super().save(*args, **kwargs)

    def store_medico(self, data: bytes, name: str = "medico.bin") -> None:
        self._store_encrypted(self.medico_file, "medico", name, data)

    def store_signature(self, data: bytes, name: str = "signature.bin") -> None:
        self._store_encrypted(self.signature_file, "signature", name, data)

    def store_pdf(self, data: bytes, name: str = "enrolment.pdf") -> None:
        self._store_encrypted(self.pdf_file, "pdf", name, data)

    def read_pdf(self) -> bytes:
        return self._read_encrypted(self.pdf_file)

    def read_medico(self) -> bytes:
        return self._read_encrypted(self.medico_file)

    def read_signature(self) -> bytes:
        return self._read_encrypted(self.signature_file)

    def wipe_sensitive(self, reason: str = "") -> None:
        """Drop the secrets after a rejection. Keep the club, the decision, and the time."""
        self._delete_named(self.medico_file)
        self._delete_named(self.signature_file)
        self._delete_named(self.photo_file)
        self.medico_file = ""
        self.signature_file = ""
        self.photo_file = ""
        self.social_security_number = ""
        self.health_answers = ""
        self.medical_summary = ""
        self.audit_payload = ""
        self.ssn_country = ""
        self.ssn_key = ""
        for applicant in self.applicants.all():
            if applicant.medico_file:
                OnboardingApplicant._delete_named(applicant.medico_file)
                applicant.medico_file = ""
            applicant.social_security_number = ""
            applicant.health_answers = ""
            applicant.medical_summary = ""
            applicant.ssn_country = ""
            applicant.ssn_key = ""
            applicant.save()
        self.status = self.Status.REJECTED
        self.decision_reason = str(reason or "")[:255]
        self.decided_at = timezone.now()
        self.save()

    def delete_files(self) -> None:
        self._delete_named(self.medico_file)
        self._delete_named(self.signature_file)
        self._delete_named(self.photo_file)
        self._delete_named(self.pdf_file)

    def _store_encrypted(self, field, kind: str, name: str, data: bytes) -> None:
        self._delete_named(field)
        field.save(f"{kind}-{name}", ContentFile(encrypt_bytes(data)), save=False)

    def _read_encrypted(self, field) -> bytes:
        if not field:
            return b""
        with field.open("rb") as handle:
            return decrypt_bytes(handle.read())

    @staticmethod
    def _delete_named(field) -> None:
        name = getattr(field, "name", "")
        if name:
            field.storage.delete(name)


def applicant_medico_upload(instance, filename: str) -> str:
    return _private_path(instance, "medico", filename)


def applicant_photo_upload(instance, filename: str) -> str:
    return _private_path(instance, "photo", filename)


def applicant_pdf_upload(instance, filename: str) -> str:
    return _private_path(instance, "pdf", filename)


class OnboardingApplicant(models.Model):
    """One person named on a join form. A child form has a guardian and children. An approved adult form has one adult."""

    class Role(models.TextChoices):
        GUARDIAN = "guardian", "Guardian"
        CHILD = "child", "Child"
        ADULT = "adult", "Adult"

    submission = models.ForeignKey(
        OnboardingSubmission,
        on_delete=models.CASCADE,
        related_name="applicants",
    )
    role = models.CharField(max_length=16, choices=Role.choices)
    position = models.PositiveSmallIntegerField(default=0)
    storage_key = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    ssn_country = models.CharField(max_length=2, blank=True)
    social_security_number = EncryptedTextField(blank=True)
    ssn_key = models.CharField(max_length=64, blank=True)
    health_answers = EncryptedTextField(blank=True)
    medical_summary = EncryptedTextField(blank=True)
    medico_file = models.FileField(upload_to=applicant_medico_upload, blank=True)
    pdf_file = models.FileField(upload_to=applicant_pdf_upload, blank=True)
    pdf_sha256 = models.CharField(max_length=64, blank=True)
    regenerated_at = models.DateTimeField(null=True, blank=True)
    member = models.ForeignKey(
        "members.Member",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="enrolment_files",
    )

    class Meta:
        ordering = ["position", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["ssn_key"],
                condition=~Q(ssn_key=""),
                name="clubmgmt_applicant_one_ssn",
            )
        ]

    def save(self, *args, **kwargs):
        from licenses.fields import _get_fernets

        if not _get_fernets():
            raise MissingFernetKey()
        super().save(*args, **kwargs)

    def store_medico(self, data: bytes, name: str = "medico.bin") -> None:
        self._delete_named(self.medico_file)
        self.medico_file.save(f"medico-{name}", ContentFile(encrypt_bytes(data)), save=False)

    def store_pdf(self, data: bytes, name: str = "enrolment.pdf") -> None:
        self._delete_named(self.pdf_file)
        self.pdf_file.save(f"pdf-{name}", ContentFile(encrypt_bytes(data)), save=False)

    def read_pdf(self) -> bytes:
        if not self.pdf_file:
            return b""
        with self.pdf_file.open("rb") as handle:
            return decrypt_bytes(handle.read())

    @staticmethod
    def _delete_named(field) -> None:
        name = getattr(field, "name", "")
        if name:
            field.storage.delete(name)


class HealthQuestion(models.Model):
    """Federation catalogue. A club cannot add a question."""

    code = models.SlugField(max_length=64, unique=True)
    label_en = models.CharField(max_length=200)
    label_fr = models.CharField(max_length=200)
    label_de = models.CharField(max_length=200)
    label_lb = models.CharField(max_length=200)
    allows_note = models.BooleanField(default=False)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "code"]

    def __str__(self) -> str:
        return self.code


class JoinEmailCode(models.Model):
    """A one-time code for the reusable join link. The plain code is not stored."""

    club = models.ForeignKey("clubs.Club", on_delete=models.CASCADE, related_name="join_email_codes")
    email = models.EmailField()
    code_hash = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class JoinDeviceSession(models.Model):
    """A hashed cookie so the same device can continue one join link. The raw value is not stored."""

    club = models.ForeignKey("clubs.Club", on_delete=models.CASCADE, related_name="join_device_sessions")
    proof = models.ForeignKey("JoinEmailProof", on_delete=models.CASCADE, related_name="device_sessions")
    token_hash = models.CharField(max_length=64, unique=True)
    link_hash = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["link_hash"], name="clubmgmt_join_session_link")]


class JoinEmailProof(models.Model):
    """Proof that an address confirmed a code. The raw proof is returned once."""

    club = models.ForeignKey("clubs.Club", on_delete=models.CASCADE, related_name="join_email_proofs")
    email = models.EmailField()
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]


def handoff_signature_upload(instance, filename: str) -> str:
    return f"club-onboarding/private/handoff/{instance.storage_key}/signature.png"


class JoinSignatureHandoff(models.Model):
    """A short-lived drawing, not an application. The raw token is not stored."""

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        USED = "used", "Used"
        CANCELLED = "cancelled", "Cancelled"
        EXPIRED = "expired", "Expired"

    club = models.ForeignKey("clubs.Club", on_delete=models.CASCADE, related_name="signature_handoffs")
    proof = models.ForeignKey(JoinEmailProof, on_delete=models.CASCADE, related_name="signature_handoffs")
    storage_key = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    token_hash = models.CharField(max_length=64, unique=True)
    first_name = EncryptedTextField()
    rules_version = models.ForeignKey(
        ClubRulesVersion,
        on_delete=models.PROTECT,
        related_name="signature_handoffs",
        null=True,
        blank=True,
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    signature_file = models.FileField(upload_to=handoff_signature_upload, blank=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["proof", "status"], name="clubmgmt_handoff_proof_status"),
        ]

    def save(self, *args, **kwargs):
        from licenses.fields import _get_fernets

        if not _get_fernets():
            raise MissingFernetKey()
        super().save(*args, **kwargs)

    def store_signature(self, data: bytes) -> None:
        self.delete_signature()
        self.signature_file.save("signature.png", ContentFile(encrypt_bytes(data)), save=False)

    def read_signature(self) -> bytes:
        if not self.signature_file:
            return b""
        with self.signature_file.open("rb") as handle:
            return decrypt_bytes(handle.read())

    def delete_signature(self) -> None:
        if self.signature_file:
            self.signature_file.delete(save=False)
