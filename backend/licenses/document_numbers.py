"""Gap-free yearly numbers for new invoices and credit notes.

The counter row is locked in the same database transaction as the document.
A rolled-back transaction puts the number back. A draft takes no number.
Existing INV- and CN- tokens are left as they were stored.
"""

from __future__ import annotations

import re

from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import DocumentNumberSequence, Invoice, Order

_YEARLY_NUMBER = re.compile(r"^(?:INV|CN)-(?:\d{4}-\d+|(?:LTF|C\d+)-\d{4}-\d+)$")


def invoice_needs_number(invoice: Invoice) -> bool:
    if str(invoice.invoice_number or "").strip():
        return False
    return invoice.status != Invoice.Status.DRAFT


def is_unissued_draft(invoice: Invoice) -> bool:
    """A draft that was never issued. A yearly number is never thrown away."""
    if invoice.status != Invoice.Status.DRAFT or invoice.issued_at is not None:
        return False
    number = str(invoice.invoice_number or "").strip()
    return _YEARLY_NUMBER.match(number) is None


def allocate_invoice_number(invoice: Invoice) -> str:
    """Next invoice number. The caller holds the transaction that saves the row."""
    moment = invoice.issued_at or timezone.now()
    if timezone.is_naive(moment):
        moment = timezone.make_aware(moment, timezone.get_current_timezone())
    year = timezone.localtime(moment).year
    club_id = _issuer_club_id(invoice.order.ledger, invoice.club_id)
    value = _next_value(kind=DocumentNumberSequence.Kind.INVOICE, year=year, club_id=club_id)
    return f"INV-{_issuer_prefix(invoice.order.ledger, club_id)}-{year}-{value:03d}"


def allocate_credit_note_number(note) -> str:
    """Next credit-note number, using the invoice's issuer and today's Luxembourg date."""
    invoice = note.invoice
    year = timezone.localdate().year
    club_id = _issuer_club_id(invoice.order.ledger, invoice.club_id)
    value = _next_value(kind=DocumentNumberSequence.Kind.CREDIT_NOTE, year=year, club_id=club_id)
    return f"CN-{_issuer_prefix(invoice.order.ledger, club_id)}-{year}-{value:03d}"


def allocate_order_number(order: Order) -> str:
    """Next order number for this issuer and the current Luxembourg year."""
    year = timezone.localdate().year
    club_id = _issuer_club_id(order.ledger, order.club_id)
    value = _next_value(kind=DocumentNumberSequence.Kind.ORDER, year=year, club_id=club_id)
    return f"ORD-{_issuer_prefix(order.ledger, club_id)}-{year}-{value:03d}"


def issuer_scope(ledger: str, club_id: int | None) -> str:
    if ledger == Order.Ledger.CLUB:
        return f"club-{club_id}"
    return "federation"


def _issuer_club_id(ledger: str, club_id: int | None) -> int | None:
    if ledger == Order.Ledger.CLUB:
        return club_id
    return None


def _issuer_prefix(ledger: str, club_id: int | None) -> str:
    if ledger != Order.Ledger.CLUB or club_id is None:
        return "LTF"
    from clubs.models import Club

    code = Club.objects.filter(pk=club_id).values_list("code", flat=True).first()
    from clubs.club_code import format_club_code

    return str(code or format_club_code(club_id))


def _next_value(*, kind: str, year: int, club_id: int | None) -> int:
    lookup = {"kind": kind, "year": year, "club_id": club_id}
    with transaction.atomic():
        try:
            row, _created = DocumentNumberSequence.objects.get_or_create(
                **lookup,
                defaults={"last_value": 0},
            )
        except IntegrityError:
            row = DocumentNumberSequence.objects.get(**lookup)
        row = DocumentNumberSequence.objects.select_for_update().get(pk=row.pk)
        row.last_value += 1
        row.save(update_fields=["last_value"])
        return row.last_value
