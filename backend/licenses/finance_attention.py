"""Finance attention items shared by the overview and the Notices inbox."""

from __future__ import annotations

from datetime import timedelta

from django.db.models import Count, Q
from django.utils import timezone

from .display_status import scheduled_license_queryset, stuck_paid_pending_orders
from .finance_reports import aging_summary
from .ledgers import federation_q
from .models import Invoice, LicensePrice, LicenseType, Order, Payment


def finance_attention_notices(today=None) -> list[dict]:
    """Open finance notices. A prepaid future license stays info, not a warning."""
    today = today or timezone.localdate()
    now = timezone.now()
    overdue_cutoff = now - timedelta(days=7)
    thirty_days_ago = now - timedelta(days=30)
    federation_orders = Order.objects.filter(federation_q())
    federation_invoices = Invoice.objects.filter(federation_q(through_order=True))
    federation_payments = Payment.objects.filter(federation_q(through_order=True))

    overdue = federation_invoices.filter(status=Invoice.Status.ISSUED).filter(
        Q(issued_at__lte=overdue_cutoff) | Q(issued_at__isnull=True, created_at__lte=overdue_cutoff)
    ).count()
    aging = aging_summary(federation_invoices.filter(status=Invoice.Status.ISSUED).select_related("club"))
    receivables = next(
        (int(bucket["count"]) for bucket in aging["buckets"] if bucket["key"] == "days_90_plus"),
        0,
    )
    available_type_ids = set(LicenseType.objects.available().values_list("id", flat=True))
    priced = set(
        LicensePrice.objects.filter(
            license_type_id__in=available_type_ids,
            effective_from__lte=today,
        )
        .values_list("license_type_id", flat=True)
        .distinct()
    )
    missing_price = max(len(available_type_ids) - len(priced), 0)
    pending_licenses = stuck_paid_pending_orders(federation_orders, today).count()
    failed_payments = federation_payments.filter(
        status__in=[Payment.Status.FAILED, Payment.Status.CANCELLED],
        created_at__gte=thirty_days_ago,
    ).count()
    scheduled_rows = list(
        scheduled_license_queryset(today).values("year").annotate(count=Count("id", distinct=True)).order_by("year")
    )

    rows = []
    if overdue:
        rows.append(_row("issued_invoices_overdue_7d", overdue, "critical", "/dashboard/ltf-finance/invoices?issue=overdue_7d"))
    if receivables:
        rows.append(_row("receivables_90_plus", receivables, "warning", "/dashboard/ltf-finance/invoices?issue=aging_90"))
    if missing_price:
        rows.append(
            _row(
                "license_types_without_active_price",
                missing_price,
                "warning",
                "/dashboard/ltf-finance/license-settings?issue=missing_price",
            )
        )
    if pending_licenses:
        rows.append(
            _row(
                "paid_orders_with_pending_licenses",
                pending_licenses,
                "warning",
                "/dashboard/ltf-finance/orders?issue=paid_pending_licenses",
            )
        )
    if failed_payments:
        rows.append(
            _row(
                "failed_or_cancelled_payments_30d",
                failed_payments,
                "info",
                "/dashboard/ltf-finance/payments?issue=failed_or_cancelled_30d",
            )
        )
    from .cancellations import pending_cancellation_notices

    rows.extend(pending_cancellation_notices())
    for row in scheduled_rows:
        count = int(row["count"])
        year = int(row["year"])
        if count:
            rows.append(
                _row(
                    "scheduled_licenses",
                    count,
                    "info",
                    "/dashboard/ltf-finance/orders?issue=scheduled_licenses",
                    year=year,
                )
            )
    return rows


def _row(key: str, count: int, severity: str, href: str, year: int | None = None) -> dict:
    payload = {
        "id": f"finance-{key}" if year is None else f"finance-{key}-{year}",
        "kind": "finance_attention",
        "key": key,
        "count": count,
        "severity": severity,
        "href": href,
        "member_id": None,
        "name": "",
        "club_id": None,
        "opened_at": None,
    }
    if year is not None:
        payload["year"] = year
    return payload
