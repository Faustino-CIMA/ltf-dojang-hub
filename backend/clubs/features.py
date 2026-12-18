"""Feature switches. Turning one off hides it and blocks its API. Records stay."""

from __future__ import annotations

from rest_framework.exceptions import PermissionDenied

FEDERATION_FEATURES = {
    "national_team": True,
    "ltf_data_import": True,
    "allow_clubs_print_license_cards": False,
}

CLUB_FEATURES = {
    "data": True,
    "training": True,
    "promotion": True,
    "shop": True,
    "families": True,
    "documents": True,
    "subsidies": True,
    "medico": True,
    "teams": True,
    "calendar": True,
}

FEATURE_OFF = "This feature is turned off."

# Longest prefix first. Public enrolment is checked once the club is known.
CLUB_FEATURE_PREFIXES = (
    ("/api/club-management/training/promotion/", "promotion"),
    ("/api/club-management/training/", "training"),
    ("/api/club-management/shop/", "shop"),
    ("/api/club-management/subsidies/", "subsidies"),
    ("/api/club-management/teams/", "teams"),
    ("/api/club-management/families/", "families"),
    ("/api/club-management/medico-reminders/", "medico"),
    ("/api/club-management/medico-list/", "medico"),
    ("/api/club-management/onboarding/", "documents"),
    ("/api/club-data/", "data"),
)


def default_federation_features() -> dict:
    return dict(FEDERATION_FEATURES)


def default_club_features() -> dict:
    return dict(CLUB_FEATURES)


def merge_features(stored, defaults: dict) -> dict:
    merged = dict(defaults)
    if isinstance(stored, dict):
        for key in defaults:
            if key in stored:
                merged[key] = bool(stored[key])
    return merged


def federation_features(profile=None) -> dict:
    if profile is None:
        from clubs.models import FederationProfile

        profile = FederationProfile.objects.filter(pk=1).only("features").first()
    if profile is None:
        return dict(FEDERATION_FEATURES)
    return merge_features(getattr(profile, "features", None), FEDERATION_FEATURES)


def club_features(club) -> dict:
    return merge_features(getattr(club, "features", None), CLUB_FEATURES)


def clean_feature_patch(value, defaults: dict, current: dict) -> dict:
    if not isinstance(value, dict):
        raise ValueError("features")
    unknown = set(value) - set(defaults)
    if unknown:
        raise ValueError("unknown")
    merged = dict(current)
    for key, flag in value.items():
        if not isinstance(flag, bool):
            raise ValueError("bool")
        merged[key] = flag
    return merged


def feature_enabled(stored, defaults: dict, key: str) -> bool:
    return merge_features(stored, defaults).get(key, defaults[key])


def clubs_may_print_cards() -> bool:
    return federation_features()["allow_clubs_print_license_cards"]


def require_federation_feature(key: str) -> None:
    if not federation_features()[key]:
        raise PermissionDenied(detail=FEATURE_OFF)


def require_club_feature(club, key: str) -> None:
    if club is None or key not in CLUB_FEATURES:
        return
    if not club_features(club)[key]:
        raise PermissionDenied(detail=FEATURE_OFF)


def _request_club_id(request) -> int | None:
    header = str(request.META.get("HTTP_X_DESK") or "")
    if header.startswith("club_admin:") or header.startswith("coach:"):
        raw = header.split(":", 1)[1]
        if raw.isdigit():
            return int(raw)
    params = getattr(request, "query_params", None)
    if params is None:
        params = request.GET
    for key in ("club", "club_id"):
        raw = params.get(key)
        if raw and str(raw).isdigit():
            return int(raw)
    return None


def _ltf_actor(request) -> bool:
    user = getattr(request, "user", None)
    if user is not None and getattr(user, "is_authenticated", False):
        if getattr(user, "role", None) in {"ltf_admin", "ltf_finance"}:
            return True
    header = str(request.META.get("HTTP_X_DESK") or "")
    return header in {"ltf_admin", "ltf_finance"}


def block_if_feature_off(request) -> None:
    """Raise after the API has authenticated the person. Records are left in place."""
    user = getattr(request, "user", None)
    if user is None or not getattr(user, "is_authenticated", False):
        return
    path = request.path or ""
    flags = federation_features()
    if path.startswith("/api/national-team/") and not flags["national_team"]:
        raise PermissionDenied(detail=FEATURE_OFF)
    if path.startswith("/api/imports/clubs/") or path.startswith("/api/imports/members/"):
        if not flags["ltf_data_import"]:
            raise PermissionDenied(detail=FEATURE_OFF)
    if path.startswith("/api/print-jobs/") and not _ltf_actor(request) and not flags["allow_clubs_print_license_cards"]:
        raise PermissionDenied(detail=FEATURE_OFF)
    params = getattr(request, "query_params", None) or request.GET
    if path.startswith("/api/events/") and params.get("scope") != "federation":
        club_id = _request_club_id(request)
        if club_id is not None:
            require_club_feature(_club(club_id), "calendar")
    for prefix, key in CLUB_FEATURE_PREFIXES:
        if not path.startswith(prefix):
            continue
        if "/onboarding/public/" in path:
            return
        club_id = _request_club_id(request)
        if club_id is not None:
            require_club_feature(_club(club_id), key)
        return


def _club(club_id: int):
    from clubs.models import Club

    return Club.objects.filter(pk=club_id).only("features").first()


def install_feature_gate() -> None:
    from rest_framework.views import APIView

    if getattr(APIView, "_feature_gate", False):
        return
    original = APIView.initial

    def initial(self, request, *args, **kwargs):
        original(self, request, *args, **kwargs)
        block_if_feature_off(request)

    APIView.initial = initial
    APIView._feature_gate = True
