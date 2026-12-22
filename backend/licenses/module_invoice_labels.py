"""Invoice line labels for LTF modules and module bundles."""

from __future__ import annotations

from clubs.document_copy import (
    module_invoice_prefix_values,
    module_invoice_prefixes,
    resolve_document_language,
)


def club_document_language(club) -> str:
    return resolve_document_language(club=club)


def already_module_prefixed(description: str) -> bool:
    text = str(description or "").strip()
    prefixes = sorted(module_invoice_prefix_values(), key=len, reverse=True)
    return any(text == prefix or text.startswith(f"{prefix} - ") for prefix in prefixes)


def prefix_module_invoice_label(description: str, *, bundle: bool, language: str | None) -> str:
    text = str(description or "").strip()
    if not text or already_module_prefixed(text):
        return text
    module_prefix, bundle_prefix = module_invoice_prefixes(language)
    prefix = bundle_prefix if bundle else module_prefix
    return f"{prefix} - {text}"[:255]


def item_is_module_bundle(item) -> bool:
    return bool(getattr(item, "bundle_id", None))


def item_is_module_line(item) -> bool:
    if item_is_module_bundle(item):
        return True
    fee = getattr(item, "fee_type", None)
    return bool(fee is not None and str(getattr(fee, "module_id", "") or "").strip())
