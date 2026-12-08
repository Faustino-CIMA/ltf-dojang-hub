from django import forms
from django.contrib import admin

from members.ssn_countries import SsnError, validate_ssn
from members.ssn_identity import member_ssn_taken
from members.ssn_mask import MASKED_SOCIAL_SECURITY_NUMBER, is_masked_social_security_number

from .models import (
    ClubLicenseFee,
    Committee,
    CommitteeMandate,
    Family,
    MedicalCheckup,
    MemberRecord,
    MembershipBilling,
    MembershipFee,
    MembershipYearConfirmation,
    Person,
    ShopItem,
    ShopSale,
    ShopSnapshot,
)
from .teams import WeightCategoryBand, WeightCategorySet


class MemberRecordAdminForm(forms.ModelForm):
    """The change form shows the mask. A masked submit keeps the stored number."""

    class Meta:
        model = MemberRecord
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["social_security_number"].widget = forms.TextInput()
        number = str(getattr(self.instance, "social_security_number", "") or "")
        if number and not self.is_bound:
            self.initial["social_security_number"] = MASKED_SOCIAL_SECURITY_NUMBER

    def clean_social_security_number(self):
        value = str(self.cleaned_data.get("social_security_number") or "").strip()
        current = str(getattr(self.instance, "social_security_number", "") or "")
        if is_masked_social_security_number(value):
            return current
        if not value:
            return ""
        posted = str(self.data.get("social_security_country") or "") if hasattr(self.data, "get") else ""
        country = str(posted or getattr(self.instance, "social_security_country", "") or "LU").strip().upper() or "LU"
        try:
            compact = validate_ssn(country, value)
        except SsnError as exc:
            raise forms.ValidationError("ssn_invalid") from exc
        member_id = getattr(self.instance, "member_id", None)
        if member_ssn_taken(country, compact, except_member_id=member_id):
            raise forms.ValidationError("ssn_taken")
        return compact


@admin.register(MemberRecord)
class MemberRecordAdmin(admin.ModelAdmin):
    form = MemberRecordAdminForm
    list_display = ("member", "joined_at", "nationality_1")


@admin.register(Person)
class PersonAdmin(admin.ModelAdmin):
    list_display = ("first_name", "last_name", "club")


@admin.register(MedicalCheckup)
class MedicalCheckupAdmin(admin.ModelAdmin):
    list_display = ("member", "checked_on", "valid_until")


@admin.register(Family)
class FamilyAdmin(admin.ModelAdmin):
    list_display = ("name", "club")


@admin.register(MembershipFee)
class MembershipFeeAdmin(admin.ModelAdmin):
    list_display = ("name", "club", "year", "amount")


@admin.register(MembershipBilling)
class MembershipBillingAdmin(admin.ModelAdmin):
    list_display = ("club", "year", "sequence", "label", "charges_license_fee")


@admin.register(ClubLicenseFee)
class ClubLicenseFeeAdmin(admin.ModelAdmin):
    list_display = ("club", "name", "amount")


@admin.register(MembershipYearConfirmation)
class MembershipYearConfirmationAdmin(admin.ModelAdmin):
    list_display = ("club", "year", "installment", "household_key", "confirmed_at")


@admin.register(Committee)
class CommitteeAdmin(admin.ModelAdmin):
    list_display = ("name", "scope", "club")


@admin.register(CommitteeMandate)
class CommitteeMandateAdmin(admin.ModelAdmin):
    list_display = ("committee", "role", "member", "person", "started_on", "ended_on", "recorded_by")


@admin.register(ShopItem)
class ShopItemAdmin(admin.ModelAdmin):
    list_display = ("sku", "name", "club", "sale_price", "is_active")


@admin.register(ShopSale)
class ShopSaleAdmin(admin.ModelAdmin):
    list_display = ("sale_number", "club", "total", "status", "created_at")


@admin.register(ShopSnapshot)
class ShopSnapshotAdmin(admin.ModelAdmin):
    list_display = ("club", "taken_at", "note")


class WeightCategoryBandInline(admin.TabularInline):
    model = WeightCategoryBand
    extra = 0


@admin.register(WeightCategorySet)
class WeightCategorySetAdmin(admin.ModelAdmin):
    list_display = ("code", "age_basis", "position", "source_note")
    inlines = [WeightCategoryBandInline]
