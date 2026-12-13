"""Read-only label for a paid license that starts later. The stored status stays pending."""

from __future__ import annotations

from datetime import date

from django.utils import timezone

from .validity import placeholder_activation_block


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


def stuck_paid_pending_orders(queryset, today: date | None = None):
    from .models import License, Order

    day = today or timezone.localdate()
    return queryset.filter(
        status=Order.Status.PAID,
        items__license__status=License.Status.PENDING,
        items__license__start_date__lte=day,
    ).distinct()
