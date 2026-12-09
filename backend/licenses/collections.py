from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import CreditNote, FinanceAuditLog, Invoice, Order

REMINDER_COOLDOWN = timedelta(days=3)


def create_credit_note(invoice: Invoice, *, amount: Decimal, reason: str, actor=None) -> CreditNote:
    if invoice.status not in {Invoice.Status.DRAFT, Invoice.Status.ISSUED}:
        raise ValidationError({"detail": "Credit notes can only be added to unpaid invoices."})
    outstanding = invoice.outstanding()
    if amount <= 0:
        raise ValidationError({"amount": "Enter an amount greater than zero."})
    if amount > outstanding:
        raise ValidationError({"amount": "Credit cannot exceed the outstanding balance."})
    note = CreditNote.objects.create(
        invoice=invoice,
        amount=amount,
        reason=reason.strip(),
        created_by=actor if actor and getattr(actor, "is_authenticated", False) else None,
    )
    FinanceAuditLog.objects.create(
        action="invoice.credited",
        message=f"Credit note {note.credit_number} for {note.amount} {invoice.currency}.",
        actor=note.created_by,
        club=invoice.club,
        member=invoice.member,
        order=invoice.order,
        invoice=invoice,
        metadata={
            "credit_note_id": note.id,
            "amount": str(note.amount),
            "reason": note.reason,
            "outstanding": str(invoice.outstanding()),
        },
    )
    settle_invoice_if_cleared(invoice, actor=actor)
    return note


def cancel_unpaid_invoice(invoice: Invoice, *, reason: str, actor=None) -> Invoice:
    """Void an issued invoice that has not been paid. Does not activate licences."""
    cleaned = str(reason or "").strip()
    if not cleaned:
        raise ValidationError({"detail": "reason_required"})
    if len(cleaned) > 255:
        cleaned = cleaned[:255]
    with transaction.atomic():
        locked = Invoice.objects.select_for_update().get(pk=invoice.pk)
        order = Order.objects.select_for_update().get(pk=locked.order_id)
        if locked.status == Invoice.Status.VOID:
            raise ValidationError({"detail": "invoice_already_void"})
        if locked.status == Invoice.Status.PAID or locked.paid_total() > 0:
            raise ValidationError({"detail": "invoice_has_payments"})
        if locked.status != Invoice.Status.ISSUED:
            raise ValidationError({"detail": "invoice_not_issued"})
        outstanding = locked.outstanding()
        if outstanding < Decimal("0.01"):
            raise ValidationError({"detail": "invoice_not_issued"})
        note = CreditNote.objects.create(
            invoice=locked,
            amount=outstanding,
            reason=cleaned,
            created_by=actor if actor and getattr(actor, "is_authenticated", False) else None,
        )
        locked.status = Invoice.Status.VOID
        locked.save(update_fields=["status", "updated_at"])
        order.status = Order.Status.CANCELLED
        order.save(update_fields=["status", "updated_at"])
        from .services import cancel_pending_payments_for_invoice

        cancel_pending_payments_for_invoice(locked)
        FinanceAuditLog.objects.create(
            action="invoice.cancelled",
            message=f"Credit note {note.credit_number} cancelled {locked.invoice_number}.",
            actor=note.created_by,
            club=locked.club,
            member=locked.member,
            order=order,
            invoice=locked,
            metadata={
                "credit_note_id": note.id,
                "credit_number": note.credit_number,
                "amount": str(note.amount),
                "reason": note.reason,
            },
        )
    return reload_invoice(locked)


def settle_invoice_if_cleared(invoice: Invoice, *, actor=None) -> Invoice:
    """When credits (and payments) cover the total, close the invoice and activate licenses."""
    invoice = reload_invoice(invoice)
    if invoice.status == Invoice.Status.VOID:
        return invoice
    if invoice.outstanding() > 0:
        return invoice
    if invoice.status == Invoice.Status.PAID and invoice.order.status == Order.Status.PAID:
        return invoice
    from .services import apply_payment_and_activate

    apply_payment_and_activate(
        invoice.order,
        actor=actor,
        message="Invoice settled by credit note.",
        record_payment=False,
    )
    return reload_invoice(invoice)


def can_send_reminder(invoice: Invoice) -> tuple[bool, str]:
    if invoice.status != Invoice.Status.ISSUED:
        return False, "Reminders can only be sent for issued invoices."
    if invoice.outstanding() <= 0:
        return False, "This invoice has no outstanding balance."
    if invoice.last_reminded_at and timezone.now() - invoice.last_reminded_at < REMINDER_COOLDOWN:
        return False, "A reminder was already sent recently."
    return True, ""


def mark_invoice_reminded(invoice: Invoice, actor=None) -> None:
    invoice.last_reminded_at = timezone.now()
    invoice.save(update_fields=["last_reminded_at", "updated_at"])
    FinanceAuditLog.objects.create(
        action="invoice.reminder_queued",
        message=f"Payment reminder queued for {invoice.invoice_number}.",
        actor=actor if actor and getattr(actor, "is_authenticated", False) else None,
        club=invoice.club,
        member=invoice.member,
        order=invoice.order,
        invoice=invoice,
    )


def reload_invoice(invoice: Invoice) -> Invoice:
    return (
        Invoice.objects.select_related("club", "member", "order")
        .prefetch_related("credit_notes", "payments")
        .get(pk=invoice.pk)
    )


def assert_ledger_for_actor(invoice: Invoice, *, club_side: bool) -> None:
    ledger = invoice.order.ledger if invoice.order_id else Order.Ledger.FEDERATION
    if club_side and ledger != Order.Ledger.CLUB:
        raise ValidationError({"detail": "Federation invoices are managed in LTF Finance."})
    if not club_side and ledger != Order.Ledger.FEDERATION:
        raise ValidationError({"detail": "Club invoices are confidential to the club."})
