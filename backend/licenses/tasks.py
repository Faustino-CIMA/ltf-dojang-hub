from __future__ import annotations

import base64

from celery import shared_task
from django.conf import settings
from django.core.cache import cache
from django.db import IntegrityError
from django.db.models import Q
from django.template.loader import render_to_string
from django.utils import timezone

from accounts.email_utils import send_resend_email

from .history import expire_outdated_licenses, log_license_status_change
from .validity import placeholder_activation_block, unlocked_duration_q
from .models import FinanceAuditLog, Invoice, License, Order, PrintJob
from .pdf_utils import build_invoice_context, invoice_balance_due_text, render_invoice_pdf
from . import stripe_adapter
from .print_jobs import execute_print_job_now
from .services import apply_payment_and_activate


STRIPE_RECONCILE_BACKOFF_SECONDS = 120
STRIPE_RECONCILE_ERROR_BACKOFF_SECONDS = 300


def _stripe_field(obj, key, default=None):
    """Access a field on a Stripe API object (attr) or plain dict (.get)."""
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _reconcile_not_before_key(order_id: int) -> str:
    return f"stripe:reconcile:not_before:{order_id}"


def _set_reconcile_backoff(order_id: int, seconds: int) -> None:
    if seconds <= 0:
        cache.delete(_reconcile_not_before_key(order_id))
        return
    cache.set(
        _reconcile_not_before_key(order_id),
        timezone.now().timestamp() + seconds,
        timeout=seconds,
    )


def _can_reconcile_now(order_id: int) -> bool:
    not_before = cache.get(_reconcile_not_before_key(order_id))
    if not_before is None:
        return True
    return timezone.now().timestamp() >= float(not_before)


@shared_task
def activate_order_from_stripe(order_id: int, stripe_data: dict | None = None) -> None:
    try:
        order = (
            Order.objects.select_related("club", "member", "member__user", "invoice")
            .prefetch_related("items__license")
            .get(id=order_id)
        )
    except Order.DoesNotExist:
        return

    stripe_data = stripe_data or {}
    payment_details = stripe_data.pop("payment_details", None)
    apply_payment_and_activate(
        order,
        actor=None,
        stripe_data=stripe_data,
        payment_details=payment_details,
    )


def _print_job_task_lock_key(print_job_id: int) -> str:
    return f"print_job:execute:lock:{int(print_job_id)}"


@shared_task(
    queue=getattr(settings, "CELERY_PRINT_JOB_QUEUE", "print_jobs"),
    soft_time_limit=getattr(settings, "CELERY_PRINT_JOB_SOFT_TIME_LIMIT_SECONDS", 300),
    time_limit=getattr(settings, "CELERY_PRINT_JOB_TIME_LIMIT_SECONDS", 360),
)
def execute_print_job_task(print_job_id: int, actor_id: int | None = None) -> None:
    lock_timeout = int(
        getattr(
            settings,
            "CELERY_PRINT_JOB_TASK_LOCK_TIMEOUT_SECONDS",
            getattr(settings, "CELERY_PRINT_JOB_TIME_LIMIT_SECONDS", 360) + 60,
        )
    )
    lock_key = _print_job_task_lock_key(print_job_id)
    if not cache.add(lock_key, timezone.now().isoformat(), timeout=max(1, lock_timeout)):
        print_job = PrintJob.objects.select_related("club").filter(id=print_job_id).first()
        if print_job is not None:
            FinanceAuditLog.objects.create(
                action="print_job.task_duplicate_ignored",
                message="Duplicate print job task ignored by task lock.",
                actor=None,
                club=print_job.club,
                metadata={"print_job_id": int(print_job_id)},
            )
        return

    try:
        execute_print_job_now(print_job_id=print_job_id, actor_id=actor_id)
    finally:
        cache.delete(lock_key)


