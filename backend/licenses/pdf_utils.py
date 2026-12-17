from __future__ import annotations

import re
import unicodedata
from decimal import Decimal
from io import BytesIO
from pathlib import Path

from django.template.loader import render_to_string
from django.utils import timezone

from .models import Invoice, Order

_ZERO_FAMILY_REBATE = re.compile(
    r"\s*\((?:0+(?:[.,]0+)?\s*%|0+(?:[.,]0+)?\s*EUR)\s+family rebate\)",
    re.IGNORECASE,
)
_LTF_LETTERHEAD = {
    "name": "Luxembourg Taekwondo Federation",
    "lines": ["3, Route d'Arlon", "L-8009 Strassen", "LUXEMBOURG"],
    "iban": "LU86 0019 7555 4777 2000",
    "bic": "BCEELULL",
    "email": "secretariat@luxembourgtaekwondo.lu",
    "website": "https://www.luxembourgtaekwondo.lu",
}

from .weasyprint_adapter import load_html, write_pdf


def license_product_label(name: str, year, fallback: str = "License") -> str:
    """Annual Standard 2026 is printed as Annual St 2026. Standard is always St."""
    word = fallback or "License"
    label = re.sub(r"\bstandard\b", "St", (name or word).strip(), flags=re.IGNORECASE)
    label = re.sub(r"\s+", " ", label).strip() or word
    year_text = str(year or "").strip()
    if year_text and year_text not in label.split():
        return f"{label} {year_text}"
    return label


def euro_amount(amount) -> str:
    value = Decimal(amount or 0).quantize(Decimal("0.01"))
    sign = "-" if value < 0 else ""
    return f"{sign}{abs(value):.2f}".replace(".", ",") + " €"


def _settlement(invoice: Invoice) -> dict:
    from clubs.communications import invoice_copy_for_club

    copy = invoice_copy_for_club(invoice.club)
    settled = invoice.status == Invoice.Status.PAID or (invoice.outstanding() <= 0 and invoice.total > 0)
    if settled:
        return {
            "settlement_label": copy["paid_label"],
            "settlement_amount": euro_amount(invoice.total),
            "show_amount_paid": True,
        }
    due = invoice.outstanding()
    if due <= 0:
        due = invoice.total
    return {
        "settlement_label": copy["due_label"],
        "settlement_amount": euro_amount(due),
        "show_amount_paid": False,
    }


def header_banks_for_invoice(invoice) -> list[dict]:
    """The one bank account for the invoice header. The default account, or the first by order."""
    from clubs.banking import normalize_iban
    from clubs.models import PaymentReception
    from clubs.payment_receptions import methods_for_invoice

    banks = [
        method
        for method in methods_for_invoice(invoice)
        if method.kind == PaymentReception.Kind.BANK_TRANSFER
    ]
    banks.sort(key=lambda method: (0 if method.is_default else 1, method.sort_order, method.id))
    prepared = []
    for method in banks[:1]:
        bank_name = str(method.bank_name or "").strip()
        bic = str(method.bic or "").strip()
        if bank_name and bic:
            title = f"{bank_name} - {bic}"
        else:
            title = bank_name or bic
        lines: list[str] = []
        if title:
            lines.append(title)
        iban = str(method.iban or "").strip()
        if iban:
            compact = normalize_iban(iban)
            lines.append(" ".join(compact[index : index + 4] for index in range(0, len(compact), 4)))
        if lines:
            prepared.append({"lines": lines})
    return prepared


def invoice_balance_due_text(invoice: Invoice) -> str:
    """Remainder after credit notes and payments, in the same format as the PDF total."""
    return euro_amount(invoice.outstanding())


def _short_date(value) -> str:
    from clubs.display_dates import format_display_date

    return format_display_date(value)


def _postal_locality(postal_code: str, locality: str) -> str:
    postal = (postal_code or "").strip()
    place = (locality or "").strip()
    if re.fullmatch(r"\d{4}", postal):
        postal = f"L-{postal}"
    return " ".join(part for part in (postal, place) if part)


def _club_lines(club) -> list[str]:
    if club is None:
        return []
    lines = [line for line in (getattr(club, "address_line1", ""), getattr(club, "address_line2", "")) if str(line or "").strip()]
    if not lines and getattr(club, "address", ""):
        lines.append(str(club.address).strip())
    postal = _postal_locality(
        getattr(club, "postal_code", ""),
        getattr(club, "locality", "") or getattr(club, "city", ""),
    )
    if postal:
        lines.append(postal)
    return lines


