"""Branded HTML and plain text for the existing system emails."""

from __future__ import annotations

import re
from decimal import Decimal
from html import escape

from django.conf import settings
from django.template.loader import render_to_string
from django.utils.html import strip_tags

from accounts.email_brand import club_logo, federation_logo, public_origin
from clubs.document_copy import DOCUMENT_LANGUAGES, document_language, email_parts, email_template_known

CHROME = {
    "en": {
        "federation": "Luxembourg Taekwondo Federation",
        "open": "Open",
        "overdue": "Overdue",
        "paid": "Paid",
        "subtotal": "Subtotal",
        "vat": "VAT",
        "due": "Amount due",
        "reference": "Payment reference",
        "beneficiary": "Beneficiary",
        "pdf": "The PDF is attached to this email.",
        "security": "We will never ask for your password by email.",
        "why_club": "You received this email because of your club.",
        "why_federation": "You received this email from the Luxembourg Taekwondo Federation.",
        "why_security": "You received this email about your LTF Dojang Hub account.",
        "powered": "Powered by LTF Dojang Hub",
        "license": "License",
        "module": "Module",
        "club_fee": "Club fee",
        "membership_fee": "Membership fee",
        "license_fee": "License fee",
        "open_link": "Open",
        "read_in": "Read in",
        "credited": "Credited",
        "confirmed": "Confirmed",
        "total": "Total",
        "original_invoice": "Original invoice",
    },
    "fr": {
        "federation": "Fédération Luxembourgeoise de Taekwondo",
        "open": "Ouverte",
        "overdue": "En retard",
        "paid": "Payée",
        "subtotal": "Sous-total",
        "vat": "TVA",
        "due": "Montant dû",
        "reference": "Référence de paiement",
        "beneficiary": "Bénéficiaire",
        "pdf": "Le PDF est joint à cet e-mail.",
        "security": "Nous ne vous demanderons jamais votre mot de passe par e-mail.",
        "why_club": "Vous recevez cet e-mail en lien avec votre club.",
        "why_federation": "Vous recevez cet e-mail de la Fédération Luxembourgeoise de Taekwondo.",
        "why_security": "Vous recevez cet e-mail au sujet de votre compte LTF Dojang Hub.",
        "powered": "Propulsé par LTF Dojang Hub",
        "license": "Licence",
        "module": "Module",
        "club_fee": "Cotisation du club",
        "membership_fee": "Cotisation",
        "license_fee": "Droit de licence",
        "open_link": "Ouvrir",
        "read_in": "Lire en",
        "credited": "Crédité",
        "confirmed": "Confirmé",
        "total": "Total",
        "original_invoice": "Facture d'origine",
    },
    "de": {
        "federation": "Luxemburger Taekwondo-Föderation",
        "open": "Offen",
        "overdue": "Überfällig",
        "paid": "Bezahlt",
        "subtotal": "Zwischensumme",
        "vat": "MwSt.",
        "due": "Fälliger Betrag",
        "reference": "Zahlungsreferenz",
        "beneficiary": "Empfänger",
        "pdf": "Das PDF ist dieser E-Mail beigefügt.",
        "security": "Wir fragen Sie niemals per E-Mail nach Ihrem Passwort.",
        "why_club": "Sie erhalten diese E-Mail wegen Ihres Vereins.",
        "why_federation": "Sie erhalten diese E-Mail von der Luxemburger Taekwondo-Föderation.",
        "why_security": "Sie erhalten diese E-Mail zu Ihrem LTF-Dojang-Hub-Konto.",
        "powered": "Bereitgestellt von LTF Dojang Hub",
        "license": "Lizenz",
        "module": "Modul",
        "club_fee": "Vereinsbeitrag",
        "membership_fee": "Mitgliedsbeitrag",
        "license_fee": "Lizenzgebühr",
        "open_link": "Öffnen",
        "read_in": "Lesen auf",
        "credited": "Gutgeschrieben",
        "confirmed": "Bestätigt",
        "total": "Gesamt",
        "original_invoice": "Ursprüngliche Rechnung",
    },
    "lb": {
        "federation": "Lëtzebuerger Taekwondo Federatioun",
        "open": "Op",
        "overdue": "Iwwerfälleg",
        "paid": "Bezuelt",
        "subtotal": "Subtotal",
        "vat": "TVA",
        "due": "Ze bezuelen",
        "reference": "Bezuelreferenz",
        "beneficiary": "Empfänger",
        "pdf": "De PDF ass un dës E-Mail ugemaach.",
        "security": "Mir froen ni per E-Mail no Ärem Passwuert.",
        "why_club": "Dir kritt dës E-Mail wéinst Ärem Veräin.",
        "why_federation": "Dir kritt dës E-Mail vun der Lëtzebuerger Taekwondo Federatioun.",
        "why_security": "Dir kritt dës E-Mail iwwer Äre LTF Dojang Hub Kont.",
        "powered": "Bereetgestallt vum LTF Dojang Hub",
        "license": "Lizenz",
        "module": "Modul",
        "club_fee": "Veräinsbäitrag",
        "membership_fee": "Memberschaftsbäitrag",
        "license_fee": "Lizenzkäschten",
        "open_link": "Opmaachen",
        "read_in": "Liesen op",
        "credited": "Guttgeschriwwen",
        "confirmed": "Confirméiert",
        "total": "Total",
        "original_invoice": "Ursprénglech Rechnung",
    },
}