@shared_task
def process_stripe_webhook_event(event_payload: dict) -> None:
    event_type = event_payload.get("event_type")
    if event_type in {"charge.refunded", "refund.updated"}:
        from .collections import apply_stripe_refund_event

        apply_stripe_refund_event(event_payload)
        return
    if event_type not in {"checkout.session.completed", "payment_intent.succeeded"}:
        return
    metadata = event_payload.get("metadata", {}) or {}
    order_id = metadata.get("order_id")
    stripe_data = {}

    if event_type == "checkout.session.completed":
        stripe_data = {
            "stripe_checkout_session_id": event_payload.get("id"),
            "stripe_payment_intent_id": event_payload.get("payment_intent"),
            "stripe_customer_id": event_payload.get("customer"),
        }
    elif event_type == "payment_intent.succeeded":
        stripe_data = {
            "stripe_payment_intent_id": event_payload.get("id"),
            "stripe_customer_id": event_payload.get("customer"),
        }

    payment_details = {}
    card_brand = event_payload.get("card_brand")
    card_last4 = event_payload.get("card_last4")
    card_exp_month = event_payload.get("card_exp_month")
    card_exp_year = event_payload.get("card_exp_year")
    if card_brand or card_last4 or card_exp_month or card_exp_year:
        payment_details.update(
            {
                "payment_method": "card",
                "payment_provider": "stripe",
                "card_brand": card_brand,
                "card_last4": card_last4,
                "card_exp_month": card_exp_month,
                "card_exp_year": card_exp_year,
            }
        )
    if payment_details:
        stripe_data["payment_details"] = payment_details

    try:
        order_id_int = int(order_id)
    except (TypeError, ValueError):
        order_id_int = None
    if not order_id_int:
        return
    order = Order.objects.filter(id=order_id_int).select_related("member__user").first()
    if not order:
        return
    # Process immediately inside this worker task to avoid a second queue hop.
    activate_order_from_stripe(order_id_int, stripe_data)


