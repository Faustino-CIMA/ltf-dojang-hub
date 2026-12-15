"""Renewal window, reminder days, and grace for club modules.

The stored row is ModuleSubscriptionSettings. Renewal opens
renewal_notice_days before the end (30). Reminders go out on that day,
payment_warning_days before the end (7), and on the end date. After the end
date the module stays usable for payment_window_days (30), then it is read-only.
"""

from __future__ import annotations

from datetime import date, timedelta

from django.utils import timezone

from .models import ModulePurchase, ModuleSubscriptionSettings


def load_policy(settings_row: ModuleSubscriptionSettings | None = None) -> ModuleSubscriptionSettings:
    return settings_row or ModuleSubscriptionSettings.load()


def renewal_window_days(settings_row: ModuleSubscriptionSettings | None = None) -> int:
    return int(load_policy(settings_row).renewal_notice_days)


def reminder_offsets(settings_row: ModuleSubscriptionSettings | None = None) -> tuple[int, int, int]:
    row = load_policy(settings_row)
    return (int(row.renewal_notice_days), int(row.payment_warning_days), 0)


def grace_days(settings_row: ModuleSubscriptionSettings | None = None) -> int:
    return int(load_policy(settings_row).payment_window_days)


def access_for_end(ends_at: date | None, today: date, settings_row: ModuleSubscriptionSettings | None = None) -> str:
    """active, grace, or readonly. A missing end date stays active."""
    if ends_at is None or today <= ends_at:
        return "active"
    if today <= ends_at + timedelta(days=grace_days(settings_row)):
        return "grace"
    return "readonly"


def purchase_access(purchase: ModulePurchase, today: date, settings_row: ModuleSubscriptionSettings | None = None) -> str:
    if purchase.status == ModulePurchase.Status.CANCELLED:
        return "off"
    return access_for_end(purchase.ends_at, today, settings_row)


def module_access_for_club(club_id: int, module_id: str, today: date | None = None) -> str:
    """Best access among purchases that cover this module. Assigned with no end date stays active."""
    from modules.entitlements import is_club_assigned

    today = today or timezone.localdate()
    if not is_club_assigned(module_id, club_id):
        return "off"
    purchases = ModulePurchase.objects.filter(
        club_id=club_id,
        status=ModulePurchase.Status.ACTIVE,
    ).exclude(automation_hold="grandfathered")
    states = []
    for purchase in purchases:
        if module_id not in [str(item) for item in (purchase.module_ids or [])]:
            continue
        states.append(purchase_access(purchase, today))
    if not states:
        return "active"
    if "active" in states:
        return "active"
    if "grace" in states:
        return "grace"
    return "readonly"


def module_writes_allowed(user, club_id: int | None, module_id: str) -> bool:
    """Read-only after grace blocks club writes. LTF Finance and LTF Admin are not blocked."""
    if user and getattr(user, "is_authenticated", False):
        if getattr(user, "is_superuser", False) or getattr(user, "role", "") in {"ltf_admin", "ltf_finance"}:
            return True
    if club_id is None:
        return True
    return module_access_for_club(club_id, module_id) != "readonly"


def can_renew(purchase: ModulePurchase, today: date, settings_row: ModuleSubscriptionSettings | None = None) -> bool:
    if purchase.ends_at is None or purchase.automation_hold:
        return False
    if purchase.status != ModulePurchase.Status.ACTIVE:
        return False
    return today >= purchase.ends_at - timedelta(days=renewal_window_days(settings_row))
