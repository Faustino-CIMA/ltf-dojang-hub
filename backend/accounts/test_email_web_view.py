"""Signed mail pages and the credit-note and order emails. Fake club Example Dojang."""

import time
from decimal import Decimal
from unittest.mock import patch

from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.email_layout import render_system_email
from accounts.email_view import sign_email_view
from accounts.models import EmailMessageView, User
from clubs.models import Club
from licenses.collections import create_credit_note
from licenses.finance_mail import send_order_confirmation
from licenses.models import Invoice, License, LicenseType, Order, OrderItem
from licenses.serializers import OrderCreateSerializer
from members.models import Member

SETTINGS = {"FRONTEND_BASE_URL": "https://hub.example.test", "RESEND_API_KEY": ""}


def _mail_token() -> str:
    return sign_email_view(EmailMessageView.objects.latest("id").pk)


@override_settings(**SETTINGS)
class EmailWebViewTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="mail-view-owner",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )

    def test_signed_token_is_only_the_record_and_switches_language(self):
        html, _text = render_system_email(
            language="en",
            federation=True,
            subject="Verify your email",
            greeting="Hello,",
            paragraphs=["Please verify your email address."],
            action_label="Verify",
            action_url="https://hub.example.test/en/verify-email?key=LIVEKEY",
            kind="confirm",
            sensitive=True,
            replay={"template": "confirm", "values": {}},
            security=True,
        )
        self.assertIn('<a name="lb" id="lb"></a>', html)
        self.assertIn('href="#en"', html)
        self.assertLess(html.index('id="lb"'), html.index('id="en"'))
        self.assertLess(html.index('id="en"'), html.index('id="de"'))
        self.assertLess(html.index('id="de"'), html.index('id="fr"'))
        self.assertIn("LIVEKEY", html)
        row = EmailMessageView.objects.get()
        token = _mail_token()
        self.assertEqual(sign_email_view(row.pk), token)
        self.assertNotIn("LIVEKEY", token)
        self.assertNotIn("LIVEKEY", str(row.payload))
        self.assertNotIn("verify-email?key", str(row.payload))
        french = self.client.get(f"/api/mail/{token}/?lang=fr")
        self.assertEqual(french.status_code, 200)
        body = french.json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["language"], "fr")
        self.assertIn("Lire en", body["html"])
        self.assertIn("Vérifiez votre e-mail", body["html"])
        self.assertNotIn("LIVEKEY", body["html"])
        self.assertIn("/fr/login", body["html"])
        self.assertNotIn("verify-email?key", body["html"])
        german = self.client.get(f"/api/mail/{token}/?lang=de")
        self.assertEqual(german.json()["language"], "de")
        self.assertIn("Lesen auf", german.json()["html"])
        self.assertIn("Bestätigen Sie Ihre E-Mail", german.json()["html"])
        luxembourgish = self.client.get(f"/api/mail/{token}/?lang=lb")
        self.assertEqual(luxembourgish.json()["language"], "lb")
        self.assertIn("Liesen op", luxembourgish.json()["html"])
        self.assertIn("Confirméiert Är E-Mail", luxembourgish.json()["html"])
        english = self.client.get(f"/api/mail/{token}/?lang=en")
        self.assertEqual(english.json()["language"], "en")
        self.assertIn("Read in", english.json()["html"])
        self.assertIn("Verify your email", english.json()["html"])

    def test_expired_and_invalid_tokens_stay_on_a_clean_message(self):
        html, _text = render_system_email(
            language="en",
            federation=True,
            subject="Hello",
            kind="confirm",
            replay={"template": "confirm", "values": {}},
        )
        token = _mail_token()
        future = time.time() + (31 * 24 * 60 * 60)
        with patch("django.core.signing.time.time", return_value=future):
            expired = self.client.get(f"/api/mail/{token}/?lang=de")
        self.assertEqual(expired.status_code, 200)
        self.assertFalse(expired.json()["ok"])
        self.assertIn("abgelaufen", expired.json()["message"])
        invalid = self.client.get("/api/mail/not-a-token/?lang=lb")
        self.assertEqual(invalid.status_code, 200)
        self.assertFalse(invalid.json()["ok"])
        self.assertIn("net gëlteg", invalid.json()["message"])

    def test_sensitive_mail_hides_the_live_code_and_the_invite_link(self):
        html, _text = render_system_email(
            language="en",
            federation=True,
            subject="Your sign-in code",
            paragraphs=["Use this code to sign in."],
            code="482913",
            action_url="https://hub.example.test/en/login?otp=482913",
            kind="mfa",
            sensitive=True,
            security=True,
        )
        self.assertIn("482913", html)
        row = EmailMessageView.objects.latest("id")
        self.assertNotIn("482913", str(row.payload))
        viewed = self.client.get(f"/api/mail/{_mail_token()}/?lang=en")
        page = viewed.json()["html"]
        self.assertNotIn("482913", page)
        self.assertIn("Request a new link", page)
        self.assertIn("/en/login", page)
        invite, _text = render_system_email(
            language="fr",
            federation=True,
            subject="Join",
            paragraphs=["Open https://hub.example.test/en/join/secret-invite-token"],
            action_url="https://hub.example.test/en/join/secret-invite-token",
            kind="invite",
            sensitive=True,
        )
        self.assertIn("secret-invite-token", invite)
        stored = EmailMessageView.objects.latest("id")
        self.assertNotIn("secret-invite-token", str(stored.payload))
        french = self.client.get(f"/api/mail/{_mail_token()}/?lang=fr")
        self.assertNotIn("secret-invite-token", french.json()["html"])
        self.assertIn("Demander un nouveau lien", french.json()["html"])


