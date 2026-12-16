import re
from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from .banking import derive_bank_name_from_iban, is_valid_iban, normalize_iban
from .iso3166 import normalize_country_code
from .languages import DEFAULT_CLUB_LANGUAGE, normalize_club_language

_WEBSITE_VALIDATOR = URLValidator(schemes=["http", "https"])
RCS_NUMBER_RE = re.compile(r"^[A-Z]\d{1,6}$")
LICENSE_PHOTO_BACKGROUND_DEFAULT = "#D9D9D9"
_LICENSE_PHOTO_BACKGROUND_RE = re.compile(r"^#[0-9A-F]{6}$")


def normalize_rcs_number(value: str) -> str:
    return re.sub(r"\s+", "", str(value or "")).upper()


def normalize_club_website(value: str) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    if "://" not in text:
        text = f"https://{text}"
    _WEBSITE_VALIDATOR(text)
    return text

def _rcs_number_taken(normalized: str, *, club_id=None, ignore_federation: bool = False) -> bool:
    clubs = Club.objects.filter(rcs_number=normalized)
    if club_id:
        clubs = clubs.exclude(pk=club_id)
    if clubs.exists():
        return True
    if ignore_federation:
        return False
    return FederationProfile.objects.filter(rcs_number=normalized).exists()


def _validate_luxembourg_postal_code(postal_code: str) -> None:
    normalized_postal_code = str(postal_code or "").strip()
    if normalized_postal_code and not re.fullmatch(r"\d{4}", normalized_postal_code):
        raise ValidationError(
            {"postal_code": _("Postal code must be 4 digits for Luxembourg.")}
        )


class Club(models.Model):
    name = models.CharField(max_length=255)
    city = models.CharField(max_length=255, blank=True)
    address = models.CharField(max_length=255, blank=True)
    address_line1 = models.CharField(max_length=255, blank=True)
    address_line2 = models.CharField(max_length=255, blank=True)
    postal_code = models.CharField(max_length=10, blank=True)
    locality = models.CharField(max_length=255, blank=True)
    iban = models.CharField(max_length=34, blank=True)
    bank_name = models.CharField(max_length=255, blank=True)
    email = models.EmailField(blank=True)
    website = models.URLField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)
    is_demo = models.BooleanField(
        default=False,
        help_text="Marks a fictional club created for the separate demo app.",
    )

    class Federation(models.TextChoices):
        WT = "WT", "WT"
        ITF = "ITF", "ITF"

    federation = models.CharField(
        max_length=3,
        choices=Federation.choices,
        default=Federation.WT,
    )
    rcs_number = models.CharField(max_length=20, blank=True)
    external_ref = models.CharField(max_length=255, blank=True, db_index=True)
    egear_daedo = models.BooleanField(default=True)
    egear_kpnp = models.BooleanField(default=True)
    communication_language = models.CharField(max_length=10, default=DEFAULT_CLUB_LANGUAGE)
    max_admins = models.PositiveIntegerField(default=10)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="clubs_created",
    )
    admins = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="clubs_administered",
        blank=True,
    )
    trainers = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="clubs_trained",
        blank=True,
    )
    code = models.CharField(max_length=16, unique=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["rcs_number"],
                condition=~models.Q(rcs_number=""),
                name="unique_club_rcs_number_when_set",
            ),
        ]

    def clean(self):
        _validate_luxembourg_postal_code(self.postal_code)
        self.rcs_number = normalize_rcs_number(self.rcs_number)
        if self.rcs_number and not RCS_NUMBER_RE.fullmatch(self.rcs_number):
            raise ValidationError(
                {"rcs_number": _("Enter an RCS number like B123456 (one letter, then up to 6 digits).")}
            )
        if self.rcs_number and _rcs_number_taken(self.rcs_number, club_id=self.pk):
            raise ValidationError({"rcs_number": _("This RCS number is already used by another club.")})
        self.external_ref = str(self.external_ref or "").strip()
        normalized_iban = normalize_iban(self.iban)
        if normalized_iban and not is_valid_iban(normalized_iban):
            raise ValidationError({"iban": _("Enter a valid IBAN.")})
        self.iban = normalized_iban
        self.bank_name = derive_bank_name_from_iban(normalized_iban)
        self.communication_language = normalize_club_language(self.communication_language)
        try:
            self.website = normalize_club_website(self.website)
        except ValidationError as exc:
            raise ValidationError({"website": exc.messages}) from exc

    def save(self, *args, **kwargs):
        from .club_code import keep_club_code

        self.communication_language = normalize_club_language(self.communication_language)
        self.code = keep_club_code(self)
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and "code" not in update_fields:
            kwargs["update_fields"] = [*update_fields, "code"]
        super().save(*args, **kwargs)

    @property
    def formatted_address(self) -> str:
        lines = []
        if self.address_line1:
            lines.append(self.address_line1)
        if self.address_line2:
            lines.append(self.address_line2)
        postal_locality = " ".join(
            part for part in [self.postal_code.strip(), self.locality.strip()] if part
        ).strip()
        if postal_locality:
            lines.append(postal_locality)
        return ", ".join(lines)

    def notification_emails(self) -> list[str]:
        club_email = str(self.email or "").strip()
        if club_email:
            return [club_email]
        return [
            email.strip()
            for email in self.admins.values_list("email", flat=True)
            if email and str(email).strip()
        ]

    def __str__(self):
        return self.name


