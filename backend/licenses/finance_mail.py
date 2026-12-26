"""Credit-note and order emails. Failures stay in the log and do not undo the document."""

from __future__ import annotations

import base64
import logging

from django.conf import settings
from django.db import transaction

from accounts.email_layout import chrome, render_system_email
from accounts.email_utils import send_resend_email
from clubs.document_copy import document_language, resolve_document_language

logger = logging.getLogger(__name__)

COPY = {
    "en": {
        "credit_subject": "Credit note {number}",
        "credit_body": "Credit note {number} is ready. It refers to invoice {invoice}.",
        "order_subject": "Order {number}",
        "order_body": "Order {number} is confirmed.",
        "view_order": "View the order",
    },
    "fr": {
        "credit_subject": "Avoir {number}",
        "credit_body": "L'avoir {number} est prêt. Il se rapporte à la facture {invoice}.",
        "order_subject": "Commande {number}",
        "order_body": "La commande {number} est confirmée.",
        "view_order": "Voir la commande",
    },
    "de": {
        "credit_subject": "Gutschrift {number}",
        "credit_body": "Die Gutschrift {number} ist bereit. Sie bezieht sich auf Rechnung {invoice}.",
        "order_subject": "Bestellung {number}",
        "order_body": "Die Bestellung {number} ist bestätigt.",
        "view_order": "Bestellung ansehen",
    },
    "lb": {
        "credit_subject": "Gutschrëft {number}",
        "credit_body": "D'Gutschrëft {number} ass prett. Se bezitt sech op d'Rechnung {invoice}.",
        "order_subject": "Bestellung {number}",
        "order_body": "D'Bestellung {number} ass confirméiert.",
        "view_order": "Bestellung weisen",
    },
}


def _words(language: str) -> dict:
    return COPY.get(language) or COPY["en"]


def _recipients(club, member) -> list[str]:
    found = []
    if member is not None:
        email = str(getattr(member, "email", "") or "").strip()
        if email:
            found.append(email)
    for email in club.notification_emails():
        if email not in found:
            found.append(email)
    return found


def document_block(invoice, *, language: str, amount: str, status_key: str, reference: str, original: str = "") -> dict:
    from accounts.email_layout import invoice_email_payload

    words = chrome(language)
    payload = invoice_email_payload(
        invoice,
        language=language,
        amount=amount,
        status_key=status_key,
        include_payment=False,
    )
    payload["status"] = words.get(status_key, status_key)
    payload["document"] = reference
    payload["reference"] = reference
    payload["due_label"] = words.get("total", words["due"])
    payload["due"] = amount
    payload["amount"] = amount
    payload["iban"] = ""
    payload["bic"] = ""
    payload["beneficiary"] = ""
    payload["methods"] = []
    if original:
        payload["original_invoice"] = original
        payload["original_label"] = words["original_invoice"]
    else:
        payload["pdf_note"] = ""
    return payload


def credit_note_block(note, *, language: str, amount: str) -> dict:
    from accounts.email_layout import credit_note_email_payload

    return credit_note_email_payload(note, language=language, amount=amount)


def credit_note_context(note_id: int, language: str | None = None) -> dict | None:
    from licenses.models import CreditNote

    note = (
        CreditNote.objects.select_related("invoice__order", "invoice__club", "invoice__member")
        .filter(pk=note_id)
        .first()
    )
    if note is None:
        return None
    invoice = note.invoice
    club = invoice.club
    language = resolve_document_language(club=club) if language is None else document_language(language)
    words = _words(language)
    federation = invoice.order.ledger != "club"
    amount = f"{note.amount:.2f} {invoice.currency}"
    return {
        "note": note,
        "club": club,
        "member": invoice.member,
        "federation": federation,
        "language": language,
        "subject": words["credit_subject"].format(number=note.credit_number),
        "greeting": chrome(language)["federation"] if federation else club.name,
        "paragraphs": [words["credit_body"].format(number=note.credit_number, invoice=invoice.invoice_number)],
        "invoice": credit_note_block(note, language=language, amount=amount),
    }


