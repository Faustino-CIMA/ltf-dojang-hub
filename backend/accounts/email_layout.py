"""Branded HTML and plain text for the existing system emails."""

from __future__ import annotations

from html import escape

from django.conf import settings
from django.template.loader import render_to_string
from django.utils.html import strip_tags

from accounts.email_brand import club_logo, federation_logo, public_origin
from clubs.document_copy import document_language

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

MFA_COPY = {
    "en": {
        "subject": "Your LTF Dojang Hub sign-in code",
        "greeting": "Hello,",
        "body": "Use this code to sign in. It expires in 10 minutes.",
    },
    "fr": {
        "subject": "Votre code de connexion LTF Dojang Hub",
        "greeting": "Bonjour,",
        "body": "Utilisez ce code pour vous connecter. Il expire dans 10 minutes.",
    },
    "de": {
        "subject": "Ihr Anmeldecode für LTF Dojang Hub",
        "greeting": "Guten Tag,",
        "body": "Verwenden Sie diesen Code zur Anmeldung. Er läuft in 10 Minuten ab.",
    },
    "lb": {
        "subject": "Äre Code fir Iech um LTF Dojang Hub unzemellen",
        "greeting": "Moien,",
        "body": "Benotzt dëse Code fir Iech unzemellen. E leeft a 10 Minutten of.",
    },
}


def chrome(language: str | None) -> dict:
    return CHROME[document_language(language)]


def mfa_copy(language: str | None) -> dict:
    return MFA_COPY[document_language(language)]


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
) -> tuple[str, str]:
    words = chrome(language)
    why_key = {"club": "why_club", "federation": "why_federation"}.get(why, "why_security")
    language_links = languages
    if publish and language_links is None:
        from accounts.email_view import remember_email

        language_links = remember_email(
            kind=kind or "message",
            language=language,
            club=club,
            federation=federation or club is None,
            sensitive=sensitive,
            payload={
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
            },
        )
    html = render_to_string(
        "email/base.html",
        {
            "language": document_language(language),
            "read_in": words["read_in"],
            "languages": language_links or [],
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


def line_category(item, ledger: str, language: str) -> str:
    from licenses.document_categories import categories_for_items

    found = categories_for_items(ledger, [item])
    if not found:
        return ""
    return chrome(language).get(found[0], "")


def invoice_email_payload(invoice, *, language: str, amount: str, status_key: str) -> dict:
    words = chrome(language)
    ledger = invoice.order.ledger
    lines = []
    for item in invoice.order.items.all():
        label = str(item.description or "").strip() or words.get("license", "Item")
        amount_line = item.line_amount()
        lines.append(
            {
                "label": label,
                "category": line_category(item, ledger, language),
                "amount": f"{amount_line:.2f} {invoice.currency}",
            }
        )
    from licenses.payment_channels import issuer_channels

    federation = ledger != "club"
    channels = issuer_channels(invoice)
    if federation:
        iban = str(getattr(settings, "INVOICE_SEPA_IBAN", "") or "")
        bic = str(getattr(settings, "INVOICE_SEPA_BIC", "") or "")
        beneficiary = str(getattr(settings, "INVOICE_SEPA_BENEFICIARY", "") or "") or words["federation"]
    else:
        iban = str(getattr(invoice.club, "iban", "") or "")
        bic = ""
        beneficiary = str(getattr(invoice.club, "name", "") or "")
    if not channels["bank_transfer"]:
        iban = ""
        bic = ""
        beneficiary = ""
    return {
        "amount": amount,
        "status": words.get(status_key, words["open"]),
        "lines": lines,
        "subtotal_label": words["subtotal"],
        "subtotal": f"{invoice.subtotal:.2f} {invoice.currency}",
        "vat_label": words["vat"],
        "vat": f"{invoice.tax_total:.2f} {invoice.currency}" if invoice.tax_total else "",
        "due_label": words["due"],
        "due": amount,
        "reference_label": words["reference"],
        "reference": invoice.invoice_number,
        "iban": iban,
        "bic": bic,
        "beneficiary_label": words["beneficiary"],
        "beneficiary": beneficiary,
        "pdf_note": words["pdf"],
    }


def bundled_ltf_logo_url() -> str:
    return f"{public_origin()}/brand/ltf-logo-transparent.png"


def escape_text(value) -> str:
    return escape(str(value or ""))
