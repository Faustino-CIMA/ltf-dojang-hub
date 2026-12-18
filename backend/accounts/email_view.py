"""Signed public pages for system emails. The token is only the record id."""

from __future__ import annotations

from django.conf import settings
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.email_layout import prepare_email_values, render_system_email
from clubs.document_copy import DOCUMENT_LANGUAGES, document_language, email_parts, email_template_known

MAX_AGE_SECONDS = 30 * 24 * 60 * 60
_SECRET_KEYS = {"code", "url", "token", "reset_url", "invite_url", "otp", "action_url"}
_SIGNER = TimestampSigner(salt="email-web-view")

EXPIRED = {
    "en": "This email link has expired. Open the app and request a new message.",
    "fr": "Ce lien a expiré. Ouvrez l'application et demandez un nouveau message.",
    "de": "Dieser Link ist abgelaufen. Öffnen Sie die Anwendung und fordern Sie eine neue Nachricht an.",
    "lb": "Dëse Link ass ofgelaf. Maacht d'App op a frot eng nei Noriicht.",
}
INVALID = {
    "en": "This email link is not valid.",
    "fr": "Ce lien n'est pas valable.",
    "de": "Dieser Link ist ungültig.",
    "lb": "Dëse Link ass net gëlteg.",
}
REQUEST_NOTE = {
    "en": "The original link or code is not shown here. Request a new one in the app.",
    "fr": "Le lien ou le code d'origine n'est pas affiché ici. Demandez-en un nouveau dans l'application.",
    "de": "Der ursprüngliche Link oder Code wird hier nicht angezeigt. Fordern Sie in der Anwendung einen neuen an.",
    "lb": "De urspréngleche Link oder Code gëtt hei net gewisen. Frot en neien an der App.",
}
REQUEST_BUTTON = {
    "en": "Request a new link",
    "fr": "Demander un nouveau lien",
    "de": "Neuen Link anfordern",
    "lb": "Neie Link ufroen",
}


def sign_email_view(record_id: int) -> str:
    return _SIGNER.sign(str(record_id))


def unsign_email_view(token: str) -> int:
    raw = _SIGNER.unsign(str(token or ""), max_age=MAX_AGE_SECONDS)
    return int(raw)


def mail_page_url(language: str, token: str) -> str:
    origin = str(getattr(settings, "FRONTEND_BASE_URL", "") or "").rstrip("/")
    return f"{origin}/{document_language(language)}/mail/{token}"


def _safe_values(values: dict | None) -> dict:
    return {key: value for key, value in (values or {}).items() if key not in _SECRET_KEYS}


def remember_email(
    *,
    kind: str,
    language: str,
    club=None,
    federation: bool = False,
    sensitive: bool = False,
    payload: dict | None = None,
) -> list[dict]:
    from accounts.models import EmailMessageView

    stored = dict(payload or {})
    if sensitive:
        stored.pop("paragraphs", None)
        stored.pop("code", None)
        stored.pop("action_url", None)
        replay = dict(stored.get("replay") or {})
        replay["values"] = _safe_values(replay.get("values"))
        stored["replay"] = replay
    row = EmailMessageView.objects.create(
        kind=kind or "message",
        sensitive=sensitive,
        federation=federation or club is None,
        club=club if club is not None and getattr(club, "pk", None) else None,
        payload=stored,
    )
    token = sign_email_view(row.pk)
    current = document_language(language)
    return [
        {
            "label": code.upper(),
            "url": mail_page_url(code, token),
            "current": code == current,
        }
        for code in DOCUMENT_LANGUAGES
    ]


def _replacement_url(kind: str, language: str) -> str:
    origin = str(getattr(settings, "FRONTEND_BASE_URL", "") or "").rstrip("/")
    page = "forgot-password" if kind in {"reset", "access_reset", "access_setup", "welcome"} else "login"
    return f"{origin}/{document_language(language)}/{page}"