def _asset_file_uri(asset) -> str:
    if asset is None or not getattr(asset, "file", None):
        return ""
    try:
        path = Path(asset.file.path)
    except (NotImplementedError, ValueError, OSError):
        return ""
    if path.suffix.lower() == ".svg":
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return ""
        embedded = re.search(r'href="(data:image/png;base64,[^"]+)"', text)
        if embedded:
            return embedded.group(1)
    try:
        return path.resolve().as_uri()
    except (OSError, ValueError):
        return ""


def _selected_logo_uri(logos, preferred) -> str:
    chosen = None
    for usage in preferred:
        chosen = next((row for row in logos if row.usage_type == usage), None)
        if chosen:
            break
    if chosen is None and logos:
        chosen = logos[0]
    return _asset_file_uri(chosen)


def _club_logo_uri(club) -> str:
    if club is None:
        return ""
    from clubs.models import BrandingAsset

    logos = list(
        BrandingAsset.objects.filter(
            club=club,
            asset_type=BrandingAsset.AssetType.LOGO,
            is_selected=True,
        )
    )
    return _selected_logo_uri(
        logos,
        (
            BrandingAsset.UsageType.INVOICE,
            BrandingAsset.UsageType.PRINT,
            BrandingAsset.UsageType.GENERAL,
            BrandingAsset.UsageType.DIGITAL,
        ),
    )


def _bundled_logo_uri(filename: str) -> str:
    path = Path(__file__).resolve().parents[1] / "templates" / "finance" / filename
    if not path.is_file():
        return ""
    try:
        return path.resolve().as_uri()
    except (OSError, ValueError):
        return ""


def _invoice_sans_uris() -> dict[str, str]:
    """Arial-metric faces so club invoices match the model letterhead."""
    names = {
        "regular": "fonts/LiberationSans-Regular.ttf",
        "bold": "fonts/LiberationSans-Bold.ttf",
        "italic": "fonts/LiberationSans-Italic.ttf",
        "bold_italic": "fonts/LiberationSans-BoldItalic.ttf",
    }
    return {key: _bundled_logo_uri(filename) for key, filename in names.items()}


def _grouped_iban(value: str) -> str:
    compact = re.sub(r"\s+", "", value or "")
    return " ".join(compact[index : index + 4] for index in range(0, len(compact), 4))


def _federation_logo_uri() -> str:
    bundled = Path(__file__).resolve().parents[1] / "templates" / "finance" / "ltf-letterhead-logo.jpg"
    if bundled.is_file():
        return bundled.resolve().as_uri()
    from clubs.models import BrandingAsset

    logos = list(
        BrandingAsset.objects.filter(
            scope_type=BrandingAsset.ScopeType.FEDERATION,
            asset_type=BrandingAsset.AssetType.LOGO,
            is_selected=True,
        )
    )
    preferred = (
        BrandingAsset.UsageType.INVOICE,
        BrandingAsset.UsageType.PRINT,
        BrandingAsset.UsageType.GENERAL,
        BrandingAsset.UsageType.DIGITAL,
    )
    chosen = None
    for usage in preferred:
        chosen = next((row for row in logos if row.usage_type == usage), None)
        if chosen:
            break
    if chosen is None and logos:
        chosen = logos[0]
    if chosen is None or not chosen.file:
        return ""
    try:
        path = Path(chosen.file.path)
        if path.suffix.lower() == ".svg":
            text = path.read_text(encoding="utf-8", errors="ignore")
            embedded = re.search(r'href="(data:image/png;base64,[^"]+)"', text)
            if embedded:
                return embedded.group(1)
        return path.resolve().as_uri()
    except (NotImplementedError, ValueError, OSError):
        return ""


def _shown_line(value) -> str:
    text = str(value if value is not None else "").strip()
    if not text or text.casefold() == "none":
        return ""
    return text


