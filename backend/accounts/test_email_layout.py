"""Branded system emails. Fake club Example Dojang, no real people."""

import re

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from accounts.email_brand import club_initials, club_logo, federation_logo
from accounts.email_layout import STACK_LANGUAGES, invoice_email_payload, mfa_copy, render_system_email
from accounts.email_view import render_email_view, sign_email_view
from accounts.models import EmailMessageView, User
from clubs.models import BrandingAsset, Club, load_federation_profile


def _sections(paragraphs, *, subject="Hello", action_url="", action_label="", invoice=None):
    return [
        {
            "language": code,
            "subject": subject,
            "paragraphs": paragraphs,
            "action_label": action_label,
            "action_url": action_url,
            "invoice": invoice,
        }
        for code in STACK_LANGUAGES
    ]


_IMG_TAG = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
_HTML_DIM = re.compile(r'\b(width|height)="(\d+)"', re.IGNORECASE)
_STYLE_PX = re.compile(r"(?<!max-)\b(width|height)\s*:\s*(\d+)px", re.IGNORECASE)


def _assert_logo_keeps_aspect_ratio(test: TestCase, html: str, *, expect_mark: bool) -> None:
    tags = _IMG_TAG.findall(html)
    test.assertTrue(tags, html)
    heights = set()
    for tag in tags:
        attrs = dict(_HTML_DIM.findall(tag))
        style_dims = dict(_STYLE_PX.findall(tag))
        test.assertNotIn("width", attrs, tag)
        test.assertNotEqual(attrs.get("width"), attrs.get("height"), tag)
        test.assertFalse(
            "width" in style_dims and "height" in style_dims and style_dims["width"] == style_dims["height"],
            tag,
        )
        test.assertIn("width:auto", tag.replace(" ", ""), tag)
        test.assertRegex(tag, r"max-height:\s*\d+px")
        test.assertRegex(tag, r"max-width:\s*\d+px")
        heights.add(attrs.get("height"))
        compact = tag.replace(" ", "")
        if attrs.get("height") == "48":
            test.assertIn("max-height:48px", compact)
            test.assertNotRegex(compact, r"(?<!max-)width:48px")
            test.assertNotRegex(compact, r"(?<!max-)height:48px")
        if attrs.get("height") == "28":
            test.assertIn("max-height:28px", compact)
            test.assertNotRegex(compact, r"(?<!max-)width:28px")
            test.assertNotRegex(compact, r"(?<!max-)height:28px")
    test.assertIn("48", heights)
    if expect_mark:
        test.assertIn("28", heights)
    else:
        test.assertNotIn("28", heights)


