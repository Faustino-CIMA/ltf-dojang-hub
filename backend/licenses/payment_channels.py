"""Invoice-facing view of an issuer's payment methods."""

from __future__ import annotations


def invoice_payment_methods(invoice) -> list[dict]:
    from clubs.payment_receptions import methods_for_invoice, present

    reference = str(getattr(invoice, "invoice_number", "") or "")
    return [present(method, reference) for method in methods_for_invoice(invoice)]