def _issuer() -> dict:
    """Federation letterhead from the profile on LTF settings.

    Address lines, email, and website are included only when filled.
    A blank office keeps the previous address block so existing invoices
    do not lose it. A saved country is the last address line. The contact
    email from settings is printed when it is filled; otherwise the
    letterhead email is used. A blank website stays off the page.
    """
    from clubs.models import FederationProfile

    profile = FederationProfile.objects.order_by("id").first()
    lines: list[str] = []
    email = ""
    website = ""
    if profile is not None:
        lines = [
            line
            for line in (_shown_line(profile.address_line1), _shown_line(profile.address_line2))
            if line
        ]
        postal = _postal_locality(profile.postal_code, profile.locality)
        if postal:
            lines.append(postal)
        from clubs.iso3166 import country_name_en

        country = country_name_en(_shown_line(getattr(profile, "country", "")))
        if country:
            lines.append(country)
        elif lines and not any("luxembourg" in line.casefold() for line in lines):
            lines.append("LUXEMBOURG")
        email = _shown_line(getattr(profile, "email", "")) or _shown_line(_LTF_LETTERHEAD["email"])
        website = _shown_line(getattr(profile, "website", ""))
    iban = ""
    if profile is not None and _shown_line(profile.iban):
        iban = _grouped_iban(profile.iban)
    if profile is None:
        email = _LTF_LETTERHEAD["email"]
        website = _LTF_LETTERHEAD["website"]
    return {
        "name": (profile.name if profile is not None and _shown_line(profile.name) else _LTF_LETTERHEAD["name"]),
        "lines": lines or list(_LTF_LETTERHEAD["lines"]),
        "iban": iban or _LTF_LETTERHEAD["iban"],
        "bic": _LTF_LETTERHEAD["bic"],
        "email": email,
        "website": website,
        "logo_uri": _federation_logo_uri(),
    }


def _member_name(member) -> str:
    if member is None:
        return ""
    last = str(member.last_name or "").strip().upper()
    first = str(member.first_name or "").strip()
    return " ".join(part for part in (last, first) if part)


def club_pdf_header_html(club) -> str:
    """Club name, logo, and address for club documents.

    The same issuer block as a club invoice. Licence cards do not use this.
    """
    if club is None:
        return ""
    return render_to_string("clubs/club_pdf_header.html", {"issuer": _club_issuer(club)})


def _club_issuer(club) -> dict:
    lines = _club_lines(club)
    if lines and not any("luxembourg" in line.casefold() for line in lines):
        lines.append("LUXEMBOURG")
    return {
        "name": club.name if club is not None else "",
        "lines": lines,
        "iban": _grouped_iban(getattr(club, "iban", "") or ""),
        "email": str(getattr(club, "email", "") or "").strip(),
        "website": str(getattr(club, "website", "") or "").strip(),
        "logo_uri": _club_logo_uri(club),
    }


def _member_invoice_lines(member, language: str = "en") -> list[str]:
    if member is None:
        return []
    try:
        from clubmgmt.billing import _pdf_address_lines, invoice_address

        address = invoice_address(member) or {}
    except Exception:
        return []
    return _pdf_address_lines(address, language)


def _club_item_rows(items) -> list[dict]:
    rows = []
    for item in items:
        label = _ZERO_FAMILY_REBATE.sub("", invoice_item_label(item)).strip()
        size = ""
        if " · " in label:
            label, size = label.rsplit(" · ", 1)
            size = size.strip()
            label = _ZERO_FAMILY_REBATE.sub("", label).strip()
        rows.append(
            {
                "label": label,
                "size": size,
                "quantity": item.quantity,
                "unit_price": euro_amount(item.price_snapshot),
                "line_total": euro_amount(item.line_amount()),
            }
        )
    return rows


def _license_rows(items, *, license_fallback: str = "License") -> list[dict]:
    rows = []
    for item in items:
        license_row = item.license if item.license_id else None
        member = license_row.member if license_row is not None else None
        type_name = ""
        year = item.billing_year
        license_id = ""
        if license_row is not None:
            type_name = license_row.license_type.name if license_row.license_type_id else ""
            year = license_row.year or year
            if member is not None:
                license_id = str(member.ltf_licenseid or "").strip()
        rows.append(
            {
                "name": _member_name(member) or (item.description or ""),
                "license": license_product_label(
                    type_name or item.description or license_fallback,
                    year,
                    fallback=license_fallback,
                ),
                "license_id": license_id,
                "quantity": item.quantity,
                "unit_price": euro_amount(item.price_snapshot),
                "line_total": euro_amount(item.line_amount()),
                "sort_name": _member_name(member).casefold(),
            }
        )
    rows.sort(key=lambda row: row["sort_name"])
    return rows