@shared_task
def reconcile_pending_stripe_orders(limit: int | None = None) -> int:
    if not settings.STRIPE_SECRET_KEY:
        return 0

    reconcile_limit = int(
        limit if limit is not None else getattr(settings, "STRIPE_RECONCILE_BATCH_LIMIT", 100)
    )

    pending_orders = list(
        Order.objects.filter(status__in=[Order.Status.DRAFT, Order.Status.PENDING])
        .filter(
            Q(stripe_payment_intent_id__isnull=False)
            | Q(stripe_checkout_session_id__isnull=False)
        )
        .exclude(stripe_payment_intent_id="", stripe_checkout_session_id="")
        .select_related("member__user", "invoice")
        .prefetch_related("items__license")
        .order_by("-updated_at")[:reconcile_limit]
    )

    checkout_session_cache: dict[str, dict] = {}
    payment_intent_cache: dict[str, dict] = {}

    processed_count = 0
    reconciled_order_ids: list[int] = []
    for order in pending_orders:
        if not _can_reconcile_now(order.id):
            continue

        stripe_data = {}
        payment_details = {}
        payment_intent_id = order.stripe_payment_intent_id or ""
        checkout_session_id = order.stripe_checkout_session_id or ""

        try:
            if checkout_session_id:
                session = checkout_session_cache.get(checkout_session_id)
                if session is None:
                    session = stripe_adapter.retrieve_checkout_session(checkout_session_id)
                    checkout_session_cache[checkout_session_id] = session
                if _stripe_field(session, "payment_status") != "paid":
                    _set_reconcile_backoff(order.id, STRIPE_RECONCILE_BACKOFF_SECONDS)
                    continue
                stripe_data["stripe_checkout_session_id"] = _stripe_field(session, "id")
                stripe_data["stripe_customer_id"] = _stripe_field(session, "customer")
                session_pi = _stripe_field(session, "payment_intent")
                if isinstance(session_pi, str) and session_pi:
                    payment_intent_id = session_pi
                    stripe_data["stripe_payment_intent_id"] = session_pi

            if payment_intent_id:
                payment_intent = payment_intent_cache.get(payment_intent_id)
                if payment_intent is None:
                    payment_intent = stripe_adapter.retrieve_payment_intent(
                        payment_intent_id,
                        expand=["charges.data.payment_method_details"],
                    )
                    payment_intent_cache[payment_intent_id] = payment_intent
                if _stripe_field(payment_intent, "status") != "succeeded":
                    _set_reconcile_backoff(order.id, STRIPE_RECONCILE_BACKOFF_SECONDS)
                    continue
                stripe_data["stripe_payment_intent_id"] = _stripe_field(payment_intent, "id")
                stripe_data["stripe_customer_id"] = _stripe_field(payment_intent, "customer")
                charges_obj = _stripe_field(payment_intent, "charges", {})
                charges = _stripe_field(charges_obj, "data", [])
                if charges:
                    pm_details = _stripe_field(charges[0], "payment_method_details")
                    card = _stripe_field(pm_details, "card") or {}
                    payment_details = {
                        "payment_method": "card",
                        "payment_provider": "stripe",
                        "card_brand": _stripe_field(card, "brand", "") or "",
                        "card_last4": _stripe_field(card, "last4", "") or "",
                        "card_exp_month": _stripe_field(card, "exp_month"),
                        "card_exp_year": _stripe_field(card, "exp_year"),
                    }
            else:
                # No payment intent available and no paid checkout session.
                _set_reconcile_backoff(order.id, STRIPE_RECONCILE_BACKOFF_SECONDS)
                continue
        except stripe_adapter.StripeError:
            _set_reconcile_backoff(order.id, STRIPE_RECONCILE_ERROR_BACKOFF_SECONDS)
            continue

        updated = apply_payment_and_activate(
            order,
            actor=None,
            stripe_data=stripe_data,
            payment_details=payment_details,
            message="Payment reconciled from Stripe provider state and licenses activated.",
        )
        if updated:
            processed_count += 1
            reconciled_order_ids.append(order.id)
            _set_reconcile_backoff(order.id, 0)
        else:
            _set_reconcile_backoff(order.id, STRIPE_RECONCILE_BACKOFF_SECONDS)

    if processed_count:
        FinanceAuditLog.objects.create(
            action="stripe.reconciled",
            message=f"Reconciled {processed_count} pending Stripe orders.",
            metadata={
                "processed_count": processed_count,
                "order_ids": reconciled_order_ids,
            },
        )

    return processed_count


def invoice_recipient_emails(invoice: Invoice, recipients: list[str] | None = None) -> list[str]:
    if recipients:
        return list(
            dict.fromkeys(
                email.strip() for email in recipients if email and str(email).strip()
            )
        )
    collected: list[str] = []
    order_id = getattr(invoice, "order_id", None)
    ledger = invoice.order.ledger if order_id else Order.Ledger.FEDERATION
    if ledger == Order.Ledger.CLUB:
        if invoice.delivery_method and invoice.delivery_method != Invoice.DeliveryMethod.EMAIL:
            return []
        snapshot = [
            line.strip()
            for line in str(getattr(invoice, "bill_to_email", "") or "").splitlines()
            if line.strip()
        ]
        if snapshot:
            return list(dict.fromkeys(snapshot))
        if invoice.member_id:
            from clubmgmt.billing import invoice_emails

            collected.extend(invoice_emails(invoice.member))
        return list(dict.fromkeys(email for email in collected if email))
    member_email = ""
    if invoice.member:
        member_email = str(invoice.member.email or "").strip()
    if member_email:
        collected.append(member_email)
    collected.extend(invoice.club.notification_emails())
    return list(dict.fromkeys(email for email in collected if email))


