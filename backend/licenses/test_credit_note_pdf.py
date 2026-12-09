"""A credit note keeps the PDF that was written when it was issued."""

import hashlib
from datetime import datetime
from decimal import Decimal
from io import BytesIO

from django.test import TestCase, override_settings
from django.utils import timezone
from pypdf import PdfReader
from rest_framework.test import APIClient

from accounts.models import User
from clubs.display_dates import format_display_date
from clubs.models import Club
from licenses.credit_note_pdf import store_credit_note_pdf
from licenses.models import CreditNote, Invoice, Order

ISSUED_ON = timezone.make_aware(datetime(2026, 12, 8, 12, 0))


def _pdf_text(data: bytes) -> str:
    return "\n".join((page.extract_text() or "") for page in PdfReader(BytesIO(data)).pages)


@override_settings(MEDIA_ROOT="/tmp/ltf-credit-note-pdf")
class CreditNotePdfTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(
            username="pdf-note-owner", password="pass12345", role=User.Roles.LTF_ADMIN
        )
        self.finance = User.objects.create_user(
            username="pdf-note-finance", password="pass12345", role=User.Roles.LTF_FINANCE
        )
        self.club_admin = User.objects.create_user(
            username="pdf-note-admin", password="pass12345", role=User.Roles.CLUB_ADMIN
        )
        self.other_admin = User.objects.create_user(
            username="pdf-note-other", password="pass12345", role=User.Roles.CLUB_ADMIN
        )
        self.club = Club.objects.create(name="Example Dojang", created_by=self.owner)
        self.other = Club.objects.create(name="Other Dojang", created_by=self.owner)
        self.club.admins.add(self.club_admin)
        self.other.admins.add(self.other_admin)

    def _invoice(self, ledger):
        order = Order.objects.create(
            club=self.club,
            ledger=ledger,
            status=Order.Status.PENDING,
            currency="EUR",
            subtotal=Decimal("120.00"),
            tax_total=Decimal("0.00"),
            total=Decimal("120.00"),
        )
        return Invoice.objects.create(
            order=order,
            club=self.club,
            status=Invoice.Status.ISSUED,
            currency="EUR",
            subtotal=Decimal("120.00"),
            tax_total=Decimal("0.00"),
            total=Decimal("120.00"),
            issued_at=ISSUED_ON,
            bill_to_name="KELLER Lea",
            bill_to_address="1 Example Street\n1234 Example",
        )

    def test_the_stored_file_is_downloaded_twice_and_is_not_rewritten(self):
        invoice = self._invoice(Order.Ledger.CLUB)
        note = CreditNote.objects.create(invoice=invoice, amount=Decimal("120.00"), reason="The family left")
        note.refresh_from_db()
        self.assertTrue(note.pdf_sha256)
        self.assertEqual(len(note.pdf_sha256), 64)
        with note.pdf_file.open("rb") as handle:
            stored = handle.read()
        self.assertEqual(hashlib.sha256(stored).hexdigest(), note.pdf_sha256)
        text = _pdf_text(stored)
        self.assertIn(note.credit_number, text)
        self.assertIn(invoice.invoice_number, text)
        self.assertIn("KELLER Lea", text)
        self.assertIn(format_display_date(note.created_at), text)
        self.assertIn("Credit note", text)
        self.assertRegex(format_display_date(note.created_at), r"\d{2}\.\d{2}\.\d{4}")

        invoice.bill_to_name = "OTHER Name"
        invoice.save(update_fields=["bill_to_name", "updated_at"])
        store_credit_note_pdf(note)
        note.refresh_from_db()
        with note.pdf_file.open("rb") as handle:
            again = handle.read()
        self.assertEqual(again, stored)
        self.assertIn("KELLER Lea", _pdf_text(again))
        self.assertNotIn("OTHER Name", _pdf_text(again))

        self.client.force_authenticate(self.club_admin)
        first = self.client.get(f"/api/invoices/{invoice.id}/credit-notes/{note.id}/pdf/")
        second = self.client.get(f"/api/invoices/{invoice.id}/credit-notes/{note.id}/pdf/")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.content, stored)
        self.assertEqual(second.content, stored)
        self.client.force_authenticate(self.other_admin)
        refused = self.client.get(f"/api/invoices/{invoice.id}/credit-notes/{note.id}/pdf/")
        self.assertEqual(refused.status_code, 403)
        self.client.force_authenticate(self.finance)
        finance_on_club = self.client.get(f"/api/invoices/{invoice.id}/credit-notes/{note.id}/pdf/")
        self.assertEqual(finance_on_club.status_code, 403)

        french = Club.objects.create(
            name="Dojang Français",
            created_by=self.owner,
            communication_language="fr",
        )
        order = Order.objects.create(
            club=french,
            ledger=Order.Ledger.CLUB,
            status=Order.Status.PENDING,
            currency="EUR",
            total=Decimal("10.00"),
            subtotal=Decimal("10.00"),
        )
        french_invoice = Invoice.objects.create(
            order=order,
            club=french,
            status=Invoice.Status.ISSUED,
            total=Decimal("10.00"),
            subtotal=Decimal("10.00"),
            issued_at=ISSUED_ON,
            bill_to_name="KELLER Lea",
        )
        french_note = CreditNote.objects.create(
            invoice=french_invoice, amount=Decimal("10.00"), reason="Départ"
        )
        with french_note.pdf_file.open("rb") as handle:
            french_text = _pdf_text(handle.read())
        self.assertIn("Avoir", french_text)
        self.assertIn(french_note.credit_number, french_text)

    def test_federation_finance_can_download_the_stored_file(self):
        invoice = self._invoice(Order.Ledger.FEDERATION)
        note = CreditNote.objects.create(invoice=invoice, amount=Decimal("15.00"), reason="Waiver")
        self.client.force_authenticate(self.finance)
        response = self.client.get(f"/api/invoices/{invoice.id}/credit-notes/{note.id}/pdf/")
        self.assertEqual(response.status_code, 200)
        text = _pdf_text(response.content)
        self.assertIn(note.credit_number, text)
        self.assertIn(invoice.invoice_number, text)
        self.assertIn("Credit note", text)