def _is_ltf_license_invoice(invoice: Invoice) -> bool:
    from .document_categories import LICENSE, order_categories

    order = invoice.order
    if order.ledger != Order.Ledger.FEDERATION:
        return False
    return LICENSE in order_categories(order)


def _is_module_purchase_invoice(invoice: Invoice) -> bool:
    """Federation invoice for a module or bundle purchase, including a renewal."""
    from .document_categories import LICENSE, MODULE, order_categories

    order = invoice.order
    if order.ledger != Order.Ledger.FEDERATION:
        return False
    categories = order_categories(order)
    return LICENSE not in categories and MODULE in categories


def _is_federation_fee_invoice(invoice: Invoice) -> bool:
    """Federation invoice from fee billing: a module fee or another club fee, with no license lines."""
    from .document_categories import CLUB_FEE, LICENSE, MODULE, order_categories

    order = invoice.order
    if order.ledger != Order.Ledger.FEDERATION:
        return False
    categories = order_categories(order)
    return LICENSE not in categories and MODULE not in categories and CLUB_FEE in categories


def _module_rows(items) -> list[dict]:
    """One row per order line. A bundle stays one line."""
    rows = []
    for item in items:
        rows.append(
            {
                "label": invoice_item_label(item),
                "quantity": item.quantity,
                "unit_price": euro_amount(item.price_snapshot),
                "line_total": euro_amount(item.line_amount()),
            }
        )
    return rows


def invoice_item_label(item) -> str:
    if getattr(item, "active_member_count", None) is not None or getattr(item, "minimum_applied", False):
        description = (item.description or "").strip()
        if description:
            return description
    if item.license_id and item.license is not None:
        license_type = item.license.license_type
        name = license_type.name if license_type is not None else (item.description or "License")
        year = item.license.year
        return f"{name} {year}" if year else name
    description = (item.description or "").strip()
    year = item.billing_year
    if description:
        if year and str(year) not in description:
            return f"{description} {year}"
        return description
    fee_name = item.fee_type.name if item.fee_type_id else "Fee"
    return f"{fee_name} {year}" if year else fee_name


_FILENAME_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")


def archive_filename_part(value: str) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(character for character in text if not unicodedata.combining(character))
    text = text.replace("/", "-").replace("\\", "-")
    text = _FILENAME_UNSAFE.sub("-", text)
    text = re.sub(r"-{2,}", "-", text).strip(".-_")
    return text or "unknown"


def _archive_day(value) -> str:
    if value is None:
        return "undated"
    if hasattr(value, "tzinfo") and timezone.is_aware(value):
        value = timezone.localtime(value)
    if hasattr(value, "date") and not hasattr(value, "hour"):
        return value.isoformat()
    if hasattr(value, "date"):
        return value.date().isoformat()
    return "undated"


def invoice_parties(invoice: Invoice) -> tuple[str, str]:
    if invoice.order.ledger == Order.Ledger.FEDERATION:
        from clubs.models import load_federation_profile

        profile = load_federation_profile()
        issuer = str(profile.name or "").strip() or _LTF_LETTERHEAD["name"]
        recipient = invoice.club.name if invoice.club_id else ""
        return issuer, recipient
    issuer = invoice.club.name if invoice.club_id else ""
    recipient = str(getattr(invoice, "bill_to_name", "") or "").strip() or _member_name(invoice.member)
    return issuer, recipient


def invoice_download_filename(invoice: Invoice) -> str:
    issuer, recipient = invoice_parties(invoice)
    parts = [
        archive_filename_part(invoice.invoice_number or f"invoice-{invoice.pk}"),
        archive_filename_part(issuer),
        archive_filename_part(recipient),
        _archive_day(invoice.issued_at or invoice.created_at),
    ]
    if invoice.status == Invoice.Status.PAID:
        parts.append("paid")
    return "_".join(parts) + ".pdf"


