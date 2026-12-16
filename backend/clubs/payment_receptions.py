"""Payment methods an issuer prints on invoices. No payment provider is called."""

from __future__ import annotations

from .models import PaymentReception


def owner_rows(*, club_id: int | None = None, federation: bool = False):
    if federation:
        return PaymentReception.objects.filter(federation=True)
    return PaymentReception.objects.filter(club_id=club_id)


def methods_for_invoice(invoice):
    from licenses.models import Order

    if invoice.order.ledger == Order.Ledger.FEDERATION:
        rows = owner_rows(federation=True)
    else:
        rows = owner_rows(club_id=invoice.club_id)
    return rows.filter(enabled=True, show_on_invoices=True).exclude(kind="payconiq").order_by("sort_order", "id")


def present(method: PaymentReception, reference: str = "") -> dict:
    from .banking import normalize_iban

    lines: list[str] = []
    if method.kind == PaymentReception.Kind.BANK_TRANSFER:
        if method.account_holder:
            lines.append(method.account_holder)
        if method.iban:
            compact = normalize_iban(method.iban)
            lines.append(" ".join(compact[index : index + 4] for index in range(0, len(compact), 4)))
        if method.bic:
            lines.append(method.bic)
        if method.bank_name:
            lines.append(method.bank_name)
    elif method.alias:
        lines.append(method.alias)
    if method.link:
        lines.append(method.link)
    if method.instructions:
        lines.append(method.instructions)
    if reference:
        lines.append(reference)
    grouped = ""
    if method.iban:
        compact = normalize_iban(method.iban)
        grouped = " ".join(compact[index : index + 4] for index in range(0, len(compact), 4))
    return {
        "id": method.id,
        "kind": method.kind,
        "name": method.name,
        "lines": lines,
        "link": method.link,
        "reference": reference,
        "account_holder": method.account_holder,
        "iban": grouped,
        "bic": method.bic,
        "bank_name": method.bank_name,
        "alias": method.alias,
        "instructions": method.instructions,
    }
