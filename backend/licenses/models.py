from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import cast
from uuid import uuid4

from django.conf import settings
from django.core.validators import FileExtensionValidator, MinValueValidator
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import Q
from django.utils import timezone

from .fields import EncryptedCharField
from .stripe_ids import stripe_session_lookup
from simple_history.models import HistoricalRecords
from django.utils.text import slugify

from clubs.models import Club
from members.models import Member


class LicenseTypeQuerySet(models.QuerySet):
    def available(self):
        """Types that can still be chosen for a new license, order, or price."""
        return self.filter(archived_at__isnull=True)


class LicenseType(models.Model):
    objects = LicenseTypeQuerySet.as_manager()
    name = models.CharField(max_length=100, unique=True)
    code = models.SlugField(max_length=50, unique=True)
    archived_at = models.DateTimeField(null=True, blank=True, db_index=True)
    exclusivity_group = models.CharField(max_length=50, default="primary", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def is_in_use(self) -> bool:
        return self.licenses.exists() or self.prices.exists()

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = slugify(self.name)
        previous_group = None
        if self.pk:
            previous_group = (
                LicenseType.objects.filter(pk=self.pk).values_list("exclusivity_group", flat=True).first()
            )
        super().save(*args, **kwargs)
        if previous_group is not None and previous_group != self.exclusivity_group:
            License.objects.filter(license_type_id=self.pk).update(exclusivity_group=self.exclusivity_group)

    def __str__(self) -> str:
        return str(self.name)


def default_reminder_offsets():
    return [60, 30, 7]


class LicenseTypePolicy(models.Model):
    license_type = models.OneToOneField(
        LicenseType, on_delete=models.CASCADE, related_name="policy"
    )
    allow_current_year_order = models.BooleanField(default=True)
    current_start_month = models.PositiveSmallIntegerField(default=1)
    current_start_day = models.PositiveSmallIntegerField(default=1)
    current_end_month = models.PositiveSmallIntegerField(default=12)
    current_end_day = models.PositiveSmallIntegerField(default=31)
    allow_next_year_preorder = models.BooleanField(default=False)
    next_start_month = models.PositiveSmallIntegerField(default=12)
    next_start_day = models.PositiveSmallIntegerField(default=1)
    next_end_month = models.PositiveSmallIntegerField(default=12)
    next_end_day = models.PositiveSmallIntegerField(default=31)
    class ValidityMode(models.TextChoices):
        CALENDAR_YEAR = "calendar_year", "Calendar year"
        DURATION = "duration", "Duration"

    validity_mode = models.CharField(
        max_length=20,
        choices=ValidityMode.choices,
        default=ValidityMode.CALENDAR_YEAR,
    )
    duration_years = models.PositiveSmallIntegerField(default=0)
    duration_days = models.PositiveSmallIntegerField(default=0)
    reminders_enabled = models.BooleanField(default=False)
    reminder_offsets = models.JSONField(default=default_reminder_offsets)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"{self.license_type.name} policy"


def get_default_license_type():
    """Id of the paid license type. Old migrations call this while the table is still incomplete.

    The lookup stays on name and code only. A later column such as archived_at
    must not be selected or inserted here.
    """
    from django.db import connection

    now = timezone.now()
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT id FROM licenses_licensetype WHERE code = %s ORDER BY id LIMIT 1",
            ["paid"],
        )
        row = cursor.fetchone()
        if row:
            return row[0]
        cursor.execute(
            """
            INSERT INTO licenses_licensetype (name, code, created_at, updated_at)
            VALUES (%s, %s, %s, %s)
            RETURNING id
            """,
            ["Paid", "paid", now, now],
        )
        return cursor.fetchone()[0]


