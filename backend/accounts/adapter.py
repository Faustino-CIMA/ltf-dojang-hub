from urllib.parse import urlencode, urlsplit, urlunsplit

from allauth.account.adapter import DefaultAccountAdapter
from django.conf import settings


class CustomAccountAdapter(DefaultAccountAdapter):
    def is_open_for_signup(self, request):
        return False

    def post_login(self, request, user, **kwargs):
        # The API builds its own response. The headless JSON body needs a
        # session context we do not open for every confirm step.
        return None

    def get_email_confirmation_url(self, request, emailconfirmation):
        locale = self._get_locale(request)
        base_url = settings.FRONTEND_BASE_URL.rstrip("/")
        key = emailconfirmation.key
        path = f"/{locale}/verify-email"
        query = urlencode({"key": key, "locale": locale})
        return f"{base_url}{path}?{query}"

    def _get_locale(self, request):
        if request is None:
            return settings.FRONTEND_DEFAULT_LOCALE

        locale = getattr(request, "confirmation_locale", None)
        if not locale:
            locale = request.GET.get("locale")
        if not locale:
            locale = getattr(request, "LANGUAGE_CODE", None)

        return locale or settings.FRONTEND_DEFAULT_LOCALE

    def send_confirmation_mail(self, request, emailconfirmation, signup):
        from accounts.email_utils import send_resend_email
        from clubs.document_copy import resolve_document_language

        language = resolve_document_language(explicit=self._get_locale(request))
        activate_url = self.get_email_confirmation_url(request, emailconfirmation)
        from accounts.email_layout import catalog_subject, render_system_email

        subject = catalog_subject("confirm")
        html, text = render_system_email(
            language=language,
            federation=True,
            subject=subject,
            action_url=activate_url,
            security=True,
            kind="confirm",
            sensitive=True,
            replay={"template": "confirm", "values": {}},
        )
        send_resend_email(emailconfirmation.email_address.email, subject, html, text)
