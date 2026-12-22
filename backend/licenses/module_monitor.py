"""LTF Finance view of club modules, plus the three exception tools."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsLtfFinance

from clubs.models import Club
from modules.entitlements import is_install_entitled

from .collections import cancel_unpaid_invoice, create_credit_note, record_manual_refund
from .models import FinanceAuditLog, Invoice, ModulePurchase, Payment
from .module_fees import BILLABLE_MODULE_IDS
from .module_invoice_labels import club_document_language, prefix_module_invoice_label
from .module_orders import _grant_modules, add_subscription_months, build_renewal_line, module_label


def _grant_description(club, module_id: str) -> str:
    return prefix_module_invoice_label(
        module_label(module_id),
        bundle=False,
        language=club_document_language(club),
    )
from .module_policy import access_for_end, load_policy, renewal_window_days
from .module_renewals import live_renewal_invoice
from .services import apply_payment_and_activate


def _money(value) -> str | None:
    if value is None:
        return None
    return f"{Decimal(value).quantize(Decimal('0.01'))}"


def _invoice_age(invoice: Invoice, today: date) -> int | None:
    if invoice.issued_at is None:
        return None
    return (today - timezone.localtime(invoice.issued_at).date()).days


def _order_invoice(item) -> Invoice | None:
    if item is None:
        return None
    try:
        return item.order.invoice
    except Invoice.DoesNotExist:
        return None


def _unpaid_invoice(purchase: ModulePurchase) -> Invoice | None:
    renewal = live_renewal_invoice(purchase)
    if renewal is not None:
        return renewal
    invoice = _order_invoice(purchase.order_item)
    if invoice is not None and invoice.status == Invoice.Status.ISSUED and invoice.outstanding() > 0:
        return invoice
    return None


def _refundable_invoice(purchase: ModulePurchase) -> Invoice | None:
    for item in (purchase.renewal_order_item, purchase.order_item):
        invoice = _order_invoice(item)
        if invoice is not None and invoice.status == Invoice.Status.PAID:
            return invoice
    return None


def _status_for(purchase: ModulePurchase, today: date, settings_row) -> tuple[str, int | None]:
    if purchase.ends_at is None:
        return "active", None
    days_left = (purchase.ends_at - today).days
    access = access_for_end(purchase.ends_at, today, settings_row)
    if access == "readonly":
        return "readonly", days_left
    if access == "grace":
        return "grace", days_left
    if days_left <= renewal_window_days(settings_row):
        return "renewal_window", days_left
    return "active", days_left


def _quote(purchase: ModulePurchase, today: date) -> dict:
    line = build_renewal_line(purchase, today) if purchase.fee_type_id or purchase.bundle_id else None
    if line is None:
        return {
            "next_amount": None,
            "unit_amount": None,
            "minimum_amount": None,
            "currency": "EUR",
        }
    minimum = line.get("minimum_amount")
    return {
        "next_amount": _money(line["charged_amount"]),
        "unit_amount": _money(line["price_snapshot"]),
        "minimum_amount": _money(minimum) if minimum is not None else None,
        "currency": "EUR",
    }


def monitor_payload(*, today: date | None = None, status: str = "", query: str = "") -> dict:
    today = today or timezone.localdate()
    settings_row = load_policy()
    purchases = (
        ModulePurchase.objects.filter(
            status__in=[ModulePurchase.Status.ACTIVE, ModulePurchase.Status.PENDING]
        )
        .exclude(automation_hold="grandfathered")
        .select_related("club", "fee_type", "order_item__order__invoice", "renewal_order_item__order__invoice")
        .order_by("club__name", "description", "id")
    )
    rows = []
    for purchase in purchases:
        if purchase.status == ModulePurchase.Status.PENDING and _unpaid_invoice(purchase) is None:
            continue
        from modules.switch_off import assignment_for, is_switched_off

        module_ids = [str(module_id) for module_id in (purchase.module_ids or [])]
        switched = purchase.switched_off_at is not None or (
            bool(module_ids) and all(is_switched_off(purchase.club_id, module_id) for module_id in module_ids)
        )
        row_status, days_left = (
            ("unpaid", None)
            if purchase.status == ModulePurchase.Status.PENDING
            else _status_for(purchase, today, settings_row)
        )
        reason = ""
        switched_at = None
        if switched and purchase.status != ModulePurchase.Status.PENDING:
            row_status = "switched_off"
            for module_id in module_ids:
                assignment = assignment_for(purchase.club_id, module_id)
                if assignment is not None and not assignment.enabled:
                    reason = assignment.disabled_reason
                    switched_at = assignment.disabled_at.isoformat() if assignment.disabled_at else None
                    break
        invoice = _unpaid_invoice(purchase)
        refundable = _refundable_invoice(purchase)
        quote = _quote(purchase, today)
        rows.append(
            {
                "purchase_id": purchase.id,
                "club_id": purchase.club_id,
                "club_name": purchase.club.name,
                "name": purchase.description or module_label((purchase.module_ids or [""])[0]),
                "module_ids": module_ids,
                "status": row_status,
                "switched_off": switched,
                "switched_off_reason": reason,
                "switched_off_at": switched_at,
                "ends_at": purchase.ends_at.isoformat() if purchase.ends_at else None,
                "days_left": days_left,
                "next_amount": quote["next_amount"],
                "unit_amount": quote["unit_amount"],
                "minimum_amount": quote["minimum_amount"],
                "currency": quote["currency"],
                "invoice_id": invoice.id if invoice else None,
                "invoice_number": invoice.invoice_number if invoice else None,
                "invoice_age_days": _invoice_age(invoice, today) if invoice else None,
                "invoice_status": invoice.status if invoice else None,
                "refund_invoice_id": refundable.id if refundable else None,
                "refund_invoice_number": refundable.invoice_number if refundable else None,
            }
        )
    counts = {
        "active": sum(1 for row in rows if row["status"] == "active"),
        "renewing": sum(1 for row in rows if row["status"] == "renewal_window"),
        "grace": sum(1 for row in rows if row["status"] == "grace"),
        "readonly": sum(1 for row in rows if row["status"] == "readonly"),
        "switched_off": sum(1 for row in rows if row["status"] == "switched_off"),
        "unpaid": sum(1 for row in rows if row["invoice_id"]),
    }
    needle = query.strip().lower()
    if needle:
        rows = [row for row in rows if needle in row["club_name"].lower()]
    if status == "unpaid":
        rows = [row for row in rows if row["invoice_id"]]
    elif status:
        rows = [row for row in rows if row["status"] == status]
    return {"counts": counts, "rows": rows}


def _require_reason(reason: str) -> str:
    cleaned = str(reason or "").strip()
    if not cleaned:
        raise ValidationError({"detail": "reason_required"})
    return cleaned[:255]


def _module_invoice(invoice_id: int) -> Invoice:
    invoice = (
        Invoice.objects.select_related("order", "club")
        .filter(pk=invoice_id)
        .first()
    )
    if invoice is None:
        raise ValidationError({"detail": "not_found"})
    order = invoice.order
    linked = ModulePurchase.objects.filter(order_item__order=order).exists() or ModulePurchase.objects.filter(
        renewal_order_item__order=order
    ).exists()
    if not linked:
        raise ValidationError({"detail": "not_a_module_invoice"})
    return invoice


def _journal(action: str, message: str, *, actor, invoice: Invoice | None = None, club=None, metadata: dict) -> None:
    FinanceAuditLog.objects.create(
        action=action,
        message=message,
        actor=actor if actor and getattr(actor, "is_authenticated", False) else None,
        club=club or (invoice.club if invoice else None),
        order=invoice.order if invoice else None,
        invoice=invoice,
        metadata=metadata,
    )


def mark_module_invoice_paid(*, invoice_id: int, reason: str, actor) -> Invoice:
    cleaned = _require_reason(reason)
    invoice = _module_invoice(invoice_id)
    if invoice.status != Invoice.Status.ISSUED:
        raise ValidationError({"detail": "invoice_not_unpaid"})
    paid = apply_payment_and_activate(
        invoice.order,
        actor=actor,
        payment_details={
            "payment_method": Payment.Method.BANK_TRANSFER,
            "payment_provider": Payment.Provider.MANUAL,
            "payment_reference": cleaned[:255],
            "payment_notes": cleaned,
        },
        message="Bank transfer confirmed for a module invoice.",
    )
    if not paid:
        raise ValidationError({"detail": "invoice_not_unpaid"})
    _journal(
        "module.mark_paid",
        f"Marked {invoice.invoice_number} paid.",
        actor=actor,
        invoice=invoice,
        metadata={"reason": cleaned},
    )
    invoice.refresh_from_db()
    return invoice


def grant_module(*, club_id: int, module_id: str, months: int | None, reason: str, actor) -> ModulePurchase:
    cleaned = _require_reason(reason)
    module_id = str(module_id or "").strip()
    if module_id not in BILLABLE_MODULE_IDS or not is_install_entitled(module_id):
        raise ValidationError({"detail": "module_not_billable"})
    club = Club.objects.filter(pk=club_id).first()
    if club is None:
        raise ValidationError({"detail": "not_found"})
    settings_row = load_policy()
    span = int(months or settings_row.subscription_months)
    if span < 1:
        raise ValidationError({"detail": "months_invalid"})
    today = timezone.localdate()
    with transaction.atomic():
        purchase = None
        for item in (
            ModulePurchase.objects.select_for_update()
            .filter(club=club, status=ModulePurchase.Status.ACTIVE)
            .order_by("-ends_at", "-id")
        ):
            if module_id in [str(value) for value in (item.module_ids or [])]:
                purchase = item
                break
        start = today
        if purchase is not None and purchase.ends_at and purchase.ends_at > today:
            start = purchase.ends_at
        end = add_subscription_months(start, span)
        if purchase is None:
            from .models import ClubFeeType

            fee = ClubFeeType.objects.filter(module_id=module_id, is_active=True).first()
            purchase = ModulePurchase.objects.create(
                club=club,
                fee_type=fee,
                module_ids=[module_id],
                description=_grant_description(club, module_id),
                price_snapshot=Decimal("0.00"),
                currency="EUR",
                status=ModulePurchase.Status.ACTIVE,
                source=ModulePurchase.Source.ORDER if fee is not None else ModulePurchase.Source.LEGACY,
                activated_at=timezone.now(),
                ends_at=end,
            )
        else:
            purchase.ends_at = end
            purchase.status = ModulePurchase.Status.ACTIVE
            purchase.switched_off_at = None
            purchase.activated_at = purchase.activated_at or timezone.now()
            purchase.save(update_fields=["ends_at", "status", "switched_off_at", "activated_at", "updated_at"])
        _grant_modules(purchase, actor)
    _journal(
        "module.free_grant",
        f"Granted {module_label(module_id)} until {end.isoformat()}.",
        actor=actor,
        club=club,
        metadata={"reason": cleaned, "module_id": module_id, "months": span, "ends_at": end.isoformat()},
    )
    return purchase


def cancel_or_refund_module_invoice(*, invoice_id: int, reason: str, actor) -> Invoice:
    cleaned = _require_reason(reason)
    invoice = _module_invoice(invoice_id)
    if invoice.status == Invoice.Status.ISSUED:
        invoice = cancel_unpaid_invoice(invoice, reason=cleaned, actor=actor)
        ModulePurchase.objects.filter(order_item__order=invoice.order, status=ModulePurchase.Status.PENDING).update(
            status=ModulePurchase.Status.CANCELLED
        )
        _journal(
            "module.order_cancelled",
            f"Cancelled unpaid {invoice.invoice_number}.",
            actor=actor,
            invoice=invoice,
            metadata={"reason": cleaned},
        )
        return invoice
    if invoice.status != Invoice.Status.PAID:
        raise ValidationError({"detail": "invoice_not_open"})
    amount = invoice.money_to_return()
    if amount <= 0:
        amount = invoice.total - invoice.credited_total()
    if amount > 0:
        create_credit_note(invoice, amount=amount, reason=cleaned, actor=actor)
        invoice.refresh_from_db()
        refundable = invoice.money_to_return()
        if refundable > 0:
            record_manual_refund(
                invoice,
                amount=refundable,
                method=Payment.Method.BANK_TRANSFER,
                refunded_on=timezone.localdate(),
                reference=cleaned[:255],
                actor=actor,
            )
    today = timezone.localdate()
    purchases = ModulePurchase.objects.filter(order_item__order=invoice.order) | ModulePurchase.objects.filter(
        renewal_order_item__order=invoice.order
    )
    for purchase in purchases.distinct():
        if purchase.ends_at is None or purchase.ends_at > today:
            purchase.ends_at = today
            purchase.save(update_fields=["ends_at", "updated_at"])
    _journal(
        "module.refund_recorded",
        f"Recorded a manual refund for {invoice.invoice_number}. The money moves outside the app.",
        actor=actor,
        invoice=invoice,
        metadata={"reason": cleaned},
    )
    invoice.refresh_from_db()
    return invoice


class ModuleMonitorView(APIView):
    permission_classes = [IsAuthenticated, IsLtfFinance]

    def get(self, request):
        return Response(
            monitor_payload(
                status=str(request.query_params.get("status") or ""),
                query=str(request.query_params.get("q") or ""),
            )
        )


class ModuleMonitorMarkPaidView(APIView):
    permission_classes = [IsAuthenticated, IsLtfFinance]

    def post(self, request):
        return _tool_response(
            lambda: mark_module_invoice_paid(
                invoice_id=int(request.data.get("invoice_id")),
                reason=str(request.data.get("reason") or ""),
                actor=request.user,
            ),
            lambda invoice: {"invoice_id": invoice.id, "status": invoice.status},
        )


class ModuleMonitorGrantView(APIView):
    permission_classes = [IsAuthenticated, IsLtfFinance]

    def post(self, request):
        return _tool_response(
            lambda: grant_module(
                club_id=int(request.data.get("club_id")),
                module_id=str(request.data.get("module_id") or ""),
                months=request.data.get("months") or None,
                reason=str(request.data.get("reason") or ""),
                actor=request.user,
            ),
            lambda purchase: {
                "purchase_id": purchase.id,
                "ends_at": purchase.ends_at.isoformat() if purchase.ends_at else None,
            },
            status_code=201,
        )


class ModuleMonitorCancelView(APIView):
    permission_classes = [IsAuthenticated, IsLtfFinance]

    def post(self, request):
        return _tool_response(
            lambda: cancel_or_refund_module_invoice(
                invoice_id=int(request.data.get("invoice_id")),
                reason=str(request.data.get("reason") or ""),
                actor=request.user,
            ),
            lambda invoice: {"invoice_id": invoice.id, "status": invoice.status},
        )


def _tool_response(call, present, status_code=200):
    try:
        result = call()
    except (TypeError, ValueError):
        return Response({"detail": "not_found"}, status=400)
    except ValidationError as error:
        detail = error.detail
        if isinstance(detail, dict):
            detail = detail.get("detail", detail)
        return Response({"detail": detail}, status=400)
    return Response(present(result), status=status_code)
