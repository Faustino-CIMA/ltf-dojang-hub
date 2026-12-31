"""Federation and club credit-note lists.

Refund status is derived from completed Refund rows on that credit note and
from whether the invoice received any payment. PDF layout is unchanged.
"""

from __future__ import annotations

import csv
import io
from datetime import date, datetime
from decimal import Decimal

from django.db.models import DecimalField, F, OuterRef, Prefetch, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce
from django.utils.dateparse import parse_date

from .models import CreditNote, CreditNoteLine, LicenseCancellationRequest, Payment, Refund

REFUND_NONE = "no_refund_due"
REFUND_DUE = "refund_due"
REFUND_PARTLY = "partly_refunded"
REFUND_REFUNDED = "refunded"
REFUND_STATUSES = {REFUND_NONE, REFUND_DUE, REFUND_PARTLY, REFUND_REFUNDED}

_DECIMAL = DecimalField(max_digits=10, decimal_places=2)


def credit_note_refund_status(*, amount: Decimal, refunded: Decimal, paid: Decimal) -> str:
    credited = amount or Decimal("0.00")
    returned = refunded or Decimal("0.00")
    received = paid or Decimal("0.00")
    if returned >= credited and credited > 0:
        return REFUND_REFUNDED
    if returned > 0:
        return REFUND_PARTLY
    if received > 0:
        return REFUND_DUE
    return REFUND_NONE


def _parse_day(raw: str | None) -> date | None:
    text = (raw or "").strip()
    if not text:
        return None
    parsed = parse_date(text)
    if parsed is not None:
        return parsed
    try:
        return datetime.strptime(text, "%d.%m.%Y").date()
    except ValueError:
        return None


def annotate_credit_notes(queryset):
    refunded = (
        Refund.objects.filter(credit_note_id=OuterRef("pk"), status=Refund.Status.COMPLETED)
        .values("credit_note_id")
        .annotate(total=Sum("amount"))
        .values("total")
    )
    paid = (
        Payment.objects.filter(invoice_id=OuterRef("invoice_id"), status=Payment.Status.PAID)
        .values("invoice_id")
        .annotate(total=Sum("amount"))
        .values("total")
    )
    return queryset.annotate(
        refunded_amount=Coalesce(Subquery(refunded[:1]), Value(Decimal("0.00")), output_field=_DECIMAL),
        paid_total_amount=Coalesce(Subquery(paid[:1]), Value(Decimal("0.00")), output_field=_DECIMAL),
    )


def credit_note_queryset():
    return annotate_credit_notes(
        CreditNote.objects.select_related("invoice", "invoice__club", "invoice__order", "invoice__member")
        .prefetch_related(
            Prefetch("lines", queryset=CreditNoteLine.objects.order_by("id")),
            Prefetch(
                "license_cancellation_requests",
                queryset=LicenseCancellationRequest.objects.order_by("id"),
            ),
        )
        .order_by("-created_at", "-id")
    )


def apply_credit_note_filters(queryset, params):
    note_id = (params.get("id") or "").strip()
    if note_id:
        try:
            queryset = queryset.filter(pk=int(note_id))
        except (TypeError, ValueError):
            return queryset.none()

    club_id = (params.get("club_id") or "").strip()
    if club_id:
        try:
            queryset = queryset.filter(invoice__club_id=int(club_id))
        except (TypeError, ValueError):
            return queryset.none()

    search = (params.get("q") or "").strip()
    if search:
        queryset = queryset.filter(
            Q(credit_number__icontains=search)
            | Q(invoice__invoice_number__icontains=search)
            | Q(invoice__club__name__icontains=search)
            | Q(invoice__bill_to_name__icontains=search)
            | Q(invoice__member__first_name__icontains=search)
            | Q(invoice__member__last_name__icontains=search)
            | Q(lines__member_name_snapshot__icontains=search)
        ).distinct()

    date_from = _parse_day(params.get("date_from"))
    if date_from is not None:
        queryset = queryset.filter(created_at__date__gte=date_from)
    date_to = _parse_day(params.get("date_to"))
    if date_to is not None:
        queryset = queryset.filter(created_at__date__lte=date_to)

    refund_status = (params.get("refund_status") or "").strip()
    if refund_status in REFUND_STATUSES:
        if "refunded_amount" not in queryset.query.annotations:
            queryset = annotate_credit_notes(queryset)
        if refund_status == REFUND_REFUNDED:
            queryset = queryset.filter(refunded_amount__gte=F("amount"))
        elif refund_status == REFUND_PARTLY:
            queryset = queryset.filter(refunded_amount__gt=Decimal("0.00"), refunded_amount__lt=F("amount"))
        elif refund_status == REFUND_DUE:
            queryset = queryset.filter(refunded_amount=Decimal("0.00"), paid_total_amount__gt=Decimal("0.00"))
        else:
            queryset = queryset.filter(refunded_amount=Decimal("0.00"), paid_total_amount=Decimal("0.00"))
    return queryset


def members_summary(note: CreditNote) -> str:
    names = []
    seen = set()
    for line in note.lines.all():
        name = (line.member_name_snapshot or "").strip()
        if name and name not in seen:
            seen.add(name)
            names.append(name)
    if names:
        return ", ".join(names)
    member = getattr(note.invoice, "member", None)
    if member is not None:
        return f"{member.last_name} {member.first_name}".strip()
    return (note.invoice.bill_to_name or "").strip()


def serialize_credit_note_row(note: CreditNote) -> dict:
    refunded = getattr(note, "refunded_amount", None)
    if refunded is None:
        refunded = note.refunds.filter(status=Refund.Status.COMPLETED).aggregate(total=Sum("amount"))["total"]
    paid = getattr(note, "paid_total_amount", None)
    if paid is None:
        paid = note.invoice.paid_total()
    request = next(iter(note.license_cancellation_requests.all()), None)
    invoice = note.invoice
    return {
        "id": note.id,
        "credit_number": note.credit_number,
        "created_at": note.created_at,
        "club_id": invoice.club_id,
        "club_name": invoice.club.name if invoice.club_id else "",
        "invoice_id": invoice.id,
        "invoice_number": invoice.invoice_number,
        "members_summary": members_summary(note),
        "amount": f"{note.amount:.2f}",
        "currency": invoice.currency,
        "reason": note.reason,
        "refund_status": credit_note_refund_status(
            amount=note.amount,
            refunded=refunded or Decimal("0.00"),
            paid=paid or Decimal("0.00"),
        ),
        "refunded_amount": f"{(refunded or Decimal('0.00')):.2f}",
        "has_pdf": bool(note.pdf_sha256),
        "cancellation_request_id": request.id if request is not None else None,
    }


def credit_notes_csv(rows: list[dict]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "credit_number",
            "date",
            "club",
            "invoice_number",
            "members",
            "amount",
            "currency",
            "refund_status",
            "cancellation_request_id",
        ]
    )
    for row in rows:
        created = row["created_at"]
        if hasattr(created, "date"):
            day = created.date().isoformat()
        else:
            day = str(created)[:10]
        writer.writerow(
            [
                row["credit_number"],
                day,
                row["club_name"],
                row["invoice_number"],
                row["members_summary"],
                row["amount"],
                row["currency"],
                row["refund_status"],
                row["cancellation_request_id"] or "",
            ]
        )
    return buffer.getvalue()