def credit_note_download_filename(note) -> str:
    invoice = note.invoice
    issuer, recipient = invoice_parties(invoice)
    parts = [
        archive_filename_part(note.credit_number or f"credit-{note.pk}"),
        archive_filename_part(issuer),
        archive_filename_part(recipient),
        _archive_day(note.created_at),
    ]
    return "_".join(parts) + ".pdf"


def build_invoice_context(invoice: Invoice) -> dict:
    order = invoice.order
    items = order.items.select_related(
        "license", "license__license_type", "license__member", "fee_type"
    ).all()
    item_rows = []
    for item in items:
        item_rows.append(
            {
                "label": invoice_item_label(item),
                "quantity": item.quantity,
                "unit_price": item.price_snapshot,
                "line_total": item.line_amount(),
            }
        )
    from .payment_channels import invoice_payment_methods

    payment_methods = invoice_payment_methods(invoice)
    from clubs.document_copy import delivery_label as delivery_word
    from clubs.document_copy import invoice_labels, license_word, resolve_document_language

    doc_language = resolve_document_language(club=invoice.club)
    labels = invoice_labels(doc_language)
    bill_to = None
    delivery_label = ""
    if invoice.member_id:
        try:
            from clubmgmt.billing import _pdf_address_lines, invoice_address, invoice_emails

            address = invoice_address(invoice.member)
            emails = invoice_emails(invoice.member)
            bill_to = {
                "name": f"{invoice.member.first_name} {invoice.member.last_name}",
                "email": emails[0] if emails else (invoice.member.email or ""),
                "address_lines": _pdf_address_lines(address, doc_language),
            }
        except Exception:
            bill_to = {
                "name": f"{invoice.member.first_name} {invoice.member.last_name}",
                "email": invoice.member.email or "",
                "address_lines": [],
            }
        delivery_label = delivery_word(doc_language, invoice.delivery_method)
    license_invoice = _is_ltf_license_invoice(invoice)
    # Fee billing uses the same letterhead and item table as a module purchase.
    module_invoice = not license_invoice and (
        _is_module_purchase_invoice(invoice) or _is_federation_fee_invoice(invoice)
    )
    club_invoice = order.ledger == Order.Ledger.CLUB and not license_invoice and not module_invoice
    license_rows = _license_rows(items, license_fallback=license_word(doc_language)) if license_invoice else []
    module_rows = _module_rows(items) if module_invoice else []
    club_rows = _club_item_rows(items) if club_invoice else []
    order_delivered = order.status == Order.Status.PAID
    invoice_paid = invoice.status == Invoice.Status.PAID
    if license_invoice or module_invoice:
        issuer = _issuer()
        recipient_name = invoice.club.name if invoice.club_id else ""
        recipient_lines = _club_lines(invoice.club)
        total_qty = sum(row["quantity"] for row in (module_rows if module_invoice else license_rows))
    elif club_invoice:
        issuer = _club_issuer(invoice.club)
        recipient_name = str(getattr(invoice, "bill_to_name", "") or "").strip() or _member_name(invoice.member)
        if not recipient_name and bill_to:
            recipient_name = bill_to["name"]
        snapshot_address = str(getattr(invoice, "bill_to_address", "") or "").strip()
        if snapshot_address:
            recipient_lines = [line.strip() for line in snapshot_address.splitlines() if line.strip()]
        else:
            recipient_lines = _member_invoice_lines(invoice.member, doc_language)
        total_qty = sum(row["quantity"] for row in club_rows)
    else:
        issuer = _issuer()
        recipient_name = invoice.club.name if invoice.club_id else ""
        recipient_lines = []
        total_qty = 0
    if issuer is not None:
        issuer = {**issuer, "iban": "", "bic": ""}
    return {
        "invoice": invoice,
        "order": order,
        "club": invoice.club,
        "member": invoice.member,
        "bill_to": bill_to,
        "delivery_label": delivery_label,
        "items": item_rows,
        "payment_methods": payment_methods,
        "header_banks": header_banks_for_invoice(invoice),
        "credited_total": invoice.credited_total(),
        "outstanding": invoice.outstanding(),
        "license_invoice": license_invoice,
        "module_invoice": module_invoice,
        "club_invoice": club_invoice,
        "license_rows": license_rows,
        "module_rows": module_rows,
        "club_rows": club_rows,
        "issuer": issuer,
        "recipient_name": recipient_name,
        "recipient_lines": recipient_lines,
        "total_qty": total_qty,
        "total_amount": euro_amount(invoice.total),
        **_settlement(invoice),
        "issued_on": _short_date(invoice.issued_at),
        "paid_on": _short_date(invoice.paid_at),
        "ordered_on": _short_date(order.created_at),
        "fulfilled_on": _short_date(invoice.paid_at) if order_delivered else "",
        "invoice_status_label": invoice.get_status_display(),
        "order_status_label": "Delivered" if order_delivered else order.get_status_display(),
        "invoice_status_done": invoice_paid,
        "order_status_done": order_delivered,
        "pad_table": (len(license_rows) if license_invoice else len(club_rows)) <= 12,
        "labels": labels,
        "doc_lang": labels["doc_lang"],
        "footer_logos": {
            "world": _bundled_logo_uri("world-taekwondo.png"),
            "europe": _bundled_logo_uri("european-taekwondo.png"),
            "ltf": _bundled_logo_uri("ltf-letterhead-logo.jpg"),
        }
        if club_invoice
        else {},
        "invoice_fonts": _invoice_sans_uris() if club_invoice else {},
    }


