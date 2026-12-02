"""Short-lived signature hand-off. The application itself is not stored here."""

import base64
import secrets
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from licenses.fields import _get_fernets

from members.models import Member

from .onboarding_adult import _club_for_submit, resolve_proof, _required_signature
from .onboarding_resume import limit_secret
from .onboarding_code import (
    CODE_MINUTES,
    JoinCodeError,
    _digest,
    guard_handoff_cancel,
    guard_handoff_create,
    guard_handoff_done,
    guard_handoff_poll,
    guard_handoff_read,
)
from .onboarding_models import ClubRulesVersion, JoinSignatureHandoff

_RULES = {
    "en": "I accept the Règlement d'ordre intérieur du {club}, version {version}.",
    "fr": "J'accepte le Règlement d'ordre intérieur du {club}, version {version}.",
    "de": "Ich akzeptiere das Règlement d'ordre intérieur du {club}, Version {version}.",
    "lb": "Ech akzeptéieren de Règlement d'ordre intérieur du {club}, Versioun {version}.",
}


def rules_sentence(club_name: str, version: int, locale: str) -> str:
    template = _RULES.get(locale, _RULES["en"])
    return template.format(club=club_name, version=version)


def purge_expired_signature_handoffs(now=None) -> int:
    moment = now or timezone.now()
    rows = list(JoinSignatureHandoff.objects.filter(expires_at__lt=moment))
    for row in rows:
        row.delete_signature()
        row.delete()
    return len(rows)


def _require_keys() -> None:
    if not _get_fernets():
        from licenses.fields import MissingFernetKey

        raise MissingFernetKey()


def _open_row(token: str) -> JoinSignatureHandoff:
    digest = _digest(str(token or "").strip())
    if not digest or not str(token or "").strip():
        raise JoinCodeError("handoff_invalid", 404)
    row = (
        JoinSignatureHandoff.objects.select_related("club", "proof", "rules_version")
        .filter(token_hash=digest)
        .first()
    )
    if row is None:
        raise JoinCodeError("handoff_invalid", 404)
    return row


def _expire(row: JoinSignatureHandoff) -> JoinSignatureHandoff:
    if row.status == JoinSignatureHandoff.Status.OPEN and row.expires_at <= timezone.now():
        row.delete_signature()
        row.status = JoinSignatureHandoff.Status.EXPIRED
        row.save(update_fields=["signature_file", "status"])
    return row


def _cancel_open(row: JoinSignatureHandoff) -> None:
    row.delete_signature()
    row.status = JoinSignatureHandoff.Status.CANCELLED
    row.cancelled_at = timezone.now()
    row.save(update_fields=["signature_file", "status", "cancelled_at"])


def create_signature_handoff(request, join_token: str, proof_raw, first_name_raw) -> dict:
    guard_handoff_create(request, limit_secret(request, proof_raw))
    _require_keys()
    club = _club_for_submit(join_token)
    proof = resolve_proof(request, club, join_token, proof_raw)
    first_name = Member.normalize_first_name(first_name_raw)
    if not first_name:
        raise JoinCodeError("name_required", 400)
    rules = ClubRulesVersion.objects.filter(club=club, is_current=True).first()
    if rules is None:
        raise JoinCodeError("rules_missing", 400)
    purge_expired_signature_handoffs()
    now = timezone.now()
    with transaction.atomic():
        for older in JoinSignatureHandoff.objects.filter(proof=proof, status=JoinSignatureHandoff.Status.OPEN):
            _cancel_open(older)
        raw = secrets.token_urlsafe(32)
        row = JoinSignatureHandoff(
            club=club,
            proof=proof,
            token_hash=_digest(raw),
            first_name=first_name,
            rules_version=rules,
            expires_at=now + timedelta(minutes=CODE_MINUTES),
        )
        row.save()
    return {"token": raw, "expires_at": row.expires_at.isoformat()}


def read_signature_handoff(request, handoff_token: str, locale: str) -> dict:
    guard_handoff_read(request, str(handoff_token or ""))
    row = _expire(_open_row(handoff_token))
    if row.status == JoinSignatureHandoff.Status.EXPIRED:
        raise JoinCodeError("handoff_expired", 410)
    if row.status == JoinSignatureHandoff.Status.CANCELLED:
        raise JoinCodeError("handoff_cancelled", 410)
    return {
        "club_name": row.club.name,
        "first_name": row.first_name,
        "rules_sentence": rules_sentence(row.club.name, row.rules_version.version, locale),
        "expires_at": row.expires_at.isoformat(),
        "status": row.status,
    }


def submit_signature_handoff(request, handoff_token: str):
    guard_handoff_done(request, str(handoff_token or ""))
    _require_keys()
    row = _expire(_open_row(handoff_token))
    if row.status == JoinSignatureHandoff.Status.EXPIRED:
        raise JoinCodeError("handoff_expired", 410)
    if row.status == JoinSignatureHandoff.Status.CANCELLED:
        raise JoinCodeError("handoff_cancelled", 410)
    if row.status != JoinSignatureHandoff.Status.OPEN:
        raise JoinCodeError("handoff_used", 409)
    signature = _required_signature(request.FILES.get("signature"))
    row.store_signature(signature)
    row.status = JoinSignatureHandoff.Status.USED
    row.used_at = timezone.now()
    row.save(update_fields=["signature_file", "status", "used_at"])


def poll_signature_handoff(request, join_token: str, handoff_token: str, proof_raw) -> dict:
    guard_handoff_poll(request, str(handoff_token or ""))
    club = _club_for_submit(join_token)
    row = _expire(_open_row(handoff_token))
    try:
        proof = resolve_proof(request, club, join_token, proof_raw)
    except JoinCodeError as exc:
        raise JoinCodeError("handoff_invalid", 404) from exc
    if row.club_id != club.id or proof.id != row.proof_id:
        raise JoinCodeError("handoff_invalid", 404)
    if row.status == JoinSignatureHandoff.Status.EXPIRED:
        raise JoinCodeError("handoff_expired", 410)
    if row.status == JoinSignatureHandoff.Status.CANCELLED:
        raise JoinCodeError("handoff_cancelled", 410)
    if row.status == JoinSignatureHandoff.Status.OPEN:
        return {"status": "waiting"}
    if row.delivered_at is not None:
        return {"status": "delivered"}
    image = row.read_signature()
    row.delete_signature()
    row.delivered_at = timezone.now()
    row.save(update_fields=["signature_file", "delivered_at"])
    return {"status": "ready", "signature": base64.b64encode(image).decode("ascii")}


def cancel_signature_handoff(request, join_token: str, handoff_token: str, proof_raw) -> dict:
    guard_handoff_cancel(request, limit_secret(request, proof_raw))
    club = _club_for_submit(join_token)
    row = _expire(_open_row(handoff_token))
    try:
        proof = resolve_proof(request, club, join_token, proof_raw)
    except JoinCodeError as exc:
        raise JoinCodeError("handoff_invalid", 404) from exc
    if row.club_id != club.id or proof.id != row.proof_id:
        raise JoinCodeError("handoff_invalid", 404)
    if row.status == JoinSignatureHandoff.Status.CANCELLED:
        return {"status": "cancelled"}
    if row.status == JoinSignatureHandoff.Status.EXPIRED:
        raise JoinCodeError("handoff_expired", 410)
    _cancel_open(row)
    return {"status": "cancelled"}
