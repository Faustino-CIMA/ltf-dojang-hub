"""Grouped license cancellation and credit-note requests.

A billed federation license stays on its invoice. Admins ask Finance to credit
the billed lines. Finance issues one partial credit note per invoice and revokes
the approved licenses in the same transaction.
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

from django.db import transaction
from django.db.models import Exists, OuterRef, Prefetch, Q
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from accounts.desks import current_active_club, current_desk, holds_desk
from members.models import AdminNotice

from .collections import create_credit_note, reload_invoice
from .history import log_license_status_change
from .models import (
    CreditNoteLine,
    FinanceAuditLog,
    Invoice,
    License,
    LicenseCancellationLine,
    LicenseCancellationRequest,
    Order,
    OrderItem,
    PrintJobItem,
)


CANCELLABLE_LICENSE_STATUSES = {License.Status.PENDING, License.Status.ACTIVE}
CREDITABLE_INVOICE_STATUSES = {Invoice.Status.ISSUED, Invoice.Status.PAID}


def _member_name(member) -> str:
    if member is None:
        return ""
    return f"{member.last_name} {member.first_name}".strip()


def _license_label(license_record: License) -> str:
    type_name = getattr(license_record.license_type, "name", "") or ""
    return f"{type_name} {license_record.year}".strip()


def _clean_reason(reason: str, *, field: str = "reason") -> str:
    cleaned = str(reason or "").strip()
    if not cleaned:
        raise ValidationError({"detail": "reason_required", field: "reason_required"})
    return cleaned[:255]


def license_list_annotations():
    pending_lines = LicenseCancellationLine.objects.filter(
        license_id=OuterRef("pk"),
        status=LicenseCancellationLine.Status.PENDING,
    )
    credited_lines = CreditNoteLine.objects.filter(license_id=OuterRef("pk"))
    order_items = OrderItem.objects.filter(license_id=OuterRef("pk"))
    print_items = PrintJobItem.objects.filter(license_id=OuterRef("pk"))
    return {
        "has_order_items": Exists(order_items),
        "has_print_job_items": Exists(print_items),
        "has_pending_cancellation": Exists(pending_lines),
        "has_credit_note_line": Exists(credited_lines),
    }


def license_action_state(license_record: License) -> dict:
    has_order_items = getattr(license_record, "has_order_items", None)
    if has_order_items is None:
        has_order_items = license_record.order_items.exists()
    has_print_job_items = getattr(license_record, "has_print_job_items", None)
    if has_print_job_items is None:
        has_print_job_items = license_record.print_job_items.exists()
    pending = getattr(license_record, "has_pending_cancellation", None)
    if pending is None:
        pending = license_record.cancellation_lines.filter(
            status=LicenseCancellationLine.Status.PENDING
        ).exists()
    credited = getattr(license_record, "has_credit_note_line", None)
    if credited is None:
        credited = license_record.credit_note_lines.exists()

    billed_item = billed_federation_item(license_record)
    can_delete = not has_order_items and not has_print_job_items
    cancellation_status = ""
    if pending:
        cancellation_status = "requested"
    elif credited:
        cancellation_status = "credited"
    can_request = (
        billed_item is not None
        and license_record.status in CANCELLABLE_LICENSE_STATUSES
        and not pending
        and not credited
    )
    invoice = billed_item.order.invoice if billed_item is not None else None
    return {
        "can_delete": can_delete,
        "can_request_cancellation": can_request,
        "cancellation_status": cancellation_status,
        "billed_invoice_id": invoice.id if invoice is not None else None,
        "billed_invoice_number": invoice.invoice_number if invoice is not None else "",
        "billed_invoice_status": invoice.status if invoice is not None else "",
        "billed_amount": f"{billed_item.line_amount():.2f}" if billed_item is not None else "",
    }


def billed_federation_item(license_record: License) -> OrderItem | None:
    items = getattr(license_record, "_prefetched_objects_cache", {}).get("order_items")
    if items is None:
        queryset = license_record.order_items.select_related(
            "order",
            "order__invoice",
            "license",
            "license__member",
            "license__license_type",
        )
        items = list(queryset)
    for item in items:
        order = item.order
        if order.ledger != Order.Ledger.FEDERATION:
            continue
        try:
            invoice = order.invoice
        except Invoice.DoesNotExist:
            continue
        if invoice.status in CREDITABLE_INVOICE_STATUSES:
            return item
    return None


def license_activation_blocked(license_record: License) -> bool:
    if license_record.status == License.Status.REVOKED:
        return True
    from disciplinary.holds import license_activation_held

    if license_activation_held(license_record):
        return True
    pending = getattr(license_record, "has_pending_cancellation", None)
    if pending is not None:
        return bool(pending)
    return license_record.cancellation_lines.filter(
        status=LicenseCancellationLine.Status.PENDING
    ).exists()


def pending_cancellation_notices() -> list[dict]:
    rows = []
    requests = (
        LicenseCancellationRequest.objects.filter(status=LicenseCancellationRequest.Status.PENDING)
        .select_related("invoice", "club", "requested_by")
        .prefetch_related("lines")
        .order_by("-created_at", "-id")
    )
    for request in requests:
        lines = list(request.lines.all())
        total = sum((line.amount for line in lines), Decimal("0.00"))
        rows.append(
            {
                "id": f"finance-license-cancellation-{request.id}",
                "kind": "finance_attention",
                "key": "license_cancellation",
                "count": len(lines),
                "severity": "warning",
                "href": f"/dashboard/ltf-finance/license-cancellations/{request.id}",
                "member_id": None,
                "name": "",
                "club_id": request.club_id,
                "opened_at": request.created_at,
                "request_id": request.id,
                "invoice_id": request.invoice_id,
                "invoice_number": request.invoice.invoice_number,
                "invoice_status": request.invoice.status,
                "club_name": request.club.name,
                "requester_desk": request.requester_desk,
                "reason": request.reason,
                "amount": f"{total:.2f}",
                "currency": request.invoice.currency,
            }
        )
    return rows


def requester_context(user, request) -> tuple[str, int | None]:
    desk = current_desk()
    if desk == "club_admin" or (desk is None and getattr(user, "role", None) == "club_admin"):
        club_id = current_active_club()
        if club_id is None:
            club_ids = list(user.clubs_administered.values_list("id", flat=True))
            club_id = club_ids[0] if len(club_ids) == 1 else None
        if club_id is None:
            raise PermissionDenied("club_required")
        return LicenseCancellationRequest.RequesterDesk.CLUB_ADMIN, club_id
    if holds_desk(user, "ltf_admin"):
        return LicenseCancellationRequest.RequesterDesk.LTF_ADMIN, None
    raise PermissionDenied("cancellation_request_forbidden")


def user_has_desk(user, desk: str) -> bool:
    """True when the account role or a current grant opens this desk."""
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "role", None) == desk:
        return True
    from accounts.models import DeskGrant

    today = timezone.localdate()
    return (
        DeskGrant.objects.filter(user_id=user.id, desk=desk, valid_from__lte=today)
        .filter(Q(valid_until__isnull=True) | Q(valid_until__gt=today))
        .exists()
    )


def can_approve_now(user) -> bool:
    return user_has_desk(user, "ltf_admin") and user_has_desk(user, "ltf_finance")


def _eligible_item_or_error(license_record: License, *, club_id: int | None) -> OrderItem:
    if club_id is not None and license_record.club_id != club_id:
        raise ValidationError({"detail": "license_not_cancellable"})
    if license_record.status == License.Status.REVOKED:
        raise ValidationError({"detail": "license_already_revoked"})
    if license_record.status not in CANCELLABLE_LICENSE_STATUSES:
        raise ValidationError({"detail": "license_not_cancellable"})
    if license_record.credit_note_lines.exists():
        raise ValidationError({"detail": "license_already_credited"})
    if license_record.cancellation_lines.filter(status=LicenseCancellationLine.Status.PENDING).exists():
        raise ValidationError({"detail": "cancellation_already_pending"})
    item = billed_federation_item(license_record)
    if item is None:
        raise ValidationError({"detail": "license_not_cancellable"})
    if CreditNoteLine.objects.filter(order_item=item).exists():
        raise ValidationError({"detail": "license_already_credited"})
    return item


def preview_cancellation(license_ids: list[int], *, user, request) -> dict:
    desk, club_id = requester_context(user, request)
    licenses = list(
        License.objects.filter(id__in=license_ids)
        .select_related("member", "club", "license_type")
        .prefetch_related("order_items__order__invoice")
    )
    found = {row.id for row in licenses}
    missing = [license_id for license_id in license_ids if license_id not in found]
    if missing:
        raise ValidationError({"detail": "license_not_cancellable"})
    groups: dict[int, dict] = {}
    for license_record in licenses:
        item = _eligible_item_or_error(license_record, club_id=club_id)
        invoice = item.order.invoice
        group = groups.setdefault(
            invoice.id,
            {
                "invoice_id": invoice.id,
                "invoice_number": invoice.invoice_number,
                "invoice_status": invoice.status,
                "club_id": invoice.club_id,
                "club_name": invoice.club.name,
                "currency": invoice.currency,
                "lines": [],
                "total": Decimal("0.00"),
            },
        )
        amount = item.line_amount()
        group["lines"].append(
            {
                "license_id": license_record.id,
                "order_item_id": item.id,
                "member_name": _member_name(license_record.member),
                "license_label": _license_label(license_record),
                "amount": f"{amount:.2f}",
            }
        )
        group["total"] += amount
    payload_groups = []
    for group in groups.values():
        payload_groups.append({**group, "total": f"{group['total']:.2f}"})
    payload_groups.sort(key=lambda row: row["invoice_number"])
    return {
        "requester_desk": desk,
        "can_approve_now": can_approve_now(user) and desk == LicenseCancellationRequest.RequesterDesk.LTF_ADMIN,
        "groups": payload_groups,
    }


def create_cancellation_requests(
    license_ids: list[int],
    *,
    reason: str,
    user,
    request,
    approve_now: bool = False,
) -> list[LicenseCancellationRequest]:
    cleaned = _clean_reason(reason)
    preview = preview_cancellation(license_ids, user=user, request=request)
    if approve_now and not preview["can_approve_now"]:
        raise PermissionDenied("approve_now_forbidden")
    desk, _club_id = requester_context(user, request)
    created: list[LicenseCancellationRequest] = []
    with transaction.atomic():
        licenses = {
            row.id: row
            for row in License.objects.select_for_update()
            .filter(id__in=license_ids)
        }
        for row in licenses.values():
            row.member
            row.license_type
            row.club
        grouped: dict[int, list[tuple[License, OrderItem]]] = defaultdict(list)
        for license_id in license_ids:
            license_record = licenses[license_id]
            item = _eligible_item_or_error(license_record, club_id=_club_id)
            grouped[item.order.invoice.id].append((license_record, item))
        for invoice_id, pairs in grouped.items():
            invoice = Invoice.objects.select_for_update().get(pk=invoice_id)
            cancellation = LicenseCancellationRequest.objects.create(
                invoice=invoice,
                club=invoice.club,
                requested_by=user if getattr(user, "is_authenticated", False) else None,
                requester_desk=desk,
                reason=cleaned,
            )
            for license_record, item in pairs:
                LicenseCancellationLine.objects.create(
                    request=cancellation,
                    license=license_record,
                    order_item=item,
                    amount=item.line_amount(),
                    member_name_snapshot=_member_name(license_record.member),
                    license_label_snapshot=_license_label(license_record),
                )
            FinanceAuditLog.objects.create(
                action="license.cancellation_requested",
                message=f"Cancellation requested for {invoice.invoice_number}.",
                actor=cancellation.requested_by,
                club=invoice.club,
                order=invoice.order,
                invoice=invoice,
                metadata={
                    "request_id": cancellation.id,
                    "license_ids": [license_record.id for license_record, _item in pairs],
                    "reason": cleaned,
                    "requester_desk": desk,
                },
            )
            created.append(cancellation)
        if approve_now:
            resolved = []
            for cancellation in created:
                resolved.append(
                    approve_cancellation_request(
                        cancellation,
                        actor=user,
                        line_ids=None,
                    )
                )
            return resolved
    return created


def _lock_request(request_id: int) -> LicenseCancellationRequest:
    return (
        LicenseCancellationRequest.objects.select_for_update()
        .prefetch_related(
            Prefetch(
                "lines",
                queryset=LicenseCancellationLine.objects.select_related(
                    "license",
                    "license__member",
                    "license__license_type",
                    "order_item",
                ),
            )
        )
        .get(pk=request_id)
    )


def _refresh_credit_note_pdf(note) -> None:
    from .credit_note_pdf import store_credit_note_pdf
    from .models import CreditNote

    if note.pdf_file:
        note.pdf_file.delete(save=False)
    CreditNote.objects.filter(pk=note.pk).update(pdf_file="", pdf_sha256="")
    note.pdf_file = ""
    note.pdf_sha256 = ""
    store_credit_note_pdf(note)


def approve_cancellation_request(
    cancellation: LicenseCancellationRequest,
    *,
    actor,
    line_ids: list[int] | None,
) -> LicenseCancellationRequest:
    with transaction.atomic():
        locked = _lock_request(cancellation.pk)
        if locked.status != LicenseCancellationRequest.Status.PENDING:
            raise ValidationError({"detail": "cancellation_not_pending"})
        invoice = Invoice.objects.select_for_update().get(pk=locked.invoice_id)
        if invoice.status not in CREDITABLE_INVOICE_STATUSES:
            raise ValidationError({"detail": "invoice_not_issued"})
        lines = list(locked.lines.all())
        pending_lines = [line for line in lines if line.status == LicenseCancellationLine.Status.PENDING]
        if line_ids is None:
            approved = pending_lines
            excluded = []
        else:
            wanted = set(line_ids)
            approved = [line for line in pending_lines if line.id in wanted]
            excluded = [line for line in pending_lines if line.id not in wanted]
            unknown = wanted - {line.id for line in pending_lines}
            if unknown:
                raise ValidationError({"detail": "cancellation_line_unknown"})
        if not approved:
            raise ValidationError({"detail": "cancellation_lines_required"})
        for line in approved:
            if CreditNoteLine.objects.filter(Q(order_item=line.order_item) | Q(license=line.license)).exists():
                raise ValidationError({"detail": "license_already_credited"})
        amount = sum((line.amount for line in approved), Decimal("0.00"))
        credit_reason = locked.reason
        revoked: list[tuple[License, str]] = []
        for line in approved:
            license_record = License.objects.select_for_update().get(pk=line.license_id)
            previous = license_record.status
            if previous != License.Status.REVOKED:
                license_record.status = License.Status.REVOKED
                license_record.save(update_fields=["status", "updated_at"])
            revoked.append((license_record, previous))
        note = create_credit_note(invoice, amount=amount, reason=credit_reason, actor=actor)
        for line, (license_record, previous) in zip(approved, revoked, strict=True):
            CreditNoteLine.objects.create(
                credit_note=note,
                order_item=line.order_item,
                license=license_record,
                amount=line.amount,
                member_name_snapshot=line.member_name_snapshot,
                license_label_snapshot=line.license_label_snapshot,
            )
            log_license_status_change(
                license_record,
                status_before=previous,
                actor=actor,
                reason=f"Revoked after credit note {note.credit_number}. {locked.reason}",
                order=invoice.order,
                metadata={
                    "source": "license_cancellation.approve",
                    "credit_note_id": note.id,
                    "credit_number": note.credit_number,
                    "request_id": locked.id,
                    "reason": locked.reason,
                },
            )
            line.status = LicenseCancellationLine.Status.APPROVED
            line.save(update_fields=["status"])
        for line in excluded:
            line.status = LicenseCancellationLine.Status.EXCLUDED
            line.save(update_fields=["status"])
        locked.status = LicenseCancellationRequest.Status.APPROVED
        locked.credit_note = note
        locked.resolved_by = actor if getattr(actor, "is_authenticated", False) else None
        locked.resolved_at = timezone.now()
        locked.save(update_fields=["status", "credit_note", "resolved_by", "resolved_at"])
        _refresh_credit_note_pdf(note)
        FinanceAuditLog.objects.create(
            action="license.cancellation_approved",
            message=f"Credit note {note.credit_number} approved for {invoice.invoice_number}.",
            actor=locked.resolved_by,
            club=invoice.club,
            order=invoice.order,
            invoice=invoice,
            metadata={
                "request_id": locked.id,
                "credit_note_id": note.id,
                "credit_number": note.credit_number,
                "amount": str(amount),
                "approved_line_ids": [line.id for line in approved],
                "excluded_line_ids": [line.id for line in excluded],
            },
        )
        _notify_requester(locked, approved=True)
        reload_invoice(invoice)
        return locked


def decline_cancellation_request(
    cancellation: LicenseCancellationRequest,
    *,
    actor,
    reason: str,
) -> LicenseCancellationRequest:
    cleaned = _clean_reason(reason)
    with transaction.atomic():
        locked = _lock_request(cancellation.pk)
        if locked.status != LicenseCancellationRequest.Status.PENDING:
            raise ValidationError({"detail": "cancellation_not_pending"})
        locked.lines.filter(status=LicenseCancellationLine.Status.PENDING).update(
            status=LicenseCancellationLine.Status.DECLINED
        )
        locked.status = LicenseCancellationRequest.Status.DECLINED
        locked.decline_reason = cleaned
        locked.resolved_by = actor if getattr(actor, "is_authenticated", False) else None
        locked.resolved_at = timezone.now()
        locked.save(update_fields=["status", "decline_reason", "resolved_by", "resolved_at"])
        FinanceAuditLog.objects.create(
            action="license.cancellation_declined",
            message=f"Cancellation declined for {locked.invoice.invoice_number}.",
            actor=locked.resolved_by,
            club=locked.club,
            order=locked.invoice.order,
            invoice=locked.invoice,
            metadata={"request_id": locked.id, "reason": cleaned},
        )
        _notify_requester(locked, approved=False)
        return locked


def _notify_requester(cancellation: LicenseCancellationRequest, *, approved: bool) -> None:
    kind = (
        AdminNotice.Kind.LICENSE_CANCELLATION_APPROVED
        if approved
        else AdminNotice.Kind.LICENSE_CANCELLATION_DECLINED
    )
    invoice_number = cancellation.invoice.invoice_number
    if approved and cancellation.credit_note_id:
        detail = f"{invoice_number} {cancellation.credit_note.credit_number}"
    else:
        detail = f"{invoice_number} {cancellation.decline_reason}".strip()
    AdminNotice.objects.create(
        kind=kind,
        club=cancellation.club,
        reason=detail[:2000],
        decision=str(cancellation.id),
    )


def serialize_request(cancellation: LicenseCancellationRequest) -> dict:
    lines = list(cancellation.lines.all())
    total = sum((line.amount for line in lines if line.status != LicenseCancellationLine.Status.EXCLUDED), Decimal("0.00"))
    pending_total = sum(
        (line.amount for line in lines if line.status == LicenseCancellationLine.Status.PENDING),
        Decimal("0.00"),
    )
    requester = cancellation.requested_by
    requester_name = ""
    if requester is not None:
        requester_name = f"{requester.last_name} {requester.first_name}".strip() or requester.username
    resolver = cancellation.resolved_by
    resolved_by_name = ""
    if resolver is not None:
        resolved_by_name = f"{resolver.last_name} {resolver.first_name}".strip() or resolver.username
    return {
        "id": cancellation.id,
        "status": cancellation.status,
        "reason": cancellation.reason,
        "decline_reason": cancellation.decline_reason,
        "requester_desk": cancellation.requester_desk,
        "requester_name": requester_name,
        "club_id": cancellation.club_id,
        "club_name": cancellation.club.name,
        "invoice_id": cancellation.invoice_id,
        "invoice_number": cancellation.invoice.invoice_number,
        "invoice_status": cancellation.invoice.status,
        "currency": cancellation.invoice.currency,
        "credit_note_id": cancellation.credit_note_id,
        "credit_number": cancellation.credit_note.credit_number if cancellation.credit_note_id else "",
        "created_at": cancellation.created_at,
        "resolved_at": cancellation.resolved_at,
        "resolved_by_name": resolved_by_name,
        "total": f"{(pending_total if cancellation.status == LicenseCancellationRequest.Status.PENDING else total):.2f}",
        "lines": [
            {
                "id": line.id,
                "license_id": line.license_id,
                "order_item_id": line.order_item_id,
                "amount": f"{line.amount:.2f}",
                "status": line.status,
                "member_name": line.member_name_snapshot,
                "license_label": line.license_label_snapshot,
                "license_status": line.license.status,
            }
            for line in lines
        ],
    }
