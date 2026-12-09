"""Decide whether a member can be deleted, then delete the row.

An open invoice, an active licence, a pending transfer, or a print line still in progress blocks the delete.
Closed invoices stay, with the member link cleared and the bill-to snapshot kept.
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.db.models.deletion import ProtectedError

from licenses.models import CreditNote, Invoice, License, Payment, PrintJob, PrintJobItem, Refund
from members.models import GradePromotionHistory, Member, MemberTransfer

class MemberDeleteBlocked(Exception):
    def __init__(self, blocks: dict[str, int]):
        self.blocks = blocks
        super().__init__("member_delete_blocked")


def invoice_blocks_member_delete(invoice: Invoice) -> bool:
    """Open means draft or issued, still unpaid or partly paid, and not covered by credit notes."""
    if invoice.status not in {Invoice.Status.DRAFT, Invoice.Status.ISSUED}:
        return False
    return invoice.outstanding() > 0


def member_delete_blocks(member: Member) -> dict[str, int]:
    open_invoices = [
        invoice
        for invoice in Invoice.objects.filter(member=member).select_related("order")
        if invoice_blocks_member_delete(invoice)
    ]
    invoice_ids = [invoice.id for invoice in open_invoices]
    order_ids = list({invoice.order_id for invoice in open_invoices})
    if invoice_ids:
        payments = Payment.objects.filter(Q(invoice_id__in=invoice_ids) | Q(order_id__in=order_ids)).distinct().count()
        credit_notes = CreditNote.objects.filter(invoice_id__in=invoice_ids).count()
        refunds = Refund.objects.filter(invoice_id__in=invoice_ids).count()
    else:
        payments = 0
        credit_notes = 0
        refunds = 0
    return {
        "licenses": License.objects.filter(member=member, status=License.Status.ACTIVE).count(),
        "invoices": len(open_invoices),
        "orders": len(order_ids),
        "payments": payments,
        "credit_notes": credit_notes,
        "refunds": refunds,
        "transfers": MemberTransfer.objects.filter(
            member=member, status=MemberTransfer.Status.PENDING
        ).count(),
        "print_jobs": PrintJobItem.objects.filter(
            member=member,
            status=PrintJobItem.Status.PENDING,
            print_job__status__in=[
                PrintJob.Status.DRAFT,
                PrintJob.Status.QUEUED,
                PrintJob.Status.RUNNING,
            ],
        ).count(),
        "grade_history": GradePromotionHistory.objects.filter(member=member).count(),
    }


def _blocked(blocks: dict[str, int]) -> bool:
    return any(blocks[key] for key in ("licenses", "invoices", "transfers", "print_jobs"))


def delete_member_if_allowed(member: Member) -> None:
    """Delete the member, or raise MemberDeleteBlocked. Grade rows go with the member."""
    blocks = member_delete_blocks(member)
    if _blocked(blocks):
        raise MemberDeleteBlocked(blocks)
    try:
        _delete_member_row(member)
    except ValidationError:
        try:
            _delete_member_row(member)
        except (ValidationError, ProtectedError) as exc:
            raise MemberDeleteBlocked(member_delete_blocks(member)) from exc
    except ProtectedError as exc:
        raise MemberDeleteBlocked(member_delete_blocks(member)) from exc


def _delete_member_row(member: Member) -> None:
    with transaction.atomic():
        # QuerySet.delete bypasses the append-only GradePromotionHistory.delete guard.
        GradePromotionHistory.objects.filter(member=member).delete()
        member.delete()
