"""Item categories shared by invoices, orders, and PDFs."""

from __future__ import annotations

from django.core.exceptions import ObjectDoesNotExist
from django.db.models import Prefetch

LICENSE = "license"
MODULE = "module"
CLUB_FEE = "club_fee"
MEMBERSHIP_FEE = "membership_fee"
LICENSE_FEE = "license_fee"

_FEDERATION = "federation"
_CLUB = "club"


def order_items_prefetch(lookup: str = "items") -> Prefetch:
    from .models import OrderItem

    return Prefetch(
        lookup,
        queryset=OrderItem.objects.prefetch_related(
            "module_purchase",
            "renewal_purchases",
            "credit_note_line__credit_note",
        ),
    )


def _is_module(item) -> bool:
    if getattr(item, "is_module", False):
        return True
    if not hasattr(item, "module_purchase"):
        return False
    try:
        purchase = item.module_purchase
    except ObjectDoesNotExist:
        purchase = None
    if purchase is not None:
        return True
    renewals = getattr(item, "renewal_purchases", None)
    if renewals is None:
        return False
    if hasattr(renewals, "all"):
        return bool(list(renewals.all()))
    return bool(renewals)


def categories_for_items(ledger: str, items) -> list[str]:
    """Stable codes, in display order. A mixed order keeps every code that applies."""
    found: list[str] = []

    def add(code: str) -> None:
        if code not in found:
            found.append(code)

    if ledger == _FEDERATION:
        if any(getattr(item, "license_id", None) for item in items):
            add(LICENSE)
        if any(_is_module(item) for item in items):
            add(MODULE)
        if any(getattr(item, "fee_type_id", None) and not _is_module(item) for item in items):
            add(CLUB_FEE)
        return found
    if ledger == _CLUB:
        if any(getattr(item, "is_license_fee", False) for item in items):
            add(LICENSE_FEE)
        if any(
            getattr(item, "fee_type_id", None) and not getattr(item, "is_license_fee", False) for item in items
        ):
            add(MEMBERSHIP_FEE)
    return found


def order_categories(order) -> list[str]:
    cached = getattr(order, "_document_categories", None)
    if cached is not None:
        return list(cached)
    found = categories_for_items(order.ledger, list(order.items.all()))
    order._document_categories = found
    return list(found)