def _dispatch_invoice_email(
    invoice: Invoice,
    copy: dict,
    recipients: list[str] | None = None,
    *,
    balance: bool = False,
) -> bool:
    recipient_list = invoice_recipient_emails(invoice, recipients)
    if not recipient_list:
        FinanceAuditLog.objects.create(
            action="invoice.email_skipped",
            message="Invoice email skipped because no recipients were found.",
            actor=None,
            club=invoice.club,
            member=invoice.member,
            order=invoice.order,
            invoice=invoice,
            metadata={"reason": "no_recipients"},
        )
        return True

    pdf_bytes = render_invoice_pdf(invoice, base_url=settings.FRONTEND_BASE_URL)
    if not pdf_bytes:
        FinanceAuditLog.objects.create(
            action="invoice.email_skipped",
            message="Invoice email skipped because PDF generation failed.",
            actor=None,
            club=invoice.club,
            member=invoice.member,
            order=invoice.order,
            invoice=invoice,
            metadata={"reason": "pdf_generation_failed"},
        )
        return False

    context = build_invoice_context(invoice)
    # The invoice PDF prints total_amount. outstanding() is already 0 when a
    # license invoice is mailed in the same step that records the payment.
    amount = invoice_balance_due_text(invoice) if balance else context["total_amount"]
    settled = (not balance) and (
        invoice.status == Invoice.Status.PAID or (invoice.outstanding() <= 0 and invoice.total > 0)
    )
    if balance:
        amount_line = copy["total"]
    elif settled:
        amount_line = copy["paid"]
    else:
        amount_line = copy["due"]
    context["copy"] = {
        "hello": copy["hello"],
        "ready": copy["ready"].format(number=invoice.invoice_number),
        "total": amount_line.format(total=amount),
        "pdf": copy["pdf"],
        "note": copy.get("note") or "",
        "thanks": copy["thanks"],
    }
    from accounts.email_layout import brand_context, chrome, invoice_email_payload

    language = str(getattr(invoice.club, "communication_language", "") or "en")
    status_key = "paid" if settled else "open"
    context["language"] = language
    context["subject"] = copy["subject"].format(number=invoice.invoice_number)
    context["preheader"] = context["copy"]["ready"]
    context["brand"] = brand_context(
        None if invoice.order.ledger != "club" else invoice.club,
        invoice.order.ledger != "club",
        language,
    )
    context["invoice"] = invoice_email_payload(invoice, language=language, amount=amount, status_key=status_key)
    context["footer_issuer"] = chrome(language)["federation"] if invoice.order.ledger != "club" else invoice.club.name
    context["why"] = chrome(language)["why_federation" if invoice.order.ledger != "club" else "why_club"]
    context["powered"] = chrome(language)["powered"]
    context["security"] = False
    from accounts.email_view import remember_email

    context["paragraphs"] = []
    context["steps"] = []
    context["read_in"] = chrome(language)["read_in"]
    context["languages"] = remember_email(
        kind="invoice_reminder" if balance else "invoice",
        language=language,
        club=None if invoice.order.ledger != "club" else invoice.club,
        federation=invoice.order.ledger != "club",
        payload={
            "subject": context["subject"],
            "greeting": context["copy"]["hello"],
            "paragraphs": [context["copy"]["ready"], context["copy"]["total"], context["copy"]["note"]],
            "invoice": context["invoice"],
            "invoice_id": invoice.id,
            "amount": amount,
            "status_key": status_key,
            "why": "federation" if invoice.order.ledger != "club" else "club",
        },
    )
    html = render_to_string("finance/invoice_email.html", context)
    text = render_to_string("finance/invoice_email.txt", context)
    attachment = {
        "filename": f"invoice_{invoice.invoice_number}.pdf",
        "content": base64.b64encode(pdf_bytes).decode("ascii"),
    }
    sent = True
    for recipient in recipient_list:
        success, error = send_resend_email(
            recipient,
            copy["subject"].format(number=invoice.invoice_number),
            html,
            text,
            attachments=[attachment],
        )
        FinanceAuditLog.objects.create(
            action="invoice.email_sent" if success else "invoice.email_failed",
            message="Invoice email dispatched." if success else f"Invoice email failed: {error}",
            actor=None,
            club=invoice.club,
            member=invoice.member,
            order=invoice.order,
            invoice=invoice,
            metadata={
                "recipient": recipient,
                "sent_at": timezone.now().isoformat(),
                "error": error if not success else "",
            },
        )
        sent = sent and success
    return sent