def order_context(order_id: int, language: str | None = None) -> dict | None:
    from licenses.models import Order

    order = Order.objects.select_related("club", "member", "invoice").filter(pk=order_id).first()
    if order is None:
        return None
    club = order.club
    language = resolve_document_language(club=club) if language is None else document_language(language)
    words = _words(language)
    federation = order.ledger != "club"
    amount = f"{order.total:.2f} {order.currency}"
    invoice = getattr(order, "invoice", None)
    block = None
    if invoice is not None:
        block = document_block(
            invoice,
            language=language,
            amount=amount,
            status_key="confirmed",
            reference=order.order_number,
        )
    origin = str(getattr(settings, "FRONTEND_BASE_URL", "") or "").rstrip("/")
    desk = "ltf-finance" if federation else "club"
    return {
        "order": order,
        "club": club,
        "member": order.member,
        "federation": federation,
        "language": language,
        "subject": words["order_subject"].format(number=order.order_number),
        "greeting": "",
        "paragraphs": [words["order_body"].format(number=order.order_number)],
        "action_label": words["view_order"],
        "action_url": f"{origin}/{language}/dashboard/{desk}/orders/{order.id}",
        "invoice": block,
    }


def _stacked(builder, record_id: int) -> list[dict]:
    from accounts.email_layout import STACK_LANGUAGES

    sections = []
    for language in STACK_LANGUAGES:
        built = builder(record_id, language)
        if built is None:
            return []
        sections.append(
            {
                "language": language,
                "subject": built["subject"],
                "greeting": built.get("greeting") or "",
                "paragraphs": built["paragraphs"],
                "action_label": built.get("action_label") or "",
                "action_url": built.get("action_url") or "",
                "invoice": built.get("invoice"),
            }
        )
    return sections


def send_credit_note_email(note_id: int) -> bool:
    sections = _stacked(credit_note_context, note_id)
    if not sections:
        return False
    built = credit_note_context(note_id, "lb")
    note = built["note"]
    club = built["club"]
    federation = built["federation"]
    subject = built["subject"]
    html, text = render_system_email(
        language="lb",
        club=None if federation else club,
        federation=federation,
        subject=subject,
        why="federation" if federation else "club",
        kind="credit_note",
        extra={"credit_note_id": note.id},
        sections=sections,
    )
    attachment = None
    if note.pdf_file:
        try:
            note.pdf_file.open("rb")
            raw = note.pdf_file.read()
            note.pdf_file.close()
            if raw:
                from .pdf_utils import credit_note_download_filename

                attachment = {
                    "filename": credit_note_download_filename(note),
                    "content": base64.b64encode(raw).decode("ascii"),
                }
        except OSError:
            logger.warning("credit note pdf unreadable id=%s", note_id)
    sent = False
    for email in _recipients(club, built["member"]):
        ok, error = send_resend_email(
            email,
            subject,
            html,
            text,
            attachments=[attachment] if attachment else None,
        )
        sent = sent or ok
        if error:
            logger.warning("credit note email failed id=%s", note_id)
    return sent


def queue_credit_note_email(note_id: int) -> None:
    transaction.on_commit(lambda: send_credit_note_email(note_id))


def send_order_confirmation(order_id: int) -> bool:
    sections = _stacked(order_context, order_id)
    if not sections:
        return False
    built = order_context(order_id, "lb")
    order = built["order"]
    club = built["club"]
    federation = built["federation"]
    subject = built["subject"]
    html, text = render_system_email(
        language="lb",
        club=None if federation else club,
        federation=federation,
        subject=subject,
        why="federation" if federation else "club",
        kind="order",
        extra={"order_id": order.id},
        sections=sections,
    )
    sent = False
    for email in _recipients(club, order.member):
        ok, error = send_resend_email(email, subject, html, text)
        sent = sent or ok
        if error:
            logger.warning("order email failed id=%s", order_id)
    return sent


def queue_order_confirmation(order_id: int) -> None:
    transaction.on_commit(lambda: send_order_confirmation(order_id))