class ClubCodeSequence(models.Model):
    """One row. last_value is the highest code number ever issued."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1)
    last_value = models.PositiveIntegerField(default=0)

    def __str__(self) -> str:
        return f"C{self.last_value:02d}"


class TrainingVenue(models.Model):
    """A place where a club trains. The head office stays on Club."""

    club = models.ForeignKey(Club, on_delete=models.CASCADE, related_name="training_venues")
    name = models.CharField(max_length=255)
    street = models.CharField(max_length=255, blank=True)
    house_number = models.CharField(max_length=20, blank=True)
    line2 = models.CharField(max_length=255, blank=True)
    postal_code = models.CharField(max_length=10, blank=True)
    locality = models.CharField(max_length=255, blank=True)
    country = models.CharField(max_length=64, default="LU")
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "name", "id"]

    def clean(self):
        country = normalize_country_code(self.country) or "LU"
        self.country = country
        if country == "LU":
            _validate_luxembourg_postal_code(self.postal_code)
        self.name = str(self.name or "").strip()
        if not self.name:
            raise ValidationError({"name": _("Enter a name for this training venue.")})

    def save(self, *args, **kwargs):
        self.country = normalize_country_code(self.country) or "LU"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class FederationProfile(models.Model):
    name = models.CharField(max_length=255, default="Luxembourg Taekwondo Federation")
    address_line1 = models.CharField(max_length=255, blank=True)
    address_line2 = models.CharField(max_length=255, blank=True)
    postal_code = models.CharField(max_length=10, blank=True)
    locality = models.CharField(max_length=255, blank=True)
    country = models.CharField(max_length=64, blank=True)
    rcs_number = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    website = models.URLField(max_length=255, blank=True)
    iban = models.CharField(max_length=34, blank=True)
    bank_name = models.CharField(max_length=255, blank=True)
    rewrite_lux_prefix_on_member_import = models.BooleanField(default=False)
    club_tourist_transfer_threshold = models.PositiveIntegerField(
        default=3,
        help_text="Members with this many or more completed club changes are flagged as potential club tourists. No restrictions are applied.",
    )
    license_photo_background_color = models.CharField(
        max_length=7,
        default=LICENSE_PHOTO_BACKGROUND_DEFAULT,
        help_text="Solid colour behind a member on the license card photo. Light neutral grey.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Federation profile"
        verbose_name_plural = "Federation profile"

    def clean(self):
        try:
            self.license_photo_background_color = normalize_license_photo_background_color(
                self.license_photo_background_color
            )
        except ValidationError as exc:
            raise ValidationError({"license_photo_background_color": exc.messages}) from exc
        self.country = normalize_country_code(self.country)
        if not self.country or self.country == "LU":
            _validate_luxembourg_postal_code(self.postal_code)
        self.rcs_number = normalize_rcs_number(self.rcs_number)
        if self.rcs_number and not RCS_NUMBER_RE.fullmatch(self.rcs_number):
            raise ValidationError(
                {"rcs_number": _("Enter an RCS number like B123456 (one letter, then up to 6 digits).")}
            )
        if self.rcs_number and _rcs_number_taken(self.rcs_number, ignore_federation=True):
            raise ValidationError({"rcs_number": _("This RCS number is already used by another club.")})
        try:
            self.website = normalize_club_website(self.website)
        except ValidationError as exc:
            raise ValidationError({"website": exc.messages}) from exc
        normalized_iban = normalize_iban(self.iban)
        if normalized_iban and not is_valid_iban(normalized_iban):
            raise ValidationError({"iban": _("Enter a valid IBAN.")})
        self.iban = normalized_iban
        self.bank_name = derive_bank_name_from_iban(normalized_iban)

    def save(self, *args, **kwargs):
        if self.pk is None:
            self.pk = 1
        self.country = normalize_country_code(self.country)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


def normalize_license_photo_background_color(value: object) -> str:
    text = str(value or "").strip().upper()
    if not _LICENSE_PHOTO_BACKGROUND_RE.fullmatch(text):
        raise ValidationError(_("Enter a colour like #D9D9D9."))
    return text


def load_federation_profile() -> FederationProfile:
    profile, _created = FederationProfile.objects.get_or_create(
        pk=1,
        defaults={"name": "Luxembourg Taekwondo Federation"},
    )
    return profile


class PaymentReception(models.Model):
    """One way an issuer asks to be paid. A club can keep several bank accounts."""

    class Kind(models.TextChoices):
        BANK_TRANSFER = "bank_transfer", "Bank transfer"
        WERO = "wero", "Wero"
        PAYCONIQ = "payconiq", "Payconiq"
        PAYPAL = "paypal", "PayPal"
        CARD = "card", "Card"
        CASH = "cash", "Cash"
        OTHER = "other", "Other"

    club = models.ForeignKey(
        Club,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="payment_receptions",
    )
    federation = models.BooleanField(default=False)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    name = models.CharField(max_length=80)
    enabled = models.BooleanField(default=True)
    show_on_invoices = models.BooleanField(default=True)
    is_default = models.BooleanField(default=False)
    sort_order = models.PositiveSmallIntegerField(default=0)
    instructions = models.TextField(blank=True)
    account_holder = models.CharField(max_length=140, blank=True)
    iban = models.CharField(max_length=34, blank=True)
    bic = models.CharField(max_length=11, blank=True)
    bank_name = models.CharField(max_length=255, blank=True)
    alias = models.CharField(max_length=120, blank=True)
    link = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "id"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(club__isnull=False, federation=False)
                    | models.Q(club__isnull=True, federation=True)
                ),
                name="clubs_reception_one_owner",
            ),
            models.UniqueConstraint(
                fields=["club"],
                condition=models.Q(is_default=True, club__isnull=False),
                name="clubs_one_default_reception_per_club",
            ),
            models.UniqueConstraint(
                fields=["federation"],
                condition=models.Q(is_default=True, federation=True),
                name="clubs_one_default_federation_reception",
            ),
        ]

    def clean(self):
        from .banking import derive_bank_name_from_iban, is_valid_iban, normalize_iban

        self.name = str(self.name or "").strip()
        if not self.name:
            raise ValidationError({"name": _("Enter a name for this payment method.")})
        self.instructions = str(self.instructions or "").strip()
        self.account_holder = str(self.account_holder or "").strip()
        self.bic = str(self.bic or "").strip().upper()
        self.alias = str(self.alias or "").strip()
        self.link = str(self.link or "").strip()
        if self.kind == self.Kind.BANK_TRANSFER:
            self.iban = normalize_iban(self.iban)
            if not self.iban or not is_valid_iban(self.iban):
                raise ValidationError({"iban": _("Enter a valid IBAN.")})
            if not self.bank_name:
                self.bank_name = derive_bank_name_from_iban(self.iban)
        else:
            self.iban = ""
            self.bic = ""
            self.account_holder = ""
            self.bank_name = ""
        if self.kind == self.Kind.WERO and not self.alias:
            raise ValidationError({"alias": _("Enter the Wero phone number or alias.")})
        if self.kind == self.Kind.PAYCONIQ and not self.link:
            raise ValidationError({"link": _("Enter the Payconiq merchant id or link.")})
        if self.kind == self.Kind.PAYPAL and not (self.alias or self.link):
            raise ValidationError({"alias": _("Enter a PayPal email, handle, or paypal.me link.")})
        if self.kind == self.Kind.CARD and not self.link:
            raise ValidationError({"link": _("Enter the card or online payment link.")})
        if bool(self.club_id) == bool(self.federation):
            raise ValidationError(_("Choose either a club or the federation."))

    def save(self, *args, **kwargs):
        if self.is_default:
            others = PaymentReception.objects.filter(is_default=True)
            others = others.filter(federation=True) if self.federation else others.filter(club_id=self.club_id)
            if self.pk:
                others = others.exclude(pk=self.pk)
            others.update(is_default=False)
        self.full_clean()
        super().save(*args, **kwargs)
        sync_owner_bank(self.club_id, self.federation)

    def delete(self, *args, **kwargs):
        club_id = self.club_id
        federation = self.federation
        result = super().delete(*args, **kwargs)
        sync_owner_bank(club_id, federation)
        return result

    def __str__(self) -> str:
        return self.name


def sync_owner_bank(club_id: int | None, federation: bool) -> None:
    """Keep Club.iban and the federation IBAN aligned with the bank method shown first."""
    rows = PaymentReception.objects.filter(kind=PaymentReception.Kind.BANK_TRANSFER, enabled=True, show_on_invoices=True)
    if federation:
        bank = rows.filter(federation=True).order_by("-is_default", "sort_order", "id").first()
        FederationProfile.objects.filter(pk=1).update(
            iban=bank.iban if bank else "",
            bank_name=bank.bank_name if bank else "",
        )
        return
    if not club_id:
        return
    bank = rows.filter(club_id=club_id).order_by("-is_default", "sort_order", "id").first()
    Club.objects.filter(pk=club_id).update(
        iban=bank.iban if bank else "",
        bank_name=bank.bank_name if bank else "",
    )


def license_photo_background_color() -> str:
    profile = FederationProfile.objects.filter(pk=1).only("license_photo_background_color").first()
    if profile is None:
        return LICENSE_PHOTO_BACKGROUND_DEFAULT
    text = str(profile.license_photo_background_color or "").strip().upper()
    if _LICENSE_PHOTO_BACKGROUND_RE.fullmatch(text):
        return text
    return LICENSE_PHOTO_BACKGROUND_DEFAULT


def license_photo_background_rgb() -> tuple[int, int, int]:
    color = license_photo_background_color()
    return (int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16))


def branding_asset_upload_to(instance: "BrandingAsset", filename: str) -> str:
    extension = Path(filename or "").suffix.lower()
    token = uuid4().hex
    usage = (instance.usage_type or BrandingAsset.UsageType.GENERAL).lower()
    if (
        instance.scope_type == BrandingAsset.ScopeType.CLUB
        and instance.club_id
    ):
        scope_path = f"clubs/{instance.club_id}"
    elif (
        instance.scope_type == BrandingAsset.ScopeType.FEDERATION
        and instance.federation_profile_id
    ):
        scope_path = f"federation/{instance.federation_profile_id}"
    else:
        scope_path = "unscoped"
    if instance.asset_type == BrandingAsset.AssetType.LOGO:
        root = "uploads/branding"
        category = "logos"
    else:
        root = "uploads/documents"
        category = "files"
    return f"{root}/{scope_path}/{category}/{usage}/{token}{extension}"


class BrandingAsset(models.Model):
    class ScopeType(models.TextChoices):
        CLUB = "club", "Club"
        FEDERATION = "federation", "Federation"

    class AssetType(models.TextChoices):
        LOGO = "logo", "Logo"
        DOCUMENT = "document", "Document"

    class UsageType(models.TextChoices):
        GENERAL = "general", "General"
        INVOICE = "invoice", "Invoice"
        PRINT = "print", "Print"
        DIGITAL = "digital", "Digital"

    scope_type = models.CharField(max_length=16, choices=ScopeType.choices)
    asset_type = models.CharField(
        max_length=16,
        choices=AssetType.choices,
        default=AssetType.LOGO,
    )
    usage_type = models.CharField(
        max_length=32,
        choices=UsageType.choices,
        default=UsageType.GENERAL,
    )
    club = models.ForeignKey(
        Club,
        on_delete=models.CASCADE,
        related_name="branding_assets",
        null=True,
        blank=True,
    )
    federation_profile = models.ForeignKey(
        FederationProfile,
        on_delete=models.CASCADE,
        related_name="branding_assets",
        null=True,
        blank=True,
    )
    label = models.CharField(max_length=120, blank=True)
    file = models.FileField(upload_to=branding_asset_upload_to, max_length=500)
    is_selected = models.BooleanField(default=False)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="branding_assets_uploaded",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                name="branding_asset_scope_target_valid",
                condition=(
                    models.Q(
                        scope_type="club",
                        club__isnull=False,
                        federation_profile__isnull=True,
                    )
                    | models.Q(
                        scope_type="federation",
                        club__isnull=True,
                        federation_profile__isnull=False,
                    )
                ),
            ),
            models.UniqueConstraint(
                fields=("club", "asset_type", "usage_type"),
                condition=models.Q(
                    scope_type="club",
                    is_selected=True,
                ),
                name="branding_asset_selected_logo_per_club_usage",
            ),
            models.UniqueConstraint(
                fields=("federation_profile", "asset_type", "usage_type"),
                condition=models.Q(
                    scope_type="federation",
                    is_selected=True,
                ),
                name="branding_asset_selected_logo_per_fed_usage",
            ),
        ]
        indexes = [
            models.Index(
                fields=["scope_type", "asset_type", "usage_type"],
                name="branding_asset_scope_idx",
            ),
            models.Index(
                fields=["club", "asset_type"],
                name="branding_asset_club_idx",
            ),
            models.Index(
                fields=["federation_profile", "asset_type"],
                name="branding_asset_fed_idx",
            ),
        ]

    def __str__(self) -> str:
        if self.scope_type == self.ScopeType.CLUB and self.club_id:
            scope = f"club:{self.club_id}"
        else:
            scope = f"federation:{self.federation_profile_id}"
        return f"{scope}:{self.asset_type}:{self.usage_type}:{self.id}"