_STACK_RANK = {"lb": 0, "en": 1, "de": 2, "fr": 3}
STACK_LANGUAGES = tuple(sorted(DOCUMENT_LANGUAGES, key=_STACK_RANK.get))
_STATUS_WORD = {
    "accepted": {"lb": "akzeptéiert", "en": "accepted", "de": "angenommen", "fr": "accepté"},
    "rejected": {"lb": "refuséiert", "en": "rejected", "de": "abgelehnt", "fr": "refusé"},
    "cancelled": {"lb": "annuléiert", "en": "cancelled", "de": "abgebrochen", "fr": "annulé"},
}
_LOCALE_IN_URL = re.compile(r"/(en|fr|de|lb)(?=/|$|\?)")


def chrome(language: str | None) -> dict:
    return CHROME[document_language(language)]


def mfa_copy(language: str | None) -> dict:
    parts = email_parts("mfa", language)
    return {"subject": parts["subject"], "greeting": parts["greeting"], "body": " ".join(parts["paragraphs"])}


def localized_url(url: str, language: str) -> str:
    if not url:
        return ""
    return _LOCALE_IN_URL.sub(f"/{document_language(language)}", str(url), count=1)


def brand_context(club, federation: bool, language: str) -> dict:
    words = chrome(language)
    mark = federation_logo()
    if federation or club is None:
        logo = mark
        return {
            "kind": "federation",
            "title": words["federation"],
            "logo_url": logo["url"],
            "logo_alt": logo["alt"],
            "initials": "",
            "ltf_mark_url": "",
            "ltf_mark_alt": "",
        }
    logo = club_logo(club)
    return {
        "kind": "club",
        "title": str(getattr(club, "name", "") or "Club"),
        "logo_url": logo["url"],
        "logo_alt": logo["alt"],
        "initials": logo["initials"],
        "ltf_mark_url": mark["url"],
        "ltf_mark_alt": mark["alt"],
    }


