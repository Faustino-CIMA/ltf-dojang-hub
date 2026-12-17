"""Public logo URLs for system emails. Selected branding assets win; otherwise a safe fallback."""

from __future__ import annotations

from django.conf import settings

from clubs.models import BrandingAsset

_LOGO_PRIORITY = (
    BrandingAsset.UsageType.DIGITAL,
    BrandingAsset.UsageType.INVOICE,
    BrandingAsset.UsageType.GENERAL,
    BrandingAsset.UsageType.PRINT,
)


def public_origin() -> str:
    return str(getattr(settings, "FRONTEND_BASE_URL", "") or "").rstrip("/")


def absolute_url(path: str) -> str:
    origin = public_origin()
    if not path:
        return origin
    if path.startswith("http://") or path.startswith("https://"):
        return path
    return f"{origin}{path if path.startswith('/') else '/' + path}"


def _email_safe(logo: BrandingAsset | None) -> bool:
    name = str(getattr(getattr(logo, "file", None), "name", "") or "").lower()
    return bool(logo) and not name.endswith(".svg")


def _choose(logos: list[BrandingAsset]) -> BrandingAsset | None:
    by_usage = {logo.usage_type: logo for logo in logos}
    for usage in _LOGO_PRIORITY:
        if usage in by_usage:
            return by_usage[usage]
    return logos[0] if logos else None


def federation_logo() -> dict:
    logos = list(
        BrandingAsset.objects.filter(
            scope_type=BrandingAsset.ScopeType.FEDERATION,
            asset_type=BrandingAsset.AssetType.LOGO,
            is_selected=True,
        )
    )
    chosen = _choose(logos)
    if chosen is not None and _email_safe(chosen):
        return {
            "url": absolute_url(f"/api/federation-profile/logos/{chosen.id}/content/"),
            "alt": "Luxembourg Taekwondo Federation",
            "initials": "",
        }
    return {
        "url": absolute_url("/brand/ltf-logo-transparent.png"),
        "alt": "Luxembourg Taekwondo Federation",
        "initials": "",
    }


def club_initials(name: str) -> str:
    parts = [part for part in str(name or "").replace("-", " ").split() if part]
    letters = "".join(part[0] for part in parts[:2])
    return (letters or "C").upper()


def club_logo(club) -> dict:
    name = str(getattr(club, "name", "") or "").strip() or "Club"
    logos = list(
        BrandingAsset.objects.filter(
            club_id=getattr(club, "id", None),
            asset_type=BrandingAsset.AssetType.LOGO,
            is_selected=True,
        )
    )
    chosen = _choose(logos)
    if chosen is not None and _email_safe(chosen) and getattr(club, "id", None):
        return {
            "url": absolute_url(f"/api/clubs/{club.id}/logos/{chosen.id}/content/"),
            "alt": name,
            "initials": "",
        }
    return {"url": "", "alt": name, "initials": club_initials(name)}
