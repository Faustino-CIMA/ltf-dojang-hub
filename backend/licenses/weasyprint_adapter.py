"""The only module that imports WeasyPrint.

Callers pass HTML and get PDF bytes. They do not construct WeasyPrint's HTML
class, so a change in that constructor is fixed here.
"""

from __future__ import annotations

_MISSING = object()
_html = _MISSING


def clear_engine_cache() -> None:
    global _html
    _html = _MISSING


def load_html():
    """Return WeasyPrint's HTML class, or None when it cannot be imported."""
    global _html
    if _html is not _MISSING:
        return _html
    try:
        from weasyprint import HTML
    except Exception:
        HTML = None
    _html = HTML
    return _html


def _html_document(html: str, *, base_url: str | None = _MISSING):
    engine = load_html()
    if engine is None:
        return None
    if base_url is _MISSING:
        return engine(string=html)
    return engine(string=html, base_url=base_url)


def write_pdf(html: str, *, base_url: str | None = _MISSING) -> bytes | None:
    """Render HTML. None means WeasyPrint is not available.

    Omit base_url to match a call that does not pass one. Pass base_url=None
    when the caller used to pass that explicitly.
    """
    document = _html_document(html, base_url=base_url)
    if document is None:
        return None
    return document.write_pdf()


def render_document(html: str, *, base_url: str | None = _MISSING):
    """Lay out HTML and return WeasyPrint's document, or None if it is missing."""
    document = _html_document(html, base_url=base_url)
    if document is None:
        return None
    return document.render()


def write_document_pdf(document) -> bytes:
    """Write a document already laid out by render_document."""
    return document.write_pdf()


def document_page_count(document) -> int:
    return len(document.pages)


def anchor_box(document, name: str) -> tuple[int, float, float, float, float] | None:
    """Return (page_index, x1, y1, x2, y2) for a named anchor.

    Coordinates are CSS pixels from the top-left of that page. The last page
    that contains the anchor wins, so a marker at the end of the invoice is
    measured on the page where the totals finished.
    """
    found = None
    for index, page in enumerate(document.pages):
        raw = page.anchors.get(name)
        if not raw:
            continue
        if len(raw) == 2:
            x, y = raw
            found = (index, float(x), float(y), float(x), float(y))
        else:
            x1, y1, x2, y2 = raw[:4]
            found = (index, float(x1), float(y1), float(x2), float(y2))
    return found


def page_height_px(document, page_index: int = -1) -> float:
    return float(document.pages[page_index].height)