@shared_task
def send_invoice_email(invoice_id: int, recipients: list[str] | None = None) -> None:
    invoice = (
        Invoice.objects.select_related("order", "club", "member")
        .prefetch_related("order__items__license", "credit_notes", "payments")
        .filter(id=invoice_id)
        .first()
    )
    if not invoice:
        return
    from clubs.communications import invoice_copy_for_club

    _dispatch_invoice_email(invoice, invoice_copy_for_club(invoice.club), recipients)


@shared_task
def send_invoice_reminder_email(invoice_id: int, recipients: list[str] | None = None) -> None:
    invoice = (
        Invoice.objects.select_related("order", "club", "member")
        .prefetch_related("order__items__license", "credit_notes", "payments")
        .filter(id=invoice_id)
        .first()
    )
    if not invoice:
        return
    from clubs.communications import reminder_copy_for_club

    _dispatch_invoice_email(invoice, reminder_copy_for_club(invoice.club), recipients, balance=True)


@shared_task
def run_module_renewals() -> int:
    from .module_renewals import run_module_renewal_job

    return run_module_renewal_job()


@shared_task
def run_club_fee_billing_schedules() -> int:
    from .club_fee_billing import run_due_schedules

    invoice_ids = run_due_schedules()
    for invoice_id in invoice_ids:
        send_invoice_email.delay(invoice_id)
    return len(invoice_ids)


@shared_task
def reconcile_expired_licenses() -> int:
    expired_count = expire_outdated_licenses(actor=None)
    if expired_count:
        FinanceAuditLog.objects.create(
            action="licenses.expiry_reconciled",
            message=f"Automatically expired {expired_count} licenses.",
            metadata={"expired_count": expired_count},
        )
    return expired_count


@shared_task
def activate_eligible_paid_licenses() -> int:
    today = timezone.localdate()
    now = timezone.now()
    expire_outdated_licenses(actor=None)
    eligible_licenses = (
        License.objects.filter(status=License.Status.PENDING)
        .filter(Q(start_date__lte=today, end_date__gte=today) | unlocked_duration_q())
        .filter(
            # A club license waits for a paid order. A staff license has no
            # order; issuing it is the authorisation, and club may be empty.
            Q(order_items__order__status=Order.Status.PAID) | Q(club__isnull=True)
        )
        .select_related("member", "club")
        .distinct()
    )

    activated_count = 0
    activated_license_ids = []
    conflict_license_ids = []
    for license_record in eligible_licenses:
        blocked = placeholder_activation_block(license_record, today)
        if blocked:
            continue
        has_conflict = License.objects.filter(
            member=license_record.member,
            status=License.Status.ACTIVE,
        ).exclude(id=license_record.id).exists()
        if has_conflict:
            conflict_license_ids.append(license_record.id)
            continue
        previous_status = license_record.status
        license_record.status = License.Status.ACTIVE
        license_record.issued_at = now
        try:
            license_record.save(update_fields=["status", "issued_at", "updated_at"])
        except IntegrityError:
            conflict_license_ids.append(license_record.id)
            continue
        log_license_status_change(
            license_record,
            status_before=previous_status,
            actor=None,
            reason="Automatic deferred activation reconciliation task.",
            metadata={"source": "activate_eligible_paid_licenses"},
        )
        activated_count += 1
        activated_license_ids.append(license_record.id)

    if activated_count or conflict_license_ids:
        FinanceAuditLog.objects.create(
            action="licenses.activation_reconciled",
            message=f"Automatically activated {activated_count} eligible licenses.",
            metadata={
                "activated_count": activated_count,
                "activated_license_ids": activated_license_ids,
                "conflict_license_ids": conflict_license_ids,
            },
        )

    return activated_count