def render_email_view(token: str, language: str | None) -> dict:
    from accounts.models import EmailMessageView

    language = document_language(language)
    try:
        record_id = unsign_email_view(token)
    except SignatureExpired:
        return {"ok": False, "language": language, "subject": "", "html": "", "message": EXPIRED[language]}
    except (BadSignature, ValueError, TypeError):
        return {"ok": False, "language": language, "subject": "", "html": "", "message": INVALID[language]}
    row = EmailMessageView.objects.select_related("club").filter(pk=record_id).first()
    if row is None:
        return {"ok": False, "language": language, "subject": "", "html": "", "message": INVALID[language]}
    payload = row.payload if isinstance(row.payload, dict) else {}
    replay = payload.get("replay") if isinstance(payload.get("replay"), dict) else {}
    values = dict(replay.get("values") or {})
    if row.sensitive:
        for key in _SECRET_KEYS:
            values[key] = ""
    template = str(replay.get("template") or "")
    if not template and email_template_known(row.kind):
        template = row.kind
    values = prepare_email_values(language, values)
    omit = []
    if not str(values.get("reason") or "").strip():
        omit.append("reason")
    if not str(values.get("note") or "").strip():
        omit.append("note")
    parts = email_parts(template, language, omit=tuple(omit), **values) if template else {}
    copy = {"subject": parts.get("subject", ""), "greeting": parts.get("greeting", ""), "action": parts.get("action", "")} if parts else {}
    paragraphs = list(parts.get("paragraphs") or [])
    stored_paragraphs = [part for part in (payload.get("paragraphs") or []) if part]
    paragraphs = paragraphs or stored_paragraphs
    action_url = "" if row.sensitive else str(payload.get("action_url") or "")
    action_label = copy.get("action") or str(payload.get("action_label") or "")
    if row.sensitive:
        action_url = _replacement_url(row.kind, language)
        action_label = REQUEST_BUTTON[language]
        paragraphs = [REQUEST_NOTE[language], *paragraphs]
    invoice = payload.get("invoice") if not row.sensitive else None
    if not row.sensitive and payload.get("invoice_id") and not payload.get("credit_note_id"):
        from licenses.models import Invoice

        from accounts.email_layout import invoice_email_payload

        invoice_row = Invoice.objects.select_related("order", "club").filter(pk=payload["invoice_id"]).first()
        if invoice_row is not None:
            invoice = invoice_email_payload(
                invoice_row,
                language=language,
                amount=str(payload.get("amount") or ""),
                status_key=str(payload.get("status_key") or "open"),
            )
    if not row.sensitive and payload.get("credit_note_id"):
        from licenses.finance_mail import credit_note_context

        built = credit_note_context(int(payload["credit_note_id"]), language)
        if built:
            copy = {"subject": built["subject"], "greeting": built["greeting"]}
            paragraphs = built["paragraphs"]
            invoice = built["invoice"]
    elif not row.sensitive and payload.get("order_id"):
        from licenses.finance_mail import order_context

        built = order_context(int(payload["order_id"]), language)
        if built:
            copy = {"subject": built["subject"], "greeting": built["greeting"]}
            paragraphs = built["paragraphs"]
            action_label = built["action_label"]
            action_url = built["action_url"]
            invoice = built["invoice"]
    html, _text = render_system_email(
        language=language,
        club=row.club,
        federation=row.federation,
        subject=copy.get("subject") or str(payload.get("subject") or ""),
        greeting=copy.get("greeting") or str(payload.get("greeting") or ""),
        paragraphs=paragraphs,
        action_label=action_label,
        action_url=action_url,
        code="" if row.sensitive else str(payload.get("code") or ""),
        reminder=payload.get("reminder") if isinstance(payload.get("reminder"), dict) else None,
        invoice=invoice if isinstance(invoice, dict) else None,
        security=bool(payload.get("security") or row.sensitive),
        why=str(payload.get("why") or ("security" if row.sensitive else "federation")),
        publish=False,
        languages=_links_for_existing(row.pk, language),
    )
    return {"ok": True, "language": language, "subject": copy.get("subject") or str(payload.get("subject") or ""), "html": html, "message": ""}


def _links_for_existing(record_id: int, language: str) -> list[dict]:
    token = sign_email_view(record_id)
    current = document_language(language)
    return [
        {"label": code.upper(), "url": mail_page_url(code, token), "current": code == current}
        for code in DOCUMENT_LANGUAGES
    ]


class EmailWebView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]

    def get(self, request, token):
        language = request.query_params.get("lang") or "en"
        return Response(render_email_view(token, language))
