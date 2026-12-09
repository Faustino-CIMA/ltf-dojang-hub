from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import CreditNote, FinanceAuditLog, Invoice, Order, Payment, Refund

MANUAL_REFUND_METHODS = {
    Payment.Method.BANK_TRANSFER,
    Payment.Method.CASH,
    Payment.Method.OFFLINE,
    Payment.Method.OTHER,
}

REMINDER_COOLDOWN = timedelta(days=3)


def create_credit_note(invoice: Invoice, *, amount: Decimal, reason: str, actor=None) -> CreditNote:
    if invoice.status == Invoice.Status.VOID:
        raise ValidationError({"detail": "invoice_already_void"})
    if invoice.status not in {Invoice.Status.DRAFT, Invoice.Status.ISSUED, Invoice.Status.PAID}:
        raise ValidationError({"detail": "credit_exceeds_invoice"})
    room = invoice.total - invoice.credited_total()
    if amount <= 0 or amount > room:
        raise ValidationError({"detail": "credit_exceeds_invoice"})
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
            "refund_due": str(invoice.money_to_return()),
        },
    )
    _apply_credit_effect(invoice, actor=actor)
    return note


def _apply_credit_effect(invoice: Invoice, *, actor=None) -> Invoice:
    """Close a cleared debt. A refund due does not activate a licence."""
    invoice = reload_invoice(invoice)
    if invoice.status == Invoice.Status.VOID:
        return invoice
    if invoice.money_to_return() > 0:
        if invoice.status != Invoice.Status.PAID:
            invoice.status = Invoice.Status.PAID
            invoice.save(update_fields=["status", "updated_at"])
        return reload_invoice(invoice)
    if invoice.outstanding() > 0:
        return invoice
    ledger = invoice.order.ledger if invoice.order_id else Order.Ledger.FEDERATION
    if ledger == Order.Ledger.CLUB:
        if invoice.status != Invoice.Status.PAID:
            invoice.status = Invoice.Status.PAID
            invoice.paid_at = invoice.paid_at or timezone.now()
            invoice.save(update_fields=["status", "paid_at", "updated_at"])
        return reload_invoice(invoice)
    return settle_invoice_if_cleared(invoice, actor=actor)


def cancel_unpaid_invoice(invoice: Invoice, *, reason: str, actor=None) -> Invoice:
    """Void an issued or paid invoice. The order stays cancelled until the refunds cover it."""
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
        if locked.status not in {Invoice.Status.ISSUED, Invoice.Status.PAID}:
            raise ValidationError({"detail": "invoice_not_issued"})
        room = locked.total - locked.credited_total()
        note = None
        if room >= Decimal("0.01"):
            note = CreditNote.objects.create(
                invoice=locked,
                amount=room,
                reason=cleaned,
                created_by=actor if actor and getattr(actor, "is_authenticated", False) else None,
            )
        locked.status = Invoice.Status.VOID
        locked.save(update_fields=["status", "updated_at"])
        # The money has not gone back yet. refunded is set when the refunds cover it.
        order.status = Order.Status.CANCELLED
        order.save(update_fields=["status", "updated_at"])
        from .services import cancel_pending_payments_for_invoice

        cancel_pending_payments_for_invoice(locked)
        FinanceAuditLog.objects.create(
            action="invoice.cancelled",
            message=(
                f"Credit note {note.credit_number} cancelled {locked.invoice_number}."
                if note is not None
                else f"Invoice {locked.invoice_number} cancelled."
            ),
            actor=actor if actor and getattr(actor, "is_authenticated", False) else None,
            club=locked.club,
            member=locked.member,
            order=order,
            invoice=locked,
            metadata={
                "credit_note_id": note.id if note is not None else None,
                "credit_number": note.credit_number if note is not None else "",
                "amount": str(note.amount) if note is not None else "0.00",
                "reason": cleaned,
            },
        )
    return reload_invoice(locked)


def record_manual_refund(
    invoice: Invoice,
    *,
    amount: Decimal,
    method: str,
    refunded_on: date,
    reference: str = "",
    actor=None,
) -> Invoice:
    if method not in MANUAL_REFUND_METHODS:
        raise ValidationError({"detail": "refund_method_manual"})
    if amount <= 0:
        raise ValidationError({"detail": "refund_exceeds_paid"})
    with transaction.atomic():
        locked = Invoice.objects.select_for_update().get(pk=invoice.pk)
        if amount > locked.money_to_return():
            raise ValidationError({"detail": "refund_exceeds_paid"})
        note = locked.credit_notes.order_by("-id").first()
        if note is None:
            raise ValidationError({"detail": "refund_exceeds_paid"})
        refund = Refund.objects.create(
            invoice=locked,
            credit_note=note,
            amount=amount,
            currency=locked.currency or "EUR",
            method=method,
            refunded_on=refunded_on,
            reference=str(reference or "").strip()[:255],
            status=Refund.Status.COMPLETED,
            provider=Payment.Provider.MANUAL,
            created_by=actor if actor and getattr(actor, "is_authenticated", False) else None,
        )
        order = Order.objects.select_for_update().get(pk=locked.order_id)
        if locked.money_to_return() == 0 and locked.refunded_total() > 0:
            order.status = Order.Status.REFUNDED
            order.save(update_fields=["status", "updated_at"])
        FinanceAuditLog.objects.create(
            action="invoice.refund_recorded",
            message=f"Refund {refund.amount} {refund.currency} recorded for {locked.invoice_number}.",
            actor=refund.created_by,
            club=locked.club,
            member=locked.member,
            order=order,
            invoice=locked,
            metadata={
                "refund_id": refund.id,
                "amount": str(refund.amount),
                "method": refund.method,
                "refunded_on": refund.refunded_on.isoformat(),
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