def render_billing_print_pack_pdf(invoices: list, *, year: int, base_url: str) -> bytes | None:
    if load_html() is None:
        return None
    from pypdf import PdfWriter

    from clubs.document_copy import pack_labels, resolve_document_language

    pages = [build_invoice_context(invoice) for invoice in invoices]
    club = invoices[0].club if invoices else None
    cover_html = render_to_string(
        "finance/billing_print_pack.html",
        {
            "year": year,
            "pages": pages,
            "count": len(pages),
            "labels": pack_labels(resolve_document_language(club=club), year=year, count=len(pages)),
        },
    )
    writer = PdfWriter()
    cover_pdf = write_pdf(cover_html, base_url=base_url)
    if cover_pdf is None:
        return None
    writer.append(BytesIO(cover_pdf))
    for invoice in invoices:
        pdf = render_invoice_pdf(invoice, base_url=base_url)
        if pdf:
            writer.append(BytesIO(pdf))
    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def render_statement_pdf(context: dict, *, base_url: str) -> bytes | None:
    if load_html() is None:
        return None
    from clubs.document_copy import statement_labels

    payload = dict(context)
    club = payload.pop("club", None)
    if club is not None:
        payload["issuer"] = _club_issuer(club)
    payload.setdefault("labels", statement_labels("en"))
    html = render_to_string("finance/statement_pdf.html", payload)
    return write_pdf(html, base_url=base_url)


def render_credit_note_pdf(note, *, base_url: str) -> bytes | None:
    """One page for a credit note. The caller stores the bytes; this does not write a file."""
    if load_html() is None:
        return None
    invoice = note.invoice
    from clubs.document_copy import credit_note_labels, resolve_document_language

    language = resolve_document_language(club=invoice.club)
    ledger = invoice.order.ledger if invoice.order_id else Order.Ledger.FEDERATION
    issuer = _club_issuer(invoice.club) if ledger == Order.Ledger.CLUB else _issuer()
    address = str(getattr(invoice, "bill_to_address", "") or "")
    html = render_to_string(
        "finance/credit_note_pdf.html",
        {
            "note": note,
            "invoice": invoice,
            "issuer": issuer,
            "labels": credit_note_labels(language),
            "issued_on": _short_date(note.created_at),
            "bill_to_name": str(getattr(invoice, "bill_to_name", "") or "").strip(),
            "bill_to_email": str(getattr(invoice, "bill_to_email", "") or "").strip(),
            "bill_to_lines": [line.strip() for line in address.splitlines() if line.strip()],
            "amount": euro_amount(note.amount),
            "header_banks": header_banks_for_invoice(invoice),
        },
    )
    return write_pdf(html, base_url=base_url)


def render_invoice_pdf(invoice: Invoice, *, base_url: str) -> bytes | None:
    if load_html() is None:
        return None
    context = build_invoice_context(invoice)
    if context["license_invoice"] or context["module_invoice"]:
        template = "finance/ltf_license_invoice_pdf.html"
    elif context["club_invoice"]:
        template = "finance/club_member_invoice_pdf.html"
    else:
        template = "finance/invoice_pdf.html"
    html = render_to_string(template, context)
    return write_pdf(html, base_url=base_url)

