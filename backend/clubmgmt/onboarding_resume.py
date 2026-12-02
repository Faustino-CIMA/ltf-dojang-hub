"""A short-lived cookie so the same device can continue one join link."""

import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from .onboarding_code import PROOF_HOURS
from .onboarding_invite import invite_state
from .onboarding_models import JoinDeviceSession, JoinEmailProof, JoinInvite

COOKIE = "ltf_join"
# The browser sends this word instead of the email proof after a refresh.
RESUME_PLACEHOLDER = "cookie"


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _cookie_path(token: str) -> str:
    return f"/api/club-management/onboarding/public/{token}/"


def link_expiry(token: str):
    invite = JoinInvite.objects.filter(token_hash=_digest(str(token or "").strip())).first()
    if invite is None:
        return None
    return invite.expires_at


def resume_expiry(link_expires, proof_expires):
    cap = timezone.now() + timedelta(hours=PROOF_HOURS)
    moment = min(cap, proof_expires)
    if link_expires is not None:
        moment = min(moment, link_expires)
    return moment


def limit_secret(request, raw: str) -> str:
    """Rate-limit a restored browser by its cookie, not by the shared placeholder."""
    body = str(raw or "").strip()
    cookie = str(request.COOKIES.get(COOKIE) or "").strip()
    if body and body != RESUME_PLACEHOLDER:
        return body
    return cookie or body


def attach_resume(response, join_token: str, proof_raw: str):
    proof = JoinEmailProof.objects.filter(token_hash=_digest(str(proof_raw or "").strip())).first()
    if proof is None:
        return response
    raw = secrets.token_urlsafe(32)
    expires = resume_expiry(link_expiry(join_token), proof.expires_at)
    JoinDeviceSession.objects.create(
        club=proof.club,
        proof=proof,
        token_hash=_digest(raw),
        link_hash=_digest(str(join_token or "").strip()),
        expires_at=expires,
    )
    seconds = max(1, int((expires - timezone.now()).total_seconds()))
    response.set_cookie(
        COOKIE,
        raw,
        max_age=seconds,
        httponly=True,
        secure=not settings.DEBUG,
        samesite="Lax",
        path=_cookie_path(str(join_token or "").strip()),
    )
    return response


def clear_resume_cookie(response, join_token: str):
    response.delete_cookie(COOKIE, path=_cookie_path(str(join_token or "").strip()), samesite="Lax")
    return response


def read_resume(request, token: str):
    raw = str(request.COOKIES.get(COOKIE) or "").strip()
    link = str(token or "").strip()
    if not raw or not link:
        return None
    row = (
        JoinDeviceSession.objects.select_related("proof", "club")
        .filter(token_hash=_digest(raw), link_hash=_digest(link))
        .first()
    )
    if row is None or row.expires_at <= timezone.now():
        return None
    proof = row.proof
    if proof.used_at or proof.expires_at <= timezone.now() or proof.club_id != row.club_id:
        return None
    kind, club = invite_state(link)
    if kind != "open" or club is None or club.id != row.club_id:
        return None
    return proof
