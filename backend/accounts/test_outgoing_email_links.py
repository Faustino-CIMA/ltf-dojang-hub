"""Outgoing mail stacks LB, EN, DE, and FR, and keeps Proton-safe images."""

import re
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image

from accounts.email_brand import federation_logo
from accounts.email_layout import STACK_LANGUAGES, render_system_email
from accounts.email_view import render_email_view, sign_email_view
from accounts.models import EmailMessageView
from clubs.document_copy import DOCUMENT_LANGUAGES, _EMAILS
from clubs.models import BrandingAsset, FederationProfile

SETTINGS = {"FRONTEND_BASE_URL": "https://hub.example.test"}
_IMG = re.compile(r"<img\b[^>]*\ssrc=\"([^\"]+)\"", re.IGNORECASE)
_MAIL_LINK = re.compile(r"https://hub\.example\.test/(en|fr|de|lb)/mail/([^\"\s]+)")
_VALUES = {
    "name": "KELLER Lea",
    "username": "lea",
    "club": "Example Dojang",
    "reason": "Too dark",
    "fee": "10.00",
}


def _png() -> SimpleUploadedFile:
    buffer = BytesIO()
    Image.new("RGB", (8, 8), color=(30, 60, 120)).save(buffer, format="PNG")
    return SimpleUploadedFile("mark.png", buffer.getvalue(), content_type="image/png")


def _assert_safe_images(html: str) -> None:
    for src in _IMG.findall(html):
        lowered = src.lower()
        assert not lowered.startswith("data:"), src
        assert not lowered.startswith("cid:"), src
        assert ".svg" not in lowered, src
        assert lowered.startswith("https://"), src


def _assert_language_links(html: str) -> str:
    found = {language: token for language, token in _MAIL_LINK.findall(html)}
    assert set(found) == set(DOCUMENT_LANGUAGES), found
    tokens = set(found.values())
    assert len(tokens) == 1, found
    return next(iter(tokens))


def _assert_stack(html: str, text: str) -> None:
    positions = [html.index(f'id="{code}"') for code in STACK_LANGUAGES]
    assert positions == sorted(positions), html
    for code in STACK_LANGUAGES:
        assert f'<a name="{code}" id="{code}"></a>' in html
        assert f'href="#{code}"' in html
    assert html.index("<strong>LB</strong>") < html.index('href="#en"')
    text_positions = [text.index(f"\n{code.upper()}\n") if f"\n{code.upper()}\n" in text else text.index(code.upper()) for code in STACK_LANGUAGES]
    assert text_positions == sorted(text_positions), text
    _assert_safe_images(html)


@override_settings(**SETTINGS)
class OutgoingEmailLinkTests(TestCase):
    def test_every_catalog_email_links_all_four_languages_and_keeps_safe_images(self):
        self.assertGreaterEqual(len(_EMAILS), 9)
        for template in sorted(_EMAILS):
            html, text = render_system_email(
                language="en",
                federation=True,
                subject="Sent",
                paragraphs=["Hello"],
                action_url="https://hub.example.test/en/reset-password?token=live",
                code="482913" if template in {"reset", "confirm", "mfa", "join_code"} else "",
                kind=template,
                sensitive=template in {"reset", "confirm", "member_invite", "minor_invite", "welcome", "mfa", "invite", "join_code", "access_setup", "access_reset"},
                replay={"template": template, "values": _VALUES},
            )
            _assert_stack(html, text)
            if template in {"reset", "confirm", "mfa", "join_code"}:
                self.assertEqual(html.count("482913"), 4)
            self.assertIn("https://hub.example.test/lb/reset-password?token=live", html)
            self.assertIn("https://hub.example.test/fr/reset-password?token=live", html)
            token = sign_email_view(EmailMessageView.objects.latest("id").pk)
            subjects = set()
            for language in DOCUMENT_LANGUAGES:
                viewed = render_email_view(token, language)
                self.assertTrue(viewed["ok"], (template, language, viewed["message"]))
                self.assertEqual(viewed["language"], language)
                self.assertTrue(viewed["subject"])
                _assert_safe_images(viewed["html"])
                _assert_language_links(viewed["html"])
                subjects.add(viewed["subject"])
            self.assertGreater(len(subjects), 1, template)

    def test_a_notice_without_a_catalog_template_still_has_four_links(self):
        sections = [
            {"language": code, "subject": f"Notice {code}", "paragraphs": [f"Body {code}"]}
            for code in STACK_LANGUAGES
        ]
        html, text = render_system_email(
            language="fr",
            federation=True,
            subject="Notice lb",
            kind="module_renewal",
            sections=sections,
        )
        _assert_stack(html, text)
        token = sign_email_view(EmailMessageView.objects.latest("id").pk)
        for language in DOCUMENT_LANGUAGES:
            viewed = render_email_view(token, language)
            self.assertTrue(viewed["ok"])
            self.assertEqual(viewed["language"], language)
            _assert_safe_images(viewed["html"])

    def test_an_svg_logo_is_not_used_and_a_png_logo_is_served_without_a_redirect(self):
        profile = FederationProfile.objects.create(name="Luxembourg Taekwondo Federation")
        svg = BrandingAsset.objects.create(
            scope_type=BrandingAsset.ScopeType.FEDERATION,
            federation_profile=profile,
            asset_type=BrandingAsset.AssetType.LOGO,
            usage_type=BrandingAsset.UsageType.DIGITAL,
            is_selected=True,
            file=SimpleUploadedFile("mark.svg", b"<svg xmlns='http://www.w3.org/2000/svg'/>", content_type="image/svg+xml"),
        )
        skipped = federation_logo()
        self.assertIn("/brand/ltf-logo-transparent.png", skipped["url"])
        self.assertNotIn(".svg", skipped["url"])
        svg.file.delete(save=False)
        svg.delete()
        png = BrandingAsset.objects.create(
            scope_type=BrandingAsset.ScopeType.FEDERATION,
            federation_profile=profile,
            asset_type=BrandingAsset.AssetType.LOGO,
            usage_type=BrandingAsset.UsageType.DIGITAL,
            is_selected=True,
            file=_png(),
        )
        chosen = federation_logo()
        self.assertTrue(chosen["url"].startswith("https://hub.example.test/api/federation-profile/logos/"))
        self.assertTrue(chosen["url"].endswith("/content/"))
        response = self.client.get(f"/api/federation-profile/logos/{png.id}/content/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertNotIn("location", {key.lower() for key in response.headers})
