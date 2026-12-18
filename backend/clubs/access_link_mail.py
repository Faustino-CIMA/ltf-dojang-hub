"""Translated club-admin setup and reset mails."""

from accounts.email_utils import send_resend_email
from clubs.document_copy import document_language

SETUP_SUBJECTS = {
    "en": "Set your LTF Dojang Hub password",
    "fr": "Choisissez votre mot de passe LTF Dojang Hub",
    "de": "Legen Sie Ihr LTF-Dojang-Hub-Passwort fest",
    "lb": "Setzt Äert LTF Dojang Hub Passwuert",
}

RESET_SUBJECTS = {
    "en": "Reset your LTF Dojang Hub password",
    "fr": "Réinitialisez votre mot de passe LTF Dojang Hub",
    "de": "Setzen Sie Ihr LTF-Dojang-Hub-Passwort zurück",
    "lb": "Setzt Äert LTF Dojang Hub Passwuert zréck",
}


def _render(kind: str, locale: str, context: dict) -> tuple[str, str, str]:
    from accounts.email_layout import catalog_subject, render_system_email

    template = "access_setup" if kind == "setup" else "access_reset"
    values = {
        "name": context.get("name", ""),
        "username": context.get("username", ""),
        "clubs": context.get("clubs", ""),
        "expires": context.get("expires", ""),
    }
    subject = catalog_subject(template, **values)
    html, text = render_system_email(
        language=document_language(locale),
        federation=True,
        subject=subject,
        action_url=context.get("url", ""),
        security=True,
        kind=template,
        sensitive=True,
        replay={"template": template, "values": values},
    )
    return subject, html, text


def send_access_email(user, *, kind: str, url: str, locale: str, clubs: str, expires: str):
    name = f"{user.first_name} {user.last_name}".strip() or user.username
    context = {
        "name": name,
        "username": user.username or "",
        "clubs": clubs or "—",
        "url": url,
        "expires": expires,
    }
    subject, html, text = _render(kind, locale, context)
    return send_resend_email(user.email, subject, html, text)
