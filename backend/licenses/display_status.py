"""Read-only label for a paid license that starts later. The stored status stays pending."""

from __future__ import annotations

from datetime import date

from django.db.models import Exists, OuterRef
from django.utils import timezone

from .validity import placeholder_activation_block

STUCK_REASON_BLOCKED_BY_ACTIVE = "blocked_by_active"
STUCK_REASON_YEAR_ENDED = "year_ended"
STUCK_REASON_COULD_NOT_ACTIVATE = "could_not_activate"
STUCK_REASON_LICENSE_HOLD = "license_hold_active"


def license_display(license_record, today: date | None = None) -> tuple[str, date | None]:
    """Return (display_status, scheduled_activation_date)."""
    day = today or timezone.localdate()
    cached = getattr(license_record, "_license_display_cache", None)
    if cached is not None and cached[0] == day:
        return cached[1]
    result = _license_display(license_record, day)
    license_record._license_display_cache = (day, result)
    return result


def _license_display(license_record, today: date) -> tuple[str, date | None]:
    status = str(license_record.status or "")
    if status != "pending":
        return status, None
    if placeholder_activation_block(license_record, today) != "deferred":
        return status, None
    if not _paid_order(license_record):
        return status, None
    return "scheduled", license_record.start_date


def _paid_order(license_record) -> bool:
    cache = getattr(license_record, "_prefetched_objects_cache", {})
    items = cache.get("order_items")
    if items is None:
        items = license_record.order_items.select_related("order")
    for item in items:
        order = getattr(item, "order", None)
        if order is not None and order.status == "paid":
            return True
    return False


def scheduled_license_queryset(today: date | None = None):
    from .models import License, Order
    from .validity import unlocked_duration_q

    day = today or timezone.localdate()
    return (
        License.objects.filter(
            status=License.Status.PENDING,
            start_date__gt=day,
            order_items__order__status=Order.Status.PAID,
            order_items__order__ledger=Order.Ledger.FEDERATION,
        )
        .exclude(unlocked_duration_q())
        .distinct()
    )


def stuck_paid_pending_licenses(today: date | None = None):
    """Paid-order licenses that should already be active, excluding an open cancellation."""
    from .models import License, LicenseCancellationLine

    day = today or timezone.localdate()
    pending_cancellation = LicenseCancellationLine.objects.filter(
        license_id=OuterRef("pk"),
        status=LicenseCancellationLine.Status.PENDING,
    )
    return License.objects.filter(
        status=License.Status.PENDING,
        start_date__lte=day,
    ).exclude(Exists(pending_cancellation))


def stuck_paid_pending_orders(queryset, today: date | None = None):
    from .models import Order

    day = today or timezone.localdate()
    return queryset.filter(
        status=Order.Status.PAID,
        items__license__in=stuck_paid_pending_licenses(day),
    ).distinct()


def _member_display_name(member) -> str:
    if member is None:
        return ""
    return f"{member.last_name} {member.first_name}".strip()


def _has_pending_cancellation(license_record) -> bool:
    pending = getattr(license_record, "has_pending_cancellation", None)
    if pending is not None:
        return bool(pending)
    cache = getattr(license_record, "_prefetched_objects_cache", {})
    lines = cache.get("cancellation_lines")
    if lines is not None:
        from .models import LicenseCancellationLine

        return any(line.status == LicenseCancellationLine.Status.PENDING for line in lines)
    from .cancellations import license_activation_blocked

    return license_activation_blocked(license_record)


def _active_conflict(license_record):
    from .models import License
    from .policy import find_conflicting_licenses

    conflicts = find_conflicting_licenses(
        member_ids=[license_record.member_id],
        license_type=license_record.license_type,
        target_year=license_record.year,
        period_start=license_record.start_date,
        period_end=license_record.end_date,
        exclude_license_ids=[license_record.id],
    ).filter(status=License.Status.ACTIVE)
    same_year = conflicts.filter(year=license_record.year).first()
    return same_year or conflicts.first()


def stuck_license_reason(license_record, today: date | None = None) -> dict | None:
    """Why a paid pending license that should already be active is still pending."""
    from .models import License

    day = today or timezone.localdate()
    if license_record.status != License.Status.PENDING:
        return None
    if license_record.start_date > day:
        return None
    if _has_pending_cancellation(license_record):
        return None

    payload = {
        "license_id": license_record.id,
        "member_name": _member_display_name(getattr(license_record, "member", None)),
        "license_type_name": getattr(license_record.license_type, "name", "") or "",
        "year": license_record.year,
        "code": STUCK_REASON_COULD_NOT_ACTIVATE,
        "conflicting_license_name": "",
        "conflicting_license_year": None,
        "hold_until": None,
    }
    from disciplinary.holds import member_hold_block

    hold = member_hold_block(getattr(license_record, "member", None), day)
    if hold is not None:
        payload["code"] = STUCK_REASON_LICENSE_HOLD
        payload["hold_until"] = hold["until"].isoformat() if hold.get("until") else None
        return payload
    if license_record.end_date < day:
        payload["code"] = STUCK_REASON_YEAR_ENDED
        return payload
    conflict = _active_conflict(license_record)
    if conflict is not None:
        payload["code"] = STUCK_REASON_BLOCKED_BY_ACTIVE
        payload["conflicting_license_name"] = conflict.license_type.name
        payload["conflicting_license_year"] = conflict.year
    return payload


def order_stuck_license_reasons(order, today: date | None = None) -> list[dict]:
    from .models import Order

    if order.status != Order.Status.PAID:
        return []
    day = today or timezone.localdate()
    reasons = []
    cache = getattr(order, "_prefetched_objects_cache", {})
    items = cache.get("items")
    if items is None:
        items = order.items.select_related("license", "license__member", "license__license_type")
    for item in items:
        license_record = getattr(item, "license", None)
        if license_record is None:
            continue
        reason = stuck_license_reason(license_record, day)
        if reason is not None:
            reasons.append(reason)
    return reasons