@override_settings(**SETTINGS, MEDIA_ROOT="/tmp/ltf-email-finance")
class FinanceEmailTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="mail-finance-owner",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.club = Club.objects.create(
            name="Example Dojang",
            created_by=self.owner,
            communication_language="en",
        )
        self.member = Member.objects.create(
            club=self.club,
            first_name="Lea",
            last_name="Keller",
            sex="F",
            email="lea.keller@example.test",
            ltf_licenseid="LTF-0099",
        )
        self.license_type = LicenseType.objects.create(name="Mail Licence", code="mail-licence")

    def _invoice(self, *, ledger, total="40.00"):
        order = Order.objects.create(
            club=self.club,
            member=self.member,
            ledger=ledger,
            status=Order.Status.PENDING,
            currency="EUR",
            subtotal=Decimal(total),
            tax_total=Decimal("0.00"),
            total=Decimal(total),
        )
        license_record = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=2026,
            status=License.Status.PENDING,
        )
        OrderItem.objects.create(
            order=order,
            license=license_record,
            description="Year licence",
            price_snapshot=Decimal(total),
            quantity=1,
        )
        return Invoice.objects.create(
            order=order,
            club=self.club,
            member=self.member,
            status=Invoice.Status.ISSUED,
            currency="EUR",
            subtotal=Decimal(total),
            tax_total=Decimal("0.00"),
            total=Decimal(total),
            issued_at=timezone.now(),
        )

    def test_credit_note_email_attaches_the_pdf_and_names_the_invoice(self):
        invoice = self._invoice(ledger=Order.Ledger.FEDERATION)
        # Settling the invoice also queues the invoice mail task. That task is not this email.
        with patch("licenses.tasks.send_invoice_email.delay"):
            with self.captureOnCommitCallbacks(execute=True):
                note = create_credit_note(invoice, amount=Decimal("40.00"), reason="The family left")
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertIn(note.credit_number, message.subject)
        self.assertRegex(note.credit_number, r"^CN-LTF-\d{4}-\d{3,}$")
        self.assertIn(note.credit_number, message.body)
        self.assertIn(invoice.invoice_number, message.body)
        self.assertIn("40.00 EUR", message.body)
        html = message.alternatives[0][0]
        self.assertIn("Credited", html)
        self.assertIn("The family left", html)
        self.assertIn("40.00 EUR", html)
        self.assertNotIn("Year licence", html)
        self.assertIn('<a name="lb" id="lb"></a>', html)
        self.assertIn(invoice.invoice_number, html)
        self.assertTrue(message.attachments)
        self.assertEqual(message.attachments[0][0], f"{note.credit_number}.pdf")
        self.assertTrue(message.attachments[0][1].startswith(b"%PDF"))
        french = self.client.get(f"/api/mail/{_mail_token()}/?lang=fr")
        page = french.json()["html"]
        self.assertIn("Crédité", page)
        self.assertIn("Lire en", page)
        self.assertIn(note.credit_number, page)
        self.assertIn("origine", page)
        self.assertIn(invoice.invoice_number, page)

    def test_order_confirmation_email_uses_the_club_language(self):
        self.club.communication_language = "de"
        self.club.save(update_fields=["communication_language"])
        order = Order.objects.create(
            club=self.club,
            member=self.member,
            ledger=Order.Ledger.CLUB,
            status=Order.Status.PENDING,
            currency="EUR",
            subtotal=Decimal("25.00"),
            tax_total=Decimal("0.00"),
            total=Decimal("25.00"),
        )
        OrderItem.objects.create(
            order=order,
            description="Membership",
            price_snapshot=Decimal("25.00"),
            quantity=1,
            is_license_fee=True,
        )
        Invoice.objects.create(
            order=order,
            club=self.club,
            member=self.member,
            status=Invoice.Status.ISSUED,
            currency="EUR",
            subtotal=Decimal("25.00"),
            tax_total=Decimal("0.00"),
            total=Decimal("25.00"),
        )
        self.assertTrue(send_order_confirmation(order.id))
        message = mail.outbox[0]
        self.assertRegex(order.order_number, r"^ORD-C\d{2,}-\d{4}-\d{3,}$")
        self.assertIn(order.order_number, message.subject)
        self.assertIn("25.00 EUR", message.body)
        html = message.alternatives[0][0]
        self.assertIn("Bestätigt", html)
        self.assertIn("Lizenzgebühr", html)
        self.assertIn('href="#de"', html)
        self.assertIn(f"/de/dashboard/club/orders/{order.id}", html)
        self.assertIn(order.order_number, html)

    def test_placing_an_order_queues_the_confirmation(self):
        with self.captureOnCommitCallbacks(execute=True):
            order = OrderCreateSerializer().create(
                {
                    "club": self.club,
                    "member": self.member,
                    "currency": "EUR",
                    "tax_total": Decimal("0.00"),
                    "items": [
                        {
                            "license_type": self.license_type,
                            "year": timezone.localdate().year,
                            "price_snapshot": Decimal("10.00"),
                            "quantity": 1,
                        }
                    ],
                }
            )
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(order.order_number, mail.outbox[0].subject)
        self.assertIn("Confirmed", mail.outbox[0].alternatives[0][0])
        self.assertRegex(order.order_number, r"^ORD-LTF-\d{4}-\d{3,}$")