class LicensePrice(models.Model):
    objects = models.Manager()
    license_type = models.ForeignKey(
        LicenseType,
        on_delete=models.PROTECT,
        related_name="prices",
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default="EUR")
    effective_from = models.DateField(default=timezone.localdate)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="license_prices",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-effective_from", "-created_at"]
        indexes = [
            models.Index(
                fields=["license_type", "-effective_from", "-created_at"],
                name="licprice_type_eff_created_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.license_type.name}: {self.amount} {self.currency} ({self.effective_from})"

    @classmethod
    def get_active_price(cls, *, license_type: LicenseType, as_of=None):
        date_value = as_of or timezone.localdate()
        return (
            cls.objects.filter(license_type=license_type, effective_from__lte=date_value)
            .order_by("-effective_from", "-created_at")
            .first()
        )


class ClubFeeType(models.Model):
    class Cadence(models.TextChoices):
        ONE_OFF = "one_off", "One-off"
        ANNUAL = "annual", "Annual"
        PER_MEMBER = "per_member", "Per member"
        PER_EVENT = "per_event", "Per event"

    name = models.CharField(max_length=100, unique=True)
    code = models.SlugField(max_length=50, unique=True)
    description = models.TextField(blank=True)
    cadence = models.CharField(max_length=20, choices=Cadence.choices, default=Cadence.ONE_OFF)
    year = models.PositiveIntegerField(null=True, blank=True)
    module_id = models.CharField(max_length=64, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["module_id"],
                condition=Q(module_id__isnull=False) & ~Q(module_id=""),
                name="uniq_club_fee_module",
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return str(self.name)


class ClubFeePrice(models.Model):
    class PricingType(models.TextChoices):
        FLAT = "flat", "Flat"
        PER_ACTIVE_MEMBER = "per_active_member", "Per active member"

    objects = models.Manager()
    fee_type = models.ForeignKey(
        ClubFeeType,
        on_delete=models.CASCADE,
        related_name="prices",
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    pricing_type = models.CharField(
        max_length=32,
        choices=PricingType.choices,
        default=PricingType.FLAT,
    )
    minimum_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    maximum_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, default="EUR")
    effective_from = models.DateField(default=timezone.localdate)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="club_fee_prices",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-effective_from", "-created_at"]
        indexes = [
            models.Index(
                fields=["fee_type", "-effective_from", "-created_at"],
                name="clubfee_type_eff_created_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.fee_type.name}: {self.amount} {self.currency} ({self.effective_from})"

    @classmethod
    def get_active_price(cls, *, fee_type: ClubFeeType, as_of=None):
        date_value = as_of or timezone.localdate()
        return (
            cls.objects.filter(fee_type=fee_type, effective_from__lte=date_value)
            .order_by("-effective_from", "-created_at")
            .first()
        )


class ModuleBundle(models.Model):
    """Several billable modules sold together at one flat price. Phase 1 is the catalog only."""

    name = models.CharField(max_length=100, unique=True)
    code = models.SlugField(max_length=50, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return str(self.name)

    def has_been_invoiced(self) -> bool:
        return self.order_items.exists()


class ModuleBundleModule(models.Model):
    bundle = models.ForeignKey(ModuleBundle, on_delete=models.CASCADE, related_name="modules")
    module_id = models.CharField(max_length=64)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["bundle", "module_id"], name="uniq_bundle_module"),
        ]
        ordering = ["module_id"]

    def __str__(self) -> str:
        return f"{self.bundle.name}: {self.module_id}"


class ModuleBundlePrice(models.Model):
    bundle = models.ForeignKey(ModuleBundle, on_delete=models.CASCADE, related_name="prices")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default="EUR")
    effective_from = models.DateField(default=timezone.localdate)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="module_bundle_prices",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-effective_from", "-created_at"]

    def __str__(self) -> str:
        return f"{self.bundle.name}: {self.amount} {self.currency} ({self.effective_from})"

    @classmethod
    def get_active_price(cls, *, bundle: ModuleBundle, as_of=None):
        date_value = as_of or timezone.localdate()
        return (
            cls.objects.filter(bundle=bundle, effective_from__lte=date_value)
            .order_by("-effective_from", "-created_at")
            .first()
        )


class ModuleSubscriptionSettings(models.Model):
    """One row for the installation. Later phases read it. Phase 1 only stores it."""

    subscription_months = models.PositiveSmallIntegerField(default=12)
    renewal_notice_days = models.PositiveSmallIntegerField(default=30)
    payment_window_days = models.PositiveSmallIntegerField(default=30)
    payment_warning_days = models.PositiveSmallIntegerField(default=7)
    updated_at = models.DateTimeField(auto_now=True)

    @classmethod
    def load(cls):
        row, _created = cls.objects.get_or_create(pk=1)
        return row

    def __str__(self) -> str:
        return "Module subscription settings"


class ModulePurchase(models.Model):
    """One module or bundle a club bought. Phase 2 creates these when an invoice is issued."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACTIVE = "active", "Active"
        STOPPED = "stopped", "Stopped"
        CANCELLED = "cancelled", "Cancelled"

    class Source(models.TextChoices):
        ORDER = "order", "Order"
        RENEWAL = "renewal", "Renewal"
        LEGACY = "legacy", "Legacy"

    class RenewalChoice(models.TextChoices):
        UNANSWERED = "unanswered", "Unanswered"
        CONTINUE = "continue", "Continue"
        STOP = "stop", "Stop"

    club = models.ForeignKey(Club, on_delete=models.PROTECT, related_name="module_purchases")
    fee_type = models.ForeignKey(
        "ClubFeeType",
        on_delete=models.PROTECT,
        related_name="module_purchases",
        null=True,
        blank=True,
    )
    bundle = models.ForeignKey(
        ModuleBundle,
        on_delete=models.PROTECT,
        related_name="purchases",
        null=True,
        blank=True,
    )
    module_ids = models.JSONField(default=list)
    description = models.CharField(max_length=255)
    price_snapshot = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default="EUR")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    renewal_choice = models.CharField(
        max_length=20,
        choices=RenewalChoice.choices,
        default=RenewalChoice.UNANSWERED,
    )
    activated_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateField(null=True, blank=True)
    order_item = models.OneToOneField(
        "OrderItem",
        on_delete=models.PROTECT,
        related_name="module_purchase",
        null=True,
        blank=True,
    )
    renewal_order_item = models.ForeignKey(
        "OrderItem",
        on_delete=models.PROTECT,
        related_name="renewal_purchases",
        null=True,
        blank=True,
    )
    switched_off_at = models.DateTimeField(null=True, blank=True)
    source = models.CharField(max_length=20, choices=Source.choices, default=Source.ORDER)
    automation_hold = models.CharField(max_length=255, blank=True)
    activation_error = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(fields=["club", "status"], name="mod_purchase_club_status_idx"),
            models.Index(fields=["status", "ends_at"], name="mod_purchase_status_end_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(fee_type__isnull=False, bundle__isnull=True)
                    | Q(fee_type__isnull=True, bundle__isnull=False)
                    | Q(source="legacy", fee_type__isnull=True, bundle__isnull=True)
                ),
                name="module_purchase_one_product",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.club_id} {self.description}"


class ModuleRenewalJournal(models.Model):
    """One successful stage for one purchase period. A second run finds the row and stops."""

    class Stage(models.TextChoices):
        RENEWAL_NOTICE = "renewal_notice", "Renewal notice"
        NOTICE_REMINDER = "notice_reminder", "Notice reminder"
        RENEWAL_INVOICE = "renewal_invoice", "Renewal invoice"
        PAYMENT_WARNING = "payment_warning", "Payment warning"
        SWITCHED_OFF = "switched_off", "Switched off"
        STOPPED_AT_END = "stopped_at_end", "Stopped at end"
        EXPIRY_REMINDER = "expiry_reminder", "Expiry reminder"
        STOP_CONFIRMED = "stop_confirmed", "Stop confirmed"
        LATE_REACTIVATED = "late_reactivated", "Late reactivated"

    purchase = models.ForeignKey(ModulePurchase, on_delete=models.CASCADE, related_name="journal")
    period_end = models.DateField()
    stage = models.CharField(max_length=32, choices=Stage.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["purchase", "period_end", "stage"],
                name="uniq_module_renewal_stage",
            ),
        ]
        indexes = [
            models.Index(fields=["purchase", "period_end"], name="mod_renewal_period_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.purchase_id} {self.period_end} {self.stage}"


class ModulePurchaseOverride(models.Model):
    """One audited LTF Admin change. The daily job does not undo a held purchase."""

    class Action(models.TextChoices):
        SWITCH_ON = "switch_on", "Switch on"
        SWITCH_OFF = "switch_off", "Switch off"
        SET_END = "set_end", "Set end date"
        KEEP_OPEN = "keep_open", "Keep on with no end date"
        WAIVE = "waive", "Waive this period"
        CANCEL = "cancel", "Cancel"
        CLEAR_HOLD = "clear_hold", "Clear the hold"

    purchase = models.ForeignKey(ModulePurchase, on_delete=models.CASCADE, related_name="overrides")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="module_purchase_overrides",
    )
    action = models.CharField(max_length=32, choices=Action.choices)
    previous_ends_at = models.DateField(null=True, blank=True)
    new_ends_at = models.DateField(null=True, blank=True)
    before = models.JSONField(default=dict)
    after = models.JSONField(default=dict)
    reason = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(fields=["purchase", "-created_at"], name="mod_override_purchase_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.purchase_id} {self.action}"


def generate_order_number() -> str:
    return f"ORD-{uuid4().hex[:12].upper()}"


def generate_invoice_number() -> str:
    return f"INV-{uuid4().hex[:12].upper()}"


def generate_credit_note_number() -> str:
    return f"CN-{uuid4().hex[:12].upper()}"


class DocumentNumberSequence(models.Model):
    """One locked counter per issuer, year, and document kind.

    The federation is the row with no club. Each club has its own rows.
    """

    class Kind(models.TextChoices):
        INVOICE = "invoice", "Invoice"
        CREDIT_NOTE = "credit_note", "Credit note"
        ORDER = "order", "Order"

    kind = models.CharField(max_length=20, choices=Kind.choices)
    year = models.PositiveIntegerField()
    club = models.ForeignKey(
        Club,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="document_number_sequences",
    )
    last_value = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["kind", "year", "club"],
                condition=Q(club__isnull=False),
                name="docnum_club_year_uniq",
            ),
            models.UniqueConstraint(
                fields=["kind", "year"],
                condition=Q(club__isnull=True),
                name="docnum_fed_year_uniq",
            ),
        ]


class License(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"
        EXPIRED = "expired", "Expired"
        REVOKED = "revoked", "Revoked"

    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="licenses")
    # Empty when the LTF issues a license for staff who are not in a club. No order is created.
    club = models.ForeignKey(
        Club,
        on_delete=models.PROTECT,
        related_name="licenses",
        null=True,
        blank=True,
    )
    license_type = models.ForeignKey(
        LicenseType,
        on_delete=models.PROTECT,
        related_name="licenses",
    )
    exclusivity_group = models.CharField(max_length=50, default="primary", blank=True)
    year = models.PositiveIntegerField()
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    issued_at = models.DateTimeField(null=True, blank=True)
    expiry_locked = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    history = HistoricalRecords()

    class Meta:
        indexes = [
            models.Index(fields=["member", "year"], name="lic_member_year_idx"),
            models.Index(fields=["club", "year", "status"], name="lic_club_year_st_idx"),
            models.Index(fields=["status", "end_date"], name="lic_status_end_idx"),
            models.Index(
                fields=["member", "license_type", "year", "status"],
                name="lic_m_ty_yr_st_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["member", "exclusivity_group"],
                condition=Q(status__in=["active", "suspended"]) & ~Q(exclusivity_group=""),
                name="unique_active_license_per_member_group",
            )
        ]

    def save(self, *args, **kwargs):
        if self.license_type_id:
            group = getattr(self.license_type, "exclusivity_group", None)
            if group is None:
                group = (
                    LicenseType.objects.filter(pk=self.license_type_id)
                    .values_list("exclusivity_group", flat=True)
                    .first()
                )
            self.exclusivity_group = group if group is not None else "primary"
            update_fields = kwargs.get("update_fields")
            if update_fields is not None:
                kwargs["update_fields"] = list({*update_fields, "exclusivity_group"})
        if not self.start_date or not self.end_date:
            year = cast(int, self.year)
            self.start_date = date(year, 1, 1)
            self.end_date = date(year, 12, 31)
        if self.status == self.Status.ACTIVE and self.issued_at is None:
            self.issued_at = timezone.now()
        from .validity import stamp_expiry

        stamped = stamp_expiry(self)
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and stamped:
            kwargs["update_fields"] = list({*update_fields, *stamped})
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.member} - {self.year}"


class LicenseHistoryEvent(models.Model):
    class EventType(models.TextChoices):
        ISSUED = "issued", "Issued"
        RENEWED = "renewed", "Renewed"
        STATUS_CHANGED = "status_changed", "Status changed"
        EXPIRED = "expired", "Expired"
        REVOKED = "revoked", "Revoked"
        PAYMENT_LINKED = "payment_linked", "Payment linked"

    member = models.ForeignKey(
        Member, on_delete=models.CASCADE, related_name="license_history_events"
    )
    license = models.ForeignKey(
        License, on_delete=models.CASCADE, related_name="history_events"
    )
    club = models.ForeignKey(
        Club,
        on_delete=models.PROTECT,
        related_name="license_history_events",
        null=True,
        blank=True,
    )
    order = models.ForeignKey(
        "Order",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="license_history_events",
    )
    payment = models.ForeignKey(
        "Payment",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="license_history_events",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="license_history_events",
    )
    event_type = models.CharField(max_length=30, choices=EventType.choices)
    event_at = models.DateTimeField(default=timezone.now)
    reason = models.CharField(max_length=255, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    license_year = models.PositiveIntegerField()
    status_before = models.CharField(max_length=20, blank=True)
    status_after = models.CharField(max_length=20, blank=True)
    club_name_snapshot = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-event_at", "-id"]
        indexes = [
            models.Index(fields=["member", "-event_at"]),
            models.Index(fields=["license", "-event_at"]),
            models.Index(fields=["event_type", "-event_at"]),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("License history events are immutable.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("License history events are immutable.")

    def __str__(self) -> str:
        return f"{self.member} · {self.event_type} · {self.event_at:%Y-%m-%d}"


class Order(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        CANCELLED = "cancelled", "Cancelled"
        REFUNDED = "refunded", "Refunded"

    class Ledger(models.TextChoices):
        FEDERATION = "federation", "Federation"
        CLUB = "club", "Club"

    order_number = models.CharField(max_length=32, unique=True, editable=False, default="")
    ledger = models.CharField(
        max_length=20,
        choices=Ledger.choices,
        default=Ledger.FEDERATION,
        db_index=True,
    )
    club = models.ForeignKey(Club, on_delete=models.PROTECT, related_name="orders")
    member = models.ForeignKey(
        Member, on_delete=models.SET_NULL, related_name="orders", null=True, blank=True
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    currency = models.CharField(max_length=3, default="EUR")
    subtotal = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    tax_total = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    total = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    stripe_payment_intent_id = EncryptedCharField(max_length=255, blank=True)
    stripe_checkout_session_id = EncryptedCharField(max_length=255, blank=True)
    # HMAC of stripe_checkout_session_id. The encrypted column cannot be queried.
    stripe_session_lookup = models.CharField(max_length=64, blank=True, default="", db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        from .document_numbers import allocate_order_number

        update_fields = kwargs.get("update_fields")
        if not str(self.order_number or "").strip():
            self.order_number = allocate_order_number(self)
            if update_fields is not None and "order_number" not in update_fields:
                update_fields = [*update_fields, "order_number"]
                kwargs["update_fields"] = update_fields
        if update_fields is None or "stripe_checkout_session_id" in update_fields:
            self.stripe_session_lookup = stripe_session_lookup(self.stripe_checkout_session_id)
            if update_fields is not None:
                fields = list(update_fields)
                if "stripe_session_lookup" not in fields:
                    fields.append("stripe_session_lookup")
                kwargs["update_fields"] = fields
        super().save(*args, **kwargs)

    class Meta:
        indexes = [
            models.Index(fields=["status", "-updated_at"], name="ord_status_upd_idx"),
            models.Index(fields=["club", "-created_at"], name="ord_club_created_idx"),
            models.Index(fields=["member", "-created_at"], name="ord_member_created_idx"),
            models.Index(fields=["ledger", "-created_at"], name="ord_ledger_created_idx"),
        ]

    def __str__(self) -> str:
        return str(self.order_number)


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    license = models.ForeignKey(
        License,
        on_delete=models.PROTECT,
        related_name="order_items",
        null=True,
        blank=True,
    )
    fee_type = models.ForeignKey(
        "ClubFeeType",
        on_delete=models.PROTECT,
        related_name="order_items",
        null=True,
        blank=True,
    )
    bundle = models.ForeignKey(
        "ModuleBundle",
        on_delete=models.PROTECT,
        related_name="order_items",
        null=True,
        blank=True,
    )
    description = models.CharField(max_length=255, blank=True)
    billing_year = models.PositiveIntegerField(null=True, blank=True)
    billing_installment = models.PositiveSmallIntegerField(null=True, blank=True)
    is_license_fee = models.BooleanField(default=False)
    billing_month = models.PositiveSmallIntegerField(null=True, blank=True)
    billing_club = models.ForeignKey(
        Club,
        on_delete=models.PROTECT,
        related_name="fee_order_items",
        null=True,
        blank=True,
    )
    period_key = models.CharField(max_length=7, blank=True, default="")
    charge_active = models.BooleanField(default=False)
    price_snapshot = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)
    active_member_count = models.PositiveIntegerField(null=True, blank=True)
    minimum_applied = models.BooleanField(default=False)
    maximum_applied = models.BooleanField(default=False)
    charged_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["billing_club", "fee_type", "period_key"],
                condition=Q(charge_active=True),
                name="uniq_active_club_fee_period",
            )
        ]

    def line_amount(self) -> Decimal:
        if self.charged_amount is not None:
            return self.charged_amount
        return self.price_snapshot * self.quantity

    def __str__(self) -> str:
        if self.license_id:
            return f"{self.order} - {self.license}"
        return f"{self.order} - {self.description or 'fee'}"


class ClubFeeBillingSchedule(models.Model):
    class Recurrence(models.TextChoices):
        MONTHLY = "monthly", "Monthly"
        ANNUAL = "annual", "Annual"

    fee_type = models.ForeignKey(
        ClubFeeType,
        on_delete=models.CASCADE,
        related_name="billing_schedules",
    )
    recurrence = models.CharField(max_length=20, choices=Recurrence.choices)
    next_run_on = models.DateField()
    end_on = models.DateField(null=True, blank=True)
    last_run_on = models.DateField(null=True, blank=True)
    all_active_clubs = models.BooleanField(default=True)
    clubs = models.ManyToManyField(Club, blank=True, related_name="fee_billing_schedules")
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="club_fee_billing_schedules",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["next_run_on", "id"]

    def __str__(self) -> str:
        return f"{self.fee_type.name} {self.recurrence} next {self.next_run_on}"


class Invoice(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ISSUED = "issued", "Issued"
        PAID = "paid", "Paid"
        VOID = "void", "Void"

    invoice_number = models.CharField(max_length=32, blank=True, default="", editable=False)
    # federation, or club-<id>. Empty on a draft that has no number yet.
    number_scope = models.CharField(max_length=40, blank=True, default="")
    order = models.OneToOneField(
        Order, on_delete=models.PROTECT, related_name="invoice"
    )
    club = models.ForeignKey(Club, on_delete=models.PROTECT, related_name="invoices")
    member = models.ForeignKey(
        Member, on_delete=models.SET_NULL, related_name="invoices", null=True, blank=True
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    currency = models.CharField(max_length=3, default="EUR")
    subtotal = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    tax_total = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    total = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    stripe_invoice_id = EncryptedCharField(max_length=255, blank=True)
    stripe_customer_id = EncryptedCharField(max_length=255, blank=True)
    issued_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    last_reminded_at = models.DateTimeField(null=True, blank=True)

    class DeliveryMethod(models.TextChoices):
        EMAIL = "email", "Email"
        POST = "post", "Post"
        HAND = "hand", "In person"

    delivery_method = models.CharField(max_length=10, choices=DeliveryMethod.choices, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    bill_to_name = models.CharField(max_length=300, blank=True)
    bill_to_email = models.TextField(blank=True)
    bill_to_address = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["status", "-issued_at"], name="inv_status_issued_idx"),
            models.Index(
                fields=["club", "status", "-issued_at"],
                name="inv_club_status_iss_idx",
            ),
            models.Index(fields=["-paid_at"], name="inv_paid_at_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["number_scope", "invoice_number"],
                condition=~Q(invoice_number=""),
                name="inv_scope_number_uniq",
            ),
        ]

    def save(self, *args, **kwargs):
        from .document_numbers import allocate_invoice_number, invoice_needs_number, issuer_scope

        update_fields = kwargs.get("update_fields")
        if invoice_needs_number(self):
            with transaction.atomic():
                self.invoice_number = allocate_invoice_number(self)
                self.number_scope = issuer_scope(self.order.ledger, self.club_id)
                if update_fields is not None:
                    kwargs["update_fields"] = list({*update_fields, "invoice_number", "number_scope"})
                return super().save(*args, **kwargs)
        scope = issuer_scope(self.order.ledger, self.club_id) if str(self.invoice_number or "").strip() else ""
        if self.number_scope != scope:
            self.number_scope = scope
            if update_fields is not None:
                kwargs["update_fields"] = list({*update_fields, "number_scope"})
        return super().save(*args, **kwargs)

    def __str__(self) -> str:
        return str(self.invoice_number)

    def credited_total(self) -> Decimal:
        total = self.credit_notes.aggregate(total=models.Sum("amount"))["total"]
        return total or Decimal("0.00")

    def paid_total(self) -> Decimal:
        total = self.payments.filter(status="paid").aggregate(total=models.Sum("amount"))["total"]
        return total or Decimal("0.00")

    def outstanding(self) -> Decimal:
        remaining = self.total - self.credited_total() - self.paid_total()
        if remaining < Decimal("0.00"):
            return Decimal("0.00")
        return remaining

    def refunded_total(self) -> Decimal:
        total = self.refunds.filter(status="completed").aggregate(total=models.Sum("amount"))["total"]
        return total or Decimal("0.00")

    def money_to_return(self) -> Decimal:
        """Cash already received that the credit notes have not left as a debt."""
        remaining = self.paid_total() - self.refunded_total() - (self.total - self.credited_total())
        if remaining < Decimal("0.00"):
            return Decimal("0.00")
        return remaining


class CreditNote(models.Model):
    credit_number = models.CharField(max_length=32, blank=True, default="", editable=False)
    number_scope = models.CharField(max_length=40, blank=True, default="")
    pdf_file = models.FileField(upload_to="finance/credit-notes/", blank=True)
    pdf_sha256 = models.CharField(max_length=64, blank=True)
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="credit_notes")
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    reason = models.CharField(max_length=255)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="credit_notes_recorded",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["number_scope", "credit_number"],
                condition=~Q(credit_number=""),
                name="cn_scope_number_uniq",
            ),
        ]

    def save(self, *args, **kwargs):
        from .document_numbers import allocate_credit_note_number, issuer_scope

        update_fields = kwargs.get("update_fields")
        if not str(self.credit_number or "").strip():
            with transaction.atomic():
                self.credit_number = allocate_credit_note_number(self)
                self.number_scope = issuer_scope(self.invoice.order.ledger, self.invoice.club_id)
                if update_fields is not None:
                    kwargs["update_fields"] = list({*update_fields, "credit_number", "number_scope"})
                super().save(*args, **kwargs)
        else:
            scope = issuer_scope(self.invoice.order.ledger, self.invoice.club_id)
            if self.number_scope != scope:
                self.number_scope = scope
                if update_fields is not None:
                    kwargs["update_fields"] = list({*update_fields, "number_scope"})
            super().save(*args, **kwargs)
        if self.pk and self.credit_number and not self.pdf_sha256:
            from .credit_note_pdf import store_credit_note_pdf

            store_credit_note_pdf(self)

    def __str__(self) -> str:
        return str(self.credit_number)


class CreditNoteLine(models.Model):
    """One billed order line covered by a credit note. A line can be credited only once."""

    credit_note = models.ForeignKey(CreditNote, on_delete=models.PROTECT, related_name="lines")
    order_item = models.OneToOneField(
        "OrderItem",
        on_delete=models.PROTECT,
        related_name="credit_note_line",
    )
    license = models.ForeignKey(
        License,
        on_delete=models.PROTECT,
        related_name="credit_note_lines",
        null=True,
        blank=True,
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    member_name_snapshot = models.CharField(max_length=255, blank=True)
    license_label_snapshot = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["license"],
                condition=Q(license__isnull=False),
                name="uniq_credit_note_line_license",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.credit_note_id} {self.order_item_id}"


class LicenseCancellationRequest(models.Model):
    """One grouped cancellation and credit request for licenses on a single invoice."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        DECLINED = "declined", "Declined"

    class RequesterDesk(models.TextChoices):
        LTF_ADMIN = "ltf_admin", "LTF Admin"
        CLUB_ADMIN = "club_admin", "Club Admin"

    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.PROTECT,
        related_name="license_cancellation_requests",
    )
    club = models.ForeignKey(
        Club,
        on_delete=models.PROTECT,
        related_name="license_cancellation_requests",
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="license_cancellation_requests",
    )
    requester_desk = models.CharField(max_length=20, choices=RequesterDesk.choices)
    reason = models.CharField(max_length=255)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    credit_note = models.ForeignKey(
        CreditNote,
        on_delete=models.PROTECT,
        related_name="license_cancellation_requests",
        null=True,
        blank=True,
    )
    decline_reason = models.CharField(max_length=255, blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="license_cancellation_resolutions",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["status", "-created_at"], name="liccancel_status_created_idx"),
            models.Index(fields=["invoice", "status"], name="liccancel_invoice_status_idx"),
            models.Index(fields=["club", "status"], name="liccancel_club_status_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.invoice_id} {self.status}"


class LicenseCancellationLine(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        EXCLUDED = "excluded", "Excluded"
        DECLINED = "declined", "Declined"

    request = models.ForeignKey(
        LicenseCancellationRequest,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    license = models.ForeignKey(
        License,
        on_delete=models.PROTECT,
        related_name="cancellation_lines",
    )
    order_item = models.ForeignKey(
        "OrderItem",
        on_delete=models.PROTECT,
        related_name="cancellation_lines",
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    member_name_snapshot = models.CharField(max_length=255, blank=True)
    license_label_snapshot = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["license"],
                condition=Q(status="pending"),
                name="uniq_pending_cancellation_license",
            ),
            models.UniqueConstraint(
                fields=["request", "license"],
                name="uniq_cancellation_request_license",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.request_id} {self.license_id} {self.status}"


class Payment(models.Model):
    class Method(models.TextChoices):
        CARD = "card", "Card"
        BANK_TRANSFER = "bank_transfer", "Bank transfer"
        CASH = "cash", "Cash"
        OFFLINE = "offline", "Offline"
        OTHER = "other", "Other"

    class Provider(models.TextChoices):
        STRIPE = "stripe", "Stripe"
        PAYCONIQ = "payconiq", "Payconiq"
        PAYPAL = "paypal", "PayPal"
        MANUAL = "manual", "Manual"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    invoice = models.ForeignKey(
        Invoice, on_delete=models.PROTECT, related_name="payments"
    )
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    currency = models.CharField(max_length=3, default="EUR")
    method = models.CharField(
        max_length=20, choices=Method.choices, default=Method.OFFLINE
    )
    provider = models.CharField(
        max_length=20, choices=Provider.choices, default=Provider.MANUAL
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    reference = models.CharField(max_length=255, blank=True)
    payconiq_payment_id = models.CharField(max_length=255, blank=True)
    payconiq_payment_url = models.URLField(blank=True)
    payconiq_status = models.CharField(max_length=50, blank=True)
    notes = models.TextField(blank=True)
    card_brand = models.CharField(max_length=50, blank=True)
    card_last4 = models.CharField(max_length=4, blank=True)
    card_exp_month = models.PositiveSmallIntegerField(null=True, blank=True)
    card_exp_year = models.PositiveSmallIntegerField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payments_recorded",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-paid_at", "-created_at"]
        indexes = [
            models.Index(fields=["status", "-created_at"], name="pay_status_created_idx"),
            models.Index(fields=["invoice", "-created_at"], name="pay_invoice_created_idx"),
            models.Index(fields=["order", "-created_at"], name="pay_order_created_idx"),
            models.Index(
                fields=["provider", "status", "-created_at"],
                name="pay_provider_status_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.invoice} - {self.amount} {self.currency}"


class Refund(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="refunds")
    credit_note = models.ForeignKey(CreditNote, on_delete=models.PROTECT, related_name="refunds")
    payment = models.ForeignKey(
        Payment, on_delete=models.PROTECT, related_name="refunds", null=True, blank=True
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    currency = models.CharField(max_length=3, default="EUR")
    method = models.CharField(max_length=20, choices=Payment.Method.choices)
    refunded_on = models.DateField()
    reference = models.CharField(max_length=255, blank=True)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    provider = models.CharField(max_length=20, choices=Payment.Provider.choices, default=Payment.Provider.MANUAL)
    stripe_refund_id = EncryptedCharField(max_length=255, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="refunds_recorded",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-refunded_on", "-id"]

    def __str__(self) -> str:
        return f"{self.invoice} - {self.amount} {self.currency}"


class FinanceAuditLog(models.Model):
    action = models.CharField(max_length=100)
    message = models.TextField(blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="finance_audit_logs",
    )
    club = models.ForeignKey(
        Club, on_delete=models.SET_NULL, null=True, blank=True, related_name="finance_logs"
    )
    member = models.ForeignKey(
        Member, on_delete=models.SET_NULL, null=True, blank=True, related_name="finance_logs"
    )
    license = models.ForeignKey(
        License, on_delete=models.SET_NULL, null=True, blank=True, related_name="finance_logs"
    )
    order = models.ForeignKey(
        Order, on_delete=models.SET_NULL, null=True, blank=True, related_name="audit_logs"
    )
    invoice = models.ForeignKey(
        Invoice, on_delete=models.SET_NULL, null=True, blank=True, related_name="audit_logs"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["-created_at"], name="finlog_created_idx"),
            models.Index(
                fields=["action", "-created_at"],
                name="finlog_action_created_idx",
            ),
        ]

    def __str__(self):
        return f"{self.action} - {self.created_at:%Y-%m-%d}"


class ExpenseCategory(models.Model):
    name = models.CharField(max_length=100)
    code = models.SlugField(max_length=50)
    club = models.ForeignKey(
        Club,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="expense_categories",
    )
    sort_order = models.PositiveSmallIntegerField(default=100)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["code"],
                condition=Q(club__isnull=True),
                name="expcat_fed_code_uniq",
            ),
            models.UniqueConstraint(
                fields=["club", "code"],
                condition=Q(club__isnull=False),
                name="expcat_club_code_uniq",
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return str(self.name)


def generate_expense_number(expense_date: date | None = None) -> str:
    year = (expense_date or timezone.localdate()).year
    prefix = f"EXP-{year}-"
    last = (
        Expense.objects.filter(expense_number__startswith=prefix)
        .order_by("-expense_number")
        .values_list("expense_number", flat=True)
        .first()
    )
    sequence = 1
    if last:
        try:
            sequence = int(str(last).rsplit("-", 1)[-1]) + 1
        except (TypeError, ValueError):
            sequence = 1
    return f"{prefix}{sequence:04d}"


class Expense(models.Model):
    class Status(models.TextChoices):
        RECORDED = "recorded", "Recorded"
        PAID = "paid", "Paid"
        VOID = "void", "Void"

    expense_number = models.CharField(max_length=20, unique=True, editable=False)
    category = models.ForeignKey(
        ExpenseCategory, on_delete=models.PROTECT, related_name="expenses"
    )
    club = models.ForeignKey(
        Club,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expenses",
    )
    description = models.CharField(max_length=255)
    payee = models.CharField(max_length=255, blank=True)
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    currency = models.CharField(max_length=3, default="EUR")
    expense_date = models.DateField()
    due_date = models.DateField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.RECORDED
    )
    payment_method = models.CharField(
        max_length=20, choices=Payment.Method.choices, blank=True
    )
    reference = models.CharField(max_length=255, blank=True)
    notes = models.TextField(blank=True)
    receipt = models.FileField(
        upload_to="finance/receipts/expenses/",
        blank=True,
        validators=[FileExtensionValidator(["pdf", "jpg", "jpeg", "png", "webp"])],
    )
    ledger = models.CharField(
        max_length=20,
        choices=Order.Ledger.choices,
        default=Order.Ledger.FEDERATION,
        db_index=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expenses_recorded",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-expense_date", "-created_at"]
        indexes = [
            models.Index(fields=["status", "-expense_date"], name="exp_status_date_idx"),
            models.Index(fields=["category", "-expense_date"], name="exp_cat_date_idx"),
            models.Index(fields=["-expense_date"], name="exp_date_idx"),
            models.Index(fields=["ledger", "-expense_date"], name="exp_ledger_date_idx"),
        ]

    def clean(self):
        if self.amount is not None and self.amount <= Decimal("0.00"):
            raise ValidationError({"amount": "Amount must be greater than 0."})
        if self.status == self.Status.PAID and self.paid_at is None:
            raise ValidationError({"paid_at": "Paid expenses require a payment date."})
        if self.status != self.Status.PAID and self.paid_at is not None:
            raise ValidationError({"paid_at": "Only paid expenses can have a payment date."})
        if self.status == self.Status.VOID and self.paid_at is not None:
            raise ValidationError({"status": "Void expenses cannot remain paid."})

    def save(self, *args, **kwargs):
        if not self.expense_number:
            self.expense_number = generate_expense_number(self.expense_date)
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return str(self.expense_number)


def generate_income_number(income_date: date | None = None) -> str:
    year = (income_date or timezone.localdate()).year
    prefix = f"INC-{year}-"
    last = (
        Income.objects.filter(income_number__startswith=prefix)
        .order_by("-income_number")
        .values_list("income_number", flat=True)
        .first()
    )
    sequence = 1
    if last:
        try:
            sequence = int(str(last).rsplit("-", 1)[-1]) + 1
        except (TypeError, ValueError):
            sequence = 1
    return f"{prefix}{sequence:04d}"


class IncomeCategory(models.Model):
    name = models.CharField(max_length=100)
    code = models.SlugField(max_length=50)
    club = models.ForeignKey(
        Club,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="income_categories",
    )
    sort_order = models.PositiveSmallIntegerField(default=100)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["code"],
                condition=Q(club__isnull=True),
                name="inccat_fed_code_uniq",
            ),
            models.UniqueConstraint(
                fields=["club", "code"],
                condition=Q(club__isnull=False),
                name="inccat_club_code_uniq",
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return str(self.name)


class Income(models.Model):
    class Status(models.TextChoices):
        RECEIVED = "received", "Received"
        VOID = "void", "Void"

    income_number = models.CharField(max_length=20, unique=True, editable=False)
    category = models.ForeignKey(
        IncomeCategory, on_delete=models.PROTECT, related_name="incomes"
    )
    club = models.ForeignKey(
        Club,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="incomes",
    )
    description = models.CharField(max_length=255)
    payer = models.CharField(max_length=255, blank=True)
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    currency = models.CharField(max_length=3, default="EUR")
    income_date = models.DateField()
    received_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.RECEIVED
    )
    payment_method = models.CharField(
        max_length=20, choices=Payment.Method.choices, blank=True
    )
    reference = models.CharField(max_length=255, blank=True)
    notes = models.TextField(blank=True)
    receipt = models.FileField(
        upload_to="finance/receipts/incomes/",
        blank=True,
        validators=[FileExtensionValidator(["pdf", "jpg", "jpeg", "png", "webp"])],
    )
    ledger = models.CharField(
        max_length=20,
        choices=Order.Ledger.choices,
        default=Order.Ledger.FEDERATION,
        db_index=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="incomes_recorded",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-income_date", "-created_at"]
        indexes = [
            models.Index(fields=["status", "-income_date"], name="inc_status_date_idx"),
            models.Index(fields=["category", "-income_date"], name="inc_cat_date_idx"),
            models.Index(fields=["-income_date"], name="inc_date_idx"),
            models.Index(fields=["ledger", "-income_date"], name="inc_ledger_date_idx"),
        ]

    def clean(self):
        if self.amount is not None and self.amount <= Decimal("0.00"):
            raise ValidationError({"amount": "Amount must be greater than 0."})
        if self.status == self.Status.RECEIVED and self.received_at is None:
            raise ValidationError({"received_at": "Received income requires a received date."})
        if self.status == self.Status.VOID and self.received_at is not None:
            raise ValidationError({"status": "Void income cannot remain received."})

    def save(self, *args, **kwargs):
        if not self.income_number:
            self.income_number = generate_income_number(self.income_date)
        if self.status == self.Status.RECEIVED and self.received_at is None:
            self.received_at = timezone.now()
        if self.status == self.Status.VOID:
            self.received_at = None
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return str(self.income_number)


class FinanceYearOpening(models.Model):
    year = models.PositiveSmallIntegerField(unique=True)
    opening_cash = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    notes = models.TextField(blank=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="finance_year_openings_updated",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-year"]

    def __str__(self) -> str:
        return f"{self.year} opening cash {self.opening_cash}"


class ClubFinanceYearOpening(models.Model):
    club = models.ForeignKey(Club, on_delete=models.CASCADE, related_name="finance_year_openings")
    year = models.PositiveSmallIntegerField()
    opening_cash = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    notes = models.TextField(blank=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="club_finance_year_openings_updated",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-year"]
        constraints = [
            models.UniqueConstraint(fields=["club", "year"], name="club_fin_opening_year_uniq"),
        ]

    def __str__(self) -> str:
        return f"{self.club_id} {self.year} opening cash {self.opening_cash}"


def generate_bank_statement_number(period_end: date | None = None) -> str:
    year = (period_end or timezone.localdate()).year
    prefix = f"BST-{year}-"
    last = (
        BankStatement.objects.filter(statement_number__startswith=prefix)
        .order_by("-statement_number")
        .values_list("statement_number", flat=True)
        .first()
    )
    sequence = 1
    if last:
        try:
            sequence = int(str(last).rsplit("-", 1)[-1]) + 1
        except (TypeError, ValueError):
            sequence = 1
    return f"{prefix}{sequence:04d}"


class BankStatement(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        COMPLETED = "completed", "Completed"

    class SourceFormat(models.TextChoices):
        CSV = "csv", "CSV"
        CAMT053 = "camt053", "CAMT.053"

    statement_number = models.CharField(max_length=20, unique=True, editable=False)
    ledger = models.CharField(
        max_length=20,
        choices=Order.Ledger.choices,
        default=Order.Ledger.FEDERATION,
        db_index=True,
    )
    club = models.ForeignKey(
        Club,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="bank_statements",
    )
    period_start = models.DateField()
    period_end = models.DateField()
    opening_balance = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    closing_balance = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    currency = models.CharField(max_length=3, default="EUR")
    source_filename = models.CharField(max_length=255, blank=True)
    source_format = models.CharField(
        max_length=20, choices=SourceFormat.choices, default=SourceFormat.CSV
    )
    source_file = models.FileField(upload_to="finance/bank-statements/", blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bank_statements_imported",
    )
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-period_end", "-id"]
        indexes = [
            models.Index(fields=["ledger", "club", "-period_end"], name="bst_ledger_club_end_idx"),
        ]

    def save(self, *args, **kwargs):
        if not self.statement_number:
            self.statement_number = generate_bank_statement_number(self.period_end)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return str(self.statement_number)


class BankStatementLine(models.Model):
    class Status(models.TextChoices):
        UNMATCHED = "unmatched", "Unmatched"
        MATCHED = "matched", "Matched"
        IGNORED = "ignored", "Ignored"

    class Direction(models.TextChoices):
        CREDIT = "credit", "Credit"
        DEBIT = "debit", "Debit"

    class MatchKind(models.TextChoices):
        PAYMENT = "payment", "Payment"
        INCOME = "income", "Income"
        EXPENSE = "expense", "Expense"

    statement = models.ForeignKey(BankStatement, on_delete=models.CASCADE, related_name="lines")
    booked_on = models.DateField()
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    direction = models.CharField(max_length=10, choices=Direction.choices)
    description = models.CharField(max_length=255, blank=True)
    reference = models.CharField(max_length=255, blank=True)
    counterparty = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.UNMATCHED)
    match_kind = models.CharField(max_length=20, choices=MatchKind.choices, blank=True)
    payment = models.OneToOneField(
        "Payment",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bank_match",
    )
    income = models.OneToOneField(
        "Income",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bank_match",
    )
    expense = models.OneToOneField(
        "Expense",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bank_match",
    )
    matched_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bank_statement_matches",
    )
    matched_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["booked_on", "id"]
        indexes = [
            models.Index(fields=["statement", "status"], name="bstline_stmt_status_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.statement_id} {self.booked_on} {self.amount}"


class FinanceBudgetLine(models.Model):
    class Kind(models.TextChoices):
        LICENSE_FEES = "license_fees", "License / membership fees"
        INCOME = "income", "Other income"
        EXPENSE = "expense", "Expense"

    ledger = models.CharField(
        max_length=20,
        choices=Order.Ledger.choices,
        default=Order.Ledger.FEDERATION,
        db_index=True,
    )
    club = models.ForeignKey(
        Club,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="finance_budget_lines",
    )
    year = models.PositiveSmallIntegerField()
    kind = models.CharField(max_length=20, choices=Kind.choices)
    income_category = models.ForeignKey(
        IncomeCategory,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="budget_lines",
    )
    expense_category = models.ForeignKey(
        ExpenseCategory,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="budget_lines",
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="finance_budget_lines_updated",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["kind", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["ledger", "club", "year", "kind"],
                condition=Q(kind="license_fees", club__isnull=False),
                name="fin_budget_club_fees_uniq",
            ),
            models.UniqueConstraint(
                fields=["ledger", "year", "kind"],
                condition=Q(kind="license_fees", club__isnull=True),
                name="fin_budget_fed_fees_uniq",
            ),
            models.UniqueConstraint(
                fields=["ledger", "club", "year", "income_category"],
                condition=Q(kind="income", club__isnull=False),
                name="fin_budget_club_inc_uniq",
            ),
            models.UniqueConstraint(
                fields=["ledger", "year", "income_category"],
                condition=Q(kind="income", club__isnull=True),
                name="fin_budget_fed_inc_uniq",
            ),
            models.UniqueConstraint(
                fields=["ledger", "club", "year", "expense_category"],
                condition=Q(kind="expense", club__isnull=False),
                name="fin_budget_club_exp_uniq",
            ),
            models.UniqueConstraint(
                fields=["ledger", "year", "expense_category"],
                condition=Q(kind="expense", club__isnull=True),
                name="fin_budget_fed_exp_uniq",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.ledger} {self.year} {self.kind} {self.amount}"


def generate_print_job_number() -> str:
    return f"PRN-{uuid4().hex[:12].upper()}"


class CardFormatPreset(models.Model):
    code = models.SlugField(max_length=50, unique=True)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    width_mm = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    height_mm = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    is_custom = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return str(self.name)


class PaperProfile(models.Model):
    code = models.SlugField(max_length=50, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    card_format = models.ForeignKey(
        CardFormatPreset,
        on_delete=models.PROTECT,
        related_name="paper_profiles",
    )
    sheet_width_mm = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    sheet_height_mm = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    card_width_mm = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    card_height_mm = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    card_corner_radius_mm = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    margin_top_mm = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    margin_bottom_mm = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    margin_left_mm = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    margin_right_mm = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    horizontal_gap_mm = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    vertical_gap_mm = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    columns = models.PositiveSmallIntegerField(default=1)
    rows = models.PositiveSmallIntegerField(default=1)
    slot_count = models.PositiveSmallIntegerField(default=1)
    is_preset = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="paper_profiles_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def clean(self):
        super().clean()
        expected_slot_count = int(self.rows) * int(self.columns)
        if expected_slot_count != int(self.slot_count):
            raise ValidationError({"slot_count": "Slot count must equal rows * columns."})

    def __str__(self) -> str:
        return str(self.name)


class PrinterProfile(models.Model):
    name = models.CharField(max_length=120)
    x_offset_mm = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    y_offset_mm = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="printer_profiles_created",
    )

    class Meta:
        ordering = ["name", "id"]

    def __str__(self) -> str:
        return str(self.name)


class CardTemplate(models.Model):
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="card_templates_created",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="card_templates_updated",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["is_default"],
                condition=Q(is_default=True),
                name="unique_default_card_template",
            )
        ]
        ordering = ["name", "-created_at"]

    def __str__(self) -> str:
        return str(self.name)


def card_font_asset_upload_to(instance: "CardFontAsset", filename: str) -> str:
    extension = Path(filename or "").suffix.lower()
    return f"card_assets/fonts/{uuid4().hex}{extension}"


def card_image_asset_upload_to(instance: "CardImageAsset", filename: str) -> str:
    extension = Path(filename or "").suffix.lower()
    return f"card_assets/images/{uuid4().hex}{extension}"


class CardFontAsset(models.Model):
    name = models.CharField(max_length=120)
    file = models.FileField(upload_to=card_font_asset_upload_to, max_length=500)
    is_active = models.BooleanField(default=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="card_font_assets_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "-created_at"]
        indexes = [
            models.Index(fields=["is_active", "name"], name="cardfont_active_name_idx"),
        ]

    def __str__(self) -> str:
        return str(self.name)


class CardImageAsset(models.Model):
    name = models.CharField(max_length=120)
    image = models.ImageField(upload_to=card_image_asset_upload_to, max_length=500)
    is_active = models.BooleanField(default=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="card_image_assets_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "-created_at"]
        indexes = [
            models.Index(fields=["is_active", "name"], name="cardimg_active_name_idx"),
        ]

    def __str__(self) -> str:
        return str(self.name)


class CardTemplateVersion(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"

    template = models.ForeignKey(
        CardTemplate,
        on_delete=models.CASCADE,
        related_name="versions",
    )
    version_number = models.PositiveIntegerField()
    label = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    card_format = models.ForeignKey(
        CardFormatPreset,
        on_delete=models.PROTECT,
        related_name="template_versions",
    )
    paper_profile = models.ForeignKey(
        PaperProfile,
        on_delete=models.PROTECT,
        related_name="template_versions",
        null=True,
        blank=True,
    )
    design_payload = models.JSONField(default=dict, blank=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="card_template_versions_created",
    )
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="card_template_versions_published",
    )
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["template_id", "-version_number", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["template", "version_number"],
                name="unique_template_version_number",
            ),
        ]
        indexes = [
            models.Index(fields=["template", "status"], name="tmplv_template_status_idx"),
            models.Index(fields=["status", "-published_at"], name="tmplv_status_published_idx"),
        ]

    def clean(self):
        super().clean()
        if (
            self.paper_profile_id
            and self.card_format_id
            and self.paper_profile.card_format_id != self.card_format_id
        ):
            raise ValidationError(
                {"paper_profile": "Paper profile card format must match template card format."}
            )

    def save(self, *args, **kwargs):
        if self.pk:
            existing = CardTemplateVersion.objects.filter(pk=self.pk).first()
            if (
                existing
                and existing.status == CardTemplateVersion.Status.PUBLISHED
                and self.status == CardTemplateVersion.Status.PUBLISHED
            ):
                immutable_fields = [
                    "template_id",
                    "version_number",
                    "label",
                    "card_format_id",
                    "paper_profile_id",
                    "design_payload",
                    "notes",
                ]
                if any(
                    getattr(existing, field_name) != getattr(self, field_name)
                    for field_name in immutable_fields
                ):
                    raise ValidationError("Published template versions are immutable.")
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.template.name} v{self.version_number}"


class PrintJob(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    class Side(models.TextChoices):
        FRONT = "front", "Front"
        BACK = "back", "Back"
        BOTH = "both", "Both"

    job_number = models.CharField(
        max_length=20,
        unique=True,
        default=generate_print_job_number,
        editable=False,
    )
    club = models.ForeignKey(Club, on_delete=models.PROTECT, related_name="print_jobs")
    template_version = models.ForeignKey(
        CardTemplateVersion,
        on_delete=models.PROTECT,
        related_name="print_jobs",
    )
    paper_profile = models.ForeignKey(
        PaperProfile,
        on_delete=models.PROTECT,
        related_name="print_jobs",
        null=True,
        blank=True,
    )
    printer_profile = models.ForeignKey(
        PrinterProfile,
        on_delete=models.PROTECT,
        related_name="print_jobs",
        null=True,
        blank=True,
    )
    side = models.CharField(max_length=10, choices=Side.choices, default=Side.FRONT)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    total_items = models.PositiveIntegerField(default=0)
    selected_slots = models.JSONField(default=list, blank=True)
    include_bleed_guide = models.BooleanField(default=False)
    include_safe_area_guide = models.BooleanField(default=False)
    bleed_mm = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("2.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    safe_area_mm = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("3.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    metadata = models.JSONField(default=dict, blank=True)
    execution_metadata = models.JSONField(default=dict, blank=True)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="print_jobs_requested",
    )
    executed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="print_jobs_executed",
    )
    queued_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    execution_attempts = models.PositiveIntegerField(default=0)
    artifact_pdf = models.FileField(upload_to="print_jobs/artifacts/", blank=True)
    artifact_size_bytes = models.PositiveIntegerField(default=0)
    artifact_sha256 = models.CharField(max_length=64, blank=True)
    error_detail = models.TextField(blank=True)
    last_error_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["club", "status", "-created_at"], name="prjob_club_status_idx"),
            models.Index(fields=["status", "-created_at"], name="prjob_status_created_idx"),
        ]

    def __str__(self) -> str:
        return str(self.job_number)


class PrintJobItem(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PRINTED = "printed", "Printed"
        FAILED = "failed", "Failed"

    print_job = models.ForeignKey(
        PrintJob,
        on_delete=models.CASCADE,
        related_name="items",
    )
    member = models.ForeignKey(
        Member,
        on_delete=models.SET_NULL,
        related_name="print_job_items",
        null=True,
        blank=True,
    )
    license = models.ForeignKey(
        License,
        on_delete=models.SET_NULL,
        related_name="print_job_items",
        null=True,
        blank=True,
    )
    quantity = models.PositiveIntegerField(default=1)
    slot_index = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]
        indexes = [
            models.Index(fields=["print_job", "status"], name="pritem_job_status_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["print_job", "slot_index"],
                condition=Q(slot_index__isnull=False),
                name="pritem_unique_nonnull_slot_per_job",
            )
        ]

    def __str__(self) -> str:
        return f"{self.print_job.job_number} item {self.id}"


class DutyException(models.Model):
    """A superuser allowance for one separation rule, for one club or one invoice."""

    class Rule(models.TextChoices):
        OWN_CLUB = "own_club_override", "Own club override"
        OWN_INVOICE = "own_invoice_payment", "Own invoice payment"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="duty_exceptions",
    )
    rule = models.CharField(max_length=32, choices=Rule.choices)
    club = models.ForeignKey(
        "clubs.Club",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="duty_exceptions",
    )
    invoice = models.ForeignKey(
        "Invoice",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="duty_exceptions",
    )
    reason = models.CharField(max_length=255)
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="duty_exceptions_given",
    )
    valid_from = models.DateField()
    valid_until = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["user", "rule", "valid_until"], name="duty_exc_user_rule_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.user_id} {self.rule}"
