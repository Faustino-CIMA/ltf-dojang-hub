"""One-time join invites. The plain token is returned once, or emailed, then only the hash remains."""

import hashlib
import secrets
from datetime import timedelta

from django.utils import timezone

from accounts.email_utils import send_resend_email

from .onboarding_code import JoinCodeError, join_url
from .onboarding_models import ClubOnboardingSettings, JoinEmailProof, JoinInvite

INVITE_DAYS = 7

_MAIL = {
    "en": (
        "Your link to join {club}",
        "Open this link to join {club}: {url}. It stays open until you send the form, or until {when}. If you did not expect it, ignore this message.",
    ),
    "fr": (
        "Votre lien pour rejoindre {club}",
        "Ouvrez ce lien pour rejoindre {club} : {url}. Il reste ouvert jusqu'à l'envoi du formulaire, ou jusqu'au {when}. Si vous ne l'attendiez pas, ignorez ce message.",
    ),
    "de": (
        "Ihr Link für den Beitritt zu {club}",
        "Öffnen Sie diesen Link, um {club} beizutreten: {url}. Er bleibt offen, bis Sie das Formular senden, oder bis {when}. Wenn Sie ihn nicht erwartet haben, ignorieren Sie diese Nachricht.",
    ),
    "lb": (
        "Äre Link fir bei {club} derbäizekommen",
        "Maacht dëse Link op fir bei {club} derbäizekommen: {url}. E bleift op, bis Dir de Formulaire schéckt, oder bis {when}. Wann Dir en net erwaart hutt, ignoréiert dëse Message.",
    ),
}


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _when(moment) -> str:
    local = timezone.localtime(moment)
    return local.strftime("%d.%m.%Y %H:%M")


def issue_invite(club, actor, email: str, locale: str) -> dict:
    settings = ClubOnboardingSettings.objects.filter(club=club).first()
    if settings is None or not settings.invites_enabled:
        raise JoinCodeError("invite_off", 400)
    address = str(email or "").strip().lower()
    now = timezone.now()
    expires = now + timedelta(days=INVITE_DAYS)
    if address:
        from django.core.exceptions import ValidationError as DjangoValidationError
        from django.core.validators import validate_email

        try:
            validate_email(address)
        except DjangoValidationError as exc:
            raise JoinCodeError("email_invalid", 400) from exc
        JoinInvite.objects.filter(club=club, email__iexact=address, used_at__isnull=True, revoked_at__isnull=True).update(
            revoked_at=now
        )
    raw = secrets.token_urlsafe(32)
    JoinInvite.objects.create(
        club=club,
        token_hash=_digest(raw),
        email=address,
        expires_at=expires,
        created_by=actor if getattr(actor, "is_authenticated", False) else None,
    )
    url = join_url(raw, locale)
    if not address:
        return {"detail": "invite_copied", "url": url, "expires_at": expires.isoformat()}
    from accounts.email_layout import render_system_email

    subject, body = _MAIL.get(locale, _MAIL["en"])
    text = body.format(club=club.name, url=url, when=_when(expires))
    html, _plain = render_system_email(
        language=locale,
        club=club,
        subject=subject.format(club=club.name),
        paragraphs=[text],
        action_label=subject.format(club=club.name),
        action_url=url,
        why="club",
        kind="invite",
        sensitive=True,
        replay={"template": "", "values": {"club": club.name}},
    )
    ok, _error = send_resend_email(address, subject.format(club=club.name), html, text)
    if not ok:
        JoinInvite.objects.filter(token_hash=_digest(raw)).update(revoked_at=timezone.now())
        raise JoinCodeError("email_failed", 502)
    return {"detail": "invite_sent", "expires_at": expires.isoformat()}


def invite_state(token: str):
    """Return (code, club or None). code is open, not_found, invite_used, invite_expired, or invite_revoked."""
    raw = str(token or "").strip()
    if not raw:
        return "not_found", None
    linked = (
        ClubOnboardingSettings.objects.select_related("club")
        .filter(link_token=raw, public_link_enabled=True, club__is_active=True)
        .first()
    )
    if linked is not None:
        club = linked.club
        club._onboarding_settings = linked
        club._join_access = "link"
        club._join_email = ""
        club._join_invite = None
        return "open", club
    invite = JoinInvite.objects.select_related("club").filter(token_hash=_digest(raw)).first()
    if invite is None or not invite.club.is_active:
        return "not_found", None
    if invite.revoked_at:
        return "invite_revoked", None
    if invite.used_at:
        return "invite_used", None
    if invite.expires_at <= timezone.now():
        return "invite_expired", None
    settings = ClubOnboardingSettings.objects.filter(club=invite.club).first()
    if settings is None:
        return "not_found", None
    club = invite.club
    club._onboarding_settings = settings
    club._join_access = "invite"
    club._join_email = invite.email
    club._join_invite = invite
    return "open", club


def confirm_invite(invite: JoinInvite) -> str:
    """Prove the invited address. The link stays open until the form is sent."""
    now = timezone.now()
    raw = secrets.token_urlsafe(32)
    JoinEmailProof.objects.create(
        club=invite.club,
        email=invite.email,
        token_hash=_digest(raw),
        expires_at=now + timedelta(hours=12),
    )
    return raw


def close_invite_token(token: str) -> None:
    invite = JoinInvite.objects.filter(token_hash=_digest(str(token or "").strip())).first()
    if invite is None or invite.revoked_at or invite.expires_at <= timezone.now():
        return
    mark_invite_used(invite)


def mark_invite_used(invite: JoinInvite) -> None:
    if invite.used_at:
        return
    invite.used_at = timezone.now()
    invite.save(update_fields=["used_at"])
