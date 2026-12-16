"""Which ways to pay an issuer shows on an invoice.

Bank transfer, Wero, Payconiq, and card are on by default. Turning one off
hides it on that issuer's invoices and pay screens. PayPal is only a way to
record a payment, not a channel printed on the invoice.
"""

from __future__ import annotations

BANK_TRANSFER = "bank_transfer"
WERO = "wero"
PAYCONIQ = "payconiq"
CARD = "card"

CHANNEL_FIELDS = {
    BANK_TRANSFER: "channel_bank_transfer",
    WERO: "channel_wero",
    PAYCONIQ: "channel_payconiq",
    CARD: "channel_card",
}


def issuer_for(invoice):
    from .models import Order

    if invoice.order.ledger == Order.Ledger.FEDERATION:
        from clubs.models import load_federation_profile

        return load_federation_profile()
    return invoice.club


def issuer_channels(invoice) -> dict[str, bool]:
    source = issuer_for(invoice)
    return {key: bool(getattr(source, field, True)) for key, field in CHANNEL_FIELDS.items()}