def _jsonable(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    return value


def prepare_email_values(language: str, values: dict | None, action_url: str = "") -> dict:
    return _prepared_values(language, values, action_url)


def _prepared_values(language: str, values: dict | None, action_url: str) -> dict:
    prepared = dict(values or {})
    kind = str(prepared.get("kind") or "")
    if kind in _STATUS_WORD:
        prepared["kind"] = _STATUS_WORD[kind][language]
    localized = localized_url(action_url, language) if action_url else ""
    for key in ("url", "reset_url", "invite_url", "action_url"):
        if prepared.get(key):
            prepared[key] = localized_url(str(prepared[key]), language)
    if localized:
        prepared.setdefault("url", localized)
    return prepared


def catalog_subject(template: str, **values) -> str:
    prepared = _prepared_values("lb", values, str(values.get("url") or values.get("action_url") or ""))
    return email_parts(template, "lb", **prepared)["subject"]


def _catalog_sections(template: str, values: dict | None, *, action_url: str, code: str, invoice, reminder) -> list[dict]:
    sections = []
    for language in STACK_LANGUAGES:
        prepared = _prepared_values(language, values, action_url)
        omit = []
        if not str(prepared.get("reason") or "").strip():
            omit.append("reason")
        if not str(prepared.get("note") or "").strip():
            omit.append("note")
        parts = email_parts(template, language, omit=tuple(omit), **prepared)
        sections.append(
            {
                "language": language,
                "subject": parts["subject"],
                "greeting": parts["greeting"],
                "paragraphs": parts["paragraphs"],
                "action_label": parts["action"],
                "action_url": localized_url(action_url, language) if action_url else "",
                "code": code,
                "reminder": reminder,
                "invoice": invoice,
            }
        )
    return sections


def _finish_sections(sections: list[dict], *, club, federation: bool, security: bool, why: str) -> list[dict]:
    found = {str(item.get("language") or "") for item in sections}
    if found != set(STACK_LANGUAGES):
        raise ValueError("An outgoing email needs the sections lb, en, de, and fr.")
    why_key = {"club": "why_club", "federation": "why_federation"}.get(why, "why_security")
    rank = {code: index for index, code in enumerate(STACK_LANGUAGES)}
    finished = []
    for item in sorted(sections, key=lambda row: rank[str(row.get("language"))]):
        language = str(item["language"])
        words = chrome(language)
        finished.append(
            {
                **item,
                "language": language,
                "paragraphs": [part for part in (item.get("paragraphs") or []) if str(part or "").strip()],
                "action_label": item.get("action_label") or words["open_link"],
                "action_url": str(item.get("action_url") or ""),
                "code": str(item.get("code") or ""),
                "brand": brand_context(club, federation, language),
                "security": security,
                "security_note": words["security"],
                "footer_issuer": words["federation"] if federation or club is None else str(getattr(club, "name", "") or ""),
                "why": words[why_key],
                "powered": words["powered"],
            }
        )
    return finished


def _plain_sections(sections: list[dict]) -> str:
    chunks = []
    for section in sections:
        lines = [section["language"].upper(), "----------"]
        if section.get("greeting"):
            lines.append(str(section["greeting"]))
        lines.extend(str(part) for part in section["paragraphs"])
        if section.get("code"):
            lines.append(str(section["code"]))
        reminder = section.get("reminder") if isinstance(section.get("reminder"), dict) else None
        if reminder:
            lines.append(str(reminder.get("summary") or ""))
            if reminder.get("date"):
                lines.append(str(reminder["date"]))
        invoice = section.get("invoice") if isinstance(section.get("invoice"), dict) else None
        if invoice:
            lines.append(str(invoice.get("amount") or ""))
            lines.append(str(invoice.get("reference") or ""))
        if section.get("action_url"):
            lines.append(f"{section.get('action_label') or ''} {section['action_url']}".strip())
        if section.get("security"):
            lines.append(str(section["security_note"]))
        lines.append(str(section["why"]))
        chunks.append("\n".join(line for line in lines if str(line or "").strip()))
    return "\n\n".join(chunks)


def _render_one(
    *,
    language: str,
    club,
    federation: bool,
    subject: str,
    preheader: str,
    greeting: str,
    paragraphs: list[str] | None,
    action_label: str,
    action_url: str,
    code: str,
    steps: list[str] | None,
    reminder,
    invoice,
    security: bool,
    why: str,
    languages: list | None,
) -> tuple[str, str]:
    words = chrome(language)
    why_key = {"club": "why_club", "federation": "why_federation"}.get(why, "why_security")
    html = render_to_string(
        "email/base.html",
        {
            "language": document_language(language),
            "read_in": words["read_in"],
            "languages": languages or [],
            "subject": subject,
            "preheader": preheader or subject,
            "brand": brand_context(club, federation, language),
            "greeting": greeting,
            "paragraphs": paragraphs or [],
            "action_label": action_label or words["open_link"],
            "action_url": action_url,
            "code": code,
            "steps": steps or [],
            "reminder": reminder,
            "invoice": invoice,
            "security": security,
            "security_note": words["security"],
            "footer_issuer": words["federation"] if federation or club is None else str(getattr(club, "name", "") or ""),
            "why": words[why_key],
            "powered": words["powered"],
        },
    )
    text_parts = [greeting, *(paragraphs or [])]
    if code:
        text_parts.append(code)
    if steps:
        text_parts.extend(steps)
    if reminder:
        text_parts.append(str(reminder.get("summary") or ""))
        if reminder.get("date"):
            text_parts.append(str(reminder["date"]))
    if invoice:
        text_parts.append(str(invoice.get("amount") or ""))
        text_parts.append(str(invoice.get("reference") or ""))
    if action_url:
        text_parts.append(action_url)
    if security:
        text_parts.append(words["security"])
    text = "\n\n".join(part for part in text_parts if str(part or "").strip())
    return html, text or strip_tags(html)


def render_system_email(
    *,
    language: str,
    club=None,
    federation: bool = False,
    subject: str = "",
    preheader: str = "",
    greeting: str = "",
    paragraphs: list[str] | None = None,
    action_label: str = "",
    action_url: str = "",
    code: str = "",
    steps: list[str] | None = None,
    reminder: dict | None = None,
    invoice: dict | None = None,
    security: bool = False,
    why: str = "security",
    kind: str = "",
    sensitive: bool = False,
    replay: dict | None = None,
    extra: dict | None = None,
    publish: bool = True,
    languages: list | None = None,
    sections: list | None = None,
) -> tuple[str, str]:
    language_links = languages
    if publish and language_links is None:
        from accounts.email_view import remember_email

        language_links = remember_email(
            kind=kind or "message",
            language=language,
            club=club,
            federation=federation or club is None,
            sensitive=sensitive,
            payload=_jsonable(
                {
                    "subject": subject,
                    "greeting": greeting,
                    "paragraphs": [] if sensitive else list(paragraphs or []),
                    "action_label": action_label,
                    "action_url": "" if sensitive else action_url,
                    "code": "" if sensitive else code,
                    "reminder": reminder,
                    "invoice": invoice,
                    "security": security,
                    "why": why,
                    "replay": replay or {},
                    **(extra or {}),
                }
            ),
        )
    if not publish:
        return _render_one(
            language=language,
            club=club,
            federation=federation,
            subject=subject,
            preheader=preheader,
            greeting=greeting,
            paragraphs=paragraphs,
            action_label=action_label,
            action_url=action_url,
            code=code,
            steps=steps,
            reminder=reminder,
            invoice=invoice,
            security=security,
            why=why,
            languages=language_links,
        )
    template = str((replay or {}).get("template") or "")
    if not template and email_template_known(kind):
        template = kind
    built = sections
    if built is None and template:
        built = _catalog_sections(
            template,
            (replay or {}).get("values") if isinstance((replay or {}).get("values"), dict) else {},
            action_url=action_url,
            code=code,
            invoice=invoice,
            reminder=reminder,
        )
    if built is None:
        raise ValueError("An outgoing email needs a catalog template or four language sections.")
    finished = _finish_sections(built, club=club, federation=federation, security=security, why=why)
    lead = finished[0]
    html = render_to_string(
        "email/stack.html",
        {
            "subject": lead["subject"] or subject,
            "preheader": preheader or lead["subject"] or subject,
            "stack": STACK_LANGUAGES,
            "sections": finished,
        },
    )
    return html, _plain_sections(finished)


def line_category(item, ledger: str, language: str) -> str:
    from licenses.document_categories import categories_for_items

    found = categories_for_items(ledger, [item])
    if not found:
        return ""
    return chrome(language).get(found[0], "")


def _money(amount, currency: str) -> str:
    return f"{Decimal(amount):.2f} {currency}"


def _visible_category(label: str, category: str) -> str:
    if category and category.casefold() == str(label or "").casefold():
        return ""
    return category


def _unit_price(amount, quantity: int) -> Decimal:
    qty = quantity if quantity else 1
    return (Decimal(amount) / Decimal(qty)).quantize(Decimal("0.01"))


def _table_headings(language: str) -> dict:
    from clubs.document_copy import invoice_labels

    labels = invoice_labels(language)
    return {
        "item_heading": labels["item"],
        "qty_heading": labels["qty"],
        "unit_heading": labels["unit_price"],
        "total_heading": labels["total"],
    }


def _order_items_for_email(order):
    return order.items.select_related(
        "license",
        "license__license_type",
        "fee_type",
        "bundle",
        "order",
        "order__club",
    ).prefetch_related("module_purchase", "renewal_purchases")


def grouped_email_lines(rows: list[dict], currency: str) -> list[dict]:
    """One summary row per label, category, and unit price, in first-seen order."""
    grouped: dict[tuple, dict] = {}
    order: list[tuple] = []
    for row in rows:
        label = str(row.get("label") or "").strip()
        category = _visible_category(label, str(row.get("category") or ""))
        quantity = int(row.get("qty") or 1)
        amount = Decimal(row.get("amount") or 0)
        unit = Decimal(row.get("unit") if row.get("unit") is not None else _unit_price(amount, quantity))
        key = (label, category, unit)
        if key not in grouped:
            grouped[key] = {"label": label, "category": category, "qty": 0, "unit": unit, "amount": Decimal("0.00")}
            order.append(key)
        grouped[key]["qty"] += quantity
        grouped[key]["amount"] += amount
    return [
        {
            "label": grouped[key]["label"],
            "category": grouped[key]["category"],
            "qty": str(grouped[key]["qty"]),
            "unit_price": _money(grouped[key]["unit"], currency),
            "amount": _money(grouped[key]["amount"], currency),
        }
        for key in order
    ]


def invoice_item_email_rows(invoice, language: str) -> list[dict]:
    from licenses.pdf_utils import invoice_item_label

    words = chrome(language)
    ledger = invoice.order.ledger
    rows = []
    for item in _order_items_for_email(invoice.order):
        label = invoice_item_label(item, language).strip() or words.get("license", "Item")
        quantity = int(item.quantity or 1)
        amount = item.line_amount()
        rows.append(
            {
                "label": label,
                "category": line_category(item, ledger, language),
                "qty": quantity,
                "unit": _unit_price(amount, quantity),
                "amount": amount,
            }
        )
    return rows


def _payment_fields(invoice, *, include_payment: bool) -> dict:
    if not include_payment:
        return {"iban": "", "bic": "", "beneficiary": "", "methods": []}
    from licenses.payment_channels import invoice_payment_methods

    methods = invoice_payment_methods(invoice)
    bank = next((method for method in methods if method["kind"] == "bank_transfer"), None)
    return {
        "iban": bank["iban"] if bank else "",
        "bic": bank["bic"] if bank else "",
        "beneficiary": bank["account_holder"] if bank else "",
        "methods": methods,
    }


def invoice_email_payload(
    invoice,
    *,
    language: str,
    amount: str,
    status_key: str,
    include_payment: bool | None = None,
) -> dict:
    words = chrome(language)
    paid = status_key == "paid"
    if include_payment is None:
        include_payment = not paid
    payment = _payment_fields(invoice, include_payment=include_payment)
    return {
        "amount": amount,
        "status": words.get(status_key, words["open"]),
        "lines": grouped_email_lines(invoice_item_email_rows(invoice, language), invoice.currency),
        **_table_headings(language),
        "subtotal_label": words["subtotal"],
        "subtotal": _money(invoice.subtotal, invoice.currency),
        "vat_label": words["vat"],
        "vat": _money(invoice.tax_total, invoice.currency) if invoice.tax_total else "",
        "due_label": words["total"] if paid else words["due"],
        "due": amount,
        "reference_label": words["reference"],
        "reference": invoice.invoice_number,
        "iban": payment["iban"],
        "bic": payment["bic"],
        "beneficiary_label": words["beneficiary"],
        "beneficiary": payment["beneficiary"],
        "methods": payment["methods"],
        "pdf_note": words["pdf"],
    }


def credit_note_email_payload(note, *, language: str, amount: str) -> dict:
    from clubs.document_copy import credit_note_labels
    from licenses.pdf_utils import invoice_item_label

    invoice = note.invoice
    words = chrome(language)
    ledger = invoice.order.ledger
    currency = invoice.currency
    credited = list(
        note.lines.select_related(
            "order_item",
            "order_item__license",
            "order_item__license__license_type",
            "order_item__fee_type",
            "order_item__bundle",
            "order_item__order",
            "order_item__order__club",
            "license",
            "license__license_type",
        )
    )
    rows = []
    if credited:
        for line in credited:
            item = line.order_item
            snapshot = str(line.license_label_snapshot or "").strip()
            label = snapshot or invoice_item_label(item, language).strip() or words.get("license", "Item")
            quantity = int(getattr(item, "quantity", 1) or 1)
            line_amount = Decimal(line.amount)
            rows.append(
                {
                    "label": label,
                    "category": line_category(item, ledger, language),
                    "qty": quantity,
                    "unit": _unit_price(line_amount, quantity),
                    "amount": line_amount,
                }
            )
    else:
        fallback = str(note.reason or "").strip() or credit_note_labels(language)["title"]
        rows.append(
            {
                "label": fallback,
                "category": "",
                "qty": 1,
                "unit": Decimal(note.amount),
                "amount": Decimal(note.amount),
            }
        )
    return {
        "amount": amount,
        "status": words.get("credited", words["open"]),
        "lines": grouped_email_lines(rows, currency),
        **_table_headings(language),
        "subtotal_label": words["subtotal"],
        "subtotal": _money(note.amount, currency),
        "vat_label": words["vat"],
        "vat": "",
        "due_label": words["total"],
        "due": amount,
        "reference_label": words["reference"],
        "reference": note.credit_number,
        "iban": "",
        "bic": "",
        "beneficiary_label": words["beneficiary"],
        "beneficiary": "",
        "methods": [],
        "pdf_note": words["pdf"],
        "document": note.credit_number,
        "original_invoice": invoice.invoice_number,
        "original_label": words["original_invoice"],
    }


def bundled_ltf_logo_url() -> str:
    return f"{public_origin()}/brand/ltf-logo-transparent.png"


def escape_text(value) -> str:
    return escape(str(value or ""))