@override_settings(FRONTEND_BASE_URL="https://hub.example.test")
class EmailLayoutTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="mail-owner", password="pass12345", role=User.Roles.LTF_ADMIN)
        self.club = Club.objects.create(name="Example Dojang", created_by=self.owner)
        self.profile = load_federation_profile()
        self.logo_file = SimpleUploadedFile("logo.png", b"\x89PNG\r\n\x1a\n", content_type="image/png")

    def test_plain_text_and_html_share_the_message_without_a_header_subline(self):
        html, text = render_system_email(
            language="en",
            federation=True,
            subject="Hello",
            security=True,
            sections=_sections(
                ["A login is ready."],
                action_label="Open",
                action_url="https://hub.example.test/en/reset-password",
            ),
        )
        self.assertIn("A login is ready.", html)
        self.assertIn("A login is ready.", text)
        self.assertIn("https://hub.example.test/en/reset-password", html)
        self.assertIn("#e30613", html)
        self.assertIn("We will never ask for your password by email.", html)
        self.assertNotIn("LTF · Fédération", html)
        self.assertNotIn("C11 · Club · LTF", html)
        self.assertIn('alt="Luxembourg Taekwondo Federation"', html)

    def test_federation_and_club_email_logos_keep_their_natural_aspect_ratio(self):
        html, _text = render_system_email(
            language="en",
            federation=True,
            subject="Hello",
            sections=_sections(["A login is ready."]),
        )
        _assert_logo_keeps_aspect_ratio(self, html, expect_mark=False)
        token = sign_email_view(EmailMessageView.objects.latest("id").pk)
        viewed = render_email_view(token, "en")
        self.assertTrue(viewed["ok"], viewed["message"])
        _assert_logo_keeps_aspect_ratio(self, viewed["html"], expect_mark=False)

        BrandingAsset.objects.create(
            scope_type=BrandingAsset.ScopeType.CLUB,
            asset_type=BrandingAsset.AssetType.LOGO,
            usage_type=BrandingAsset.UsageType.DIGITAL,
            club=self.club,
            is_selected=True,
            label="Example",
            file=self.logo_file,
        )
        club_html, _club_text = render_system_email(
            language="fr",
            club=self.club,
            subject="Bonjour",
            why="club",
            sections=_sections(["Le club écrit."], subject="Bonjour"),
        )
        _assert_logo_keeps_aspect_ratio(self, club_html, expect_mark=True)
        club_token = sign_email_view(EmailMessageView.objects.latest("id").pk)
        club_viewed = render_email_view(club_token, "fr")
        self.assertTrue(club_viewed["ok"], club_viewed["message"])
        _assert_logo_keeps_aspect_ratio(self, club_viewed["html"], expect_mark=True)

    def test_club_header_uses_the_logo_or_initials_and_no_subline(self):
        logo = BrandingAsset.objects.create(
            scope_type=BrandingAsset.ScopeType.CLUB,
            asset_type=BrandingAsset.AssetType.LOGO,
            usage_type=BrandingAsset.UsageType.DIGITAL,
            club=self.club,
            is_selected=True,
            label="Example",
            file=self.logo_file,
        )
        chosen = club_logo(self.club)
        self.assertIn(f"/api/clubs/{self.club.id}/logos/{logo.id}/content/", chosen["url"])
        self.assertEqual(chosen["alt"], "Example Dojang")
        html, _text = render_system_email(
            language="fr",
            club=self.club,
            subject="Bonjour",
            why="club",
            sections=_sections(["Le club écrit."], subject="Bonjour"),
        )
        self.assertIn("Example Dojang", html)
        self.assertIn("#273b73", html)
        self.assertNotIn("C01 · Club", html)
        self.assertIn(chosen["url"], html)
        logo.delete()
        fallback = club_logo(self.club)
        self.assertEqual(fallback["url"], "")
        self.assertEqual(fallback["initials"], club_initials("Example Dojang"))
        self.assertEqual(club_initials("Taekwondo Ville"), "TV")

    def test_federation_logo_falls_back_to_the_public_mark(self):
        BrandingAsset.objects.filter(
            scope_type=BrandingAsset.ScopeType.FEDERATION,
            asset_type=BrandingAsset.AssetType.LOGO,
            is_selected=True,
        ).delete()
        bare = federation_logo()
        self.assertIn("/brand/ltf-logo-transparent.png", bare["url"])
        self.assertIn("Luxembourg Taekwondo Federation", bare["alt"])
        stored = BrandingAsset.objects.create(
            scope_type=BrandingAsset.ScopeType.FEDERATION,
            asset_type=BrandingAsset.AssetType.LOGO,
            usage_type=BrandingAsset.UsageType.PRINT,
            federation_profile=self.profile,
            is_selected=True,
            file=SimpleUploadedFile("print.png", b"\x89PNG\r\n\x1a\n", content_type="image/png"),
        )
        preferred = BrandingAsset.objects.create(
            scope_type=BrandingAsset.ScopeType.FEDERATION,
            asset_type=BrandingAsset.AssetType.LOGO,
            usage_type=BrandingAsset.UsageType.DIGITAL,
            federation_profile=self.profile,
            is_selected=True,
            file=SimpleUploadedFile("digital.png", b"\x89PNG\r\n\x1a\n", content_type="image/png"),
        )
        chosen = federation_logo()
        self.assertIn(f"/api/federation-profile/logos/{preferred.id}/content/", chosen["url"])
        self.assertNotIn(f"/{stored.id}/", chosen["url"])

    def test_invoice_table_shows_the_category_and_the_payment_reference(self):
        from decimal import Decimal

        from licenses.models import Invoice, Order, OrderItem

        order = Order.objects.create(club=self.club, ledger=Order.Ledger.CLUB, status=Order.Status.PENDING, total=Decimal("25.00"), subtotal=Decimal("25.00"))
        OrderItem.objects.create(order=order, description="Membership", is_license_fee=False, price_snapshot=Decimal("25.00"))
        # fee_type is what marks a membership line
        from licenses.models import ClubFeeType

        fee = ClubFeeType.objects.create(name="Example membership", code="example-membership-mail")
        item = order.items.get()
        item.fee_type = fee
        item.save(update_fields=["fee_type"])
        invoice = Invoice.objects.create(
            order=order,
            club=self.club,
            status=Invoice.Status.ISSUED,
            subtotal=Decimal("25.00"),
            total=Decimal("25.00"),
            invoice_number=f"INV-{self.club.code}-2026-001",
        )
        payload = invoice_email_payload(invoice, language="en", amount="25.00 EUR", status_key="open")
        self.assertEqual(payload["reference"], invoice.invoice_number)
        self.assertEqual(payload["lines"][0]["category"], "Membership fee")
        self.assertEqual(payload["lines"][0]["qty"], "1")
        self.assertEqual(payload["lines"][0]["unit_price"], "25.00 EUR")
        html, text = render_system_email(
            language="en",
            club=self.club,
            subject="Invoice",
            why="club",
            sections=_sections([], subject="Invoice", invoice=payload),
        )
        self.assertIn("Membership fee", html)
        self.assertIn("Unit price", html)
        self.assertIn(invoice.invoice_number, html)
        self.assertIn(invoice.invoice_number, text)
        self.assertNotIn("LTF · Fédération", html)

    def test_sign_in_codes_exist_in_four_languages(self):
        subjects = {mfa_copy(code)["subject"] for code in ("en", "fr", "de", "lb")}
        self.assertEqual(len(subjects), 4)
        html, text = render_system_email(
            language="lb",
            federation=True,
            subject=mfa_copy("lb")["subject"],
            code="482913",
            security=True,
            kind="mfa",
            replay={"template": "mfa", "values": {}},
        )
        self.assertIn("482913", html)
        self.assertIn("482913", text)
        self.assertIn(mfa_copy("lb")["subject"], html)
        for code in ("en", "fr", "de", "lb"):
            self.assertIn(mfa_copy(code)["body"], html)
        self.assertNotIn("matte", html.lower())
        self.assertNotIn("tapis", html.lower())
