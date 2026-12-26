"""Invoice list credit-note summary and filters. Example Dojang only."""

from datetime import date, datetime
from decimal import Decimal

from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from accounts.models import User
from clubs.models import Club
from licenses.models import CreditNote, Invoice, Order, Payment, Refund
from members.models import Member


ISSUED_ON = timezone.make_aware(datetime(2026, 12, 8, 12, 0))


class InvoiceListCreditTests(APITestCase):
    def setUp(self):
        self.finance = User.objects.create_user(
            username="list-credit-finance",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
        )
        self.owner = User.objects.create_user(
            username="list-credit-owner",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.club = Club.objects.create(name="Example Dojang", created_by=self.owner)
        self.member = Member.objects.create(
            club=self.club,
            first_name="Lea",
            last_name="Keller",
            date_of_birth=date(1996, 3, 2),
        )
        token, _created = Token.objects.get_or_create(user=self.finance)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {token.key}",
            HTTP_X_DESK="ltf_finance",
        )

    def _invoice(self, *, paid=False, number_suffix="1"):
        total = Decimal("120.00")
        order = Order.objects.create(
            club=self.club,
            ledger=Order.Ledger.FEDERATION,
            status=Order.Status.PAID if paid else Order.Status.PENDING,
            currency="EUR",
            subtotal=total,
            tax_total=Decimal("0.00"),
            total=total,
        )
        invoice = Invoice.objects.create(
            order=order,
            club=self.club,
            member=self.member,
            status=Invoice.Status.PAID if paid else Invoice.Status.ISSUED,
            currency="EUR",
            subtotal=total,
            tax_total=Decimal("0.00"),
            total=total,
            issued_at=ISSUED_ON,
            paid_at=ISSUED_ON if paid else None,
        )
        invoice.invoice_number = f"INV-2026-91{number_suffix}"
        invoice.save(update_fields=["invoice_number"])
        if paid:
            Payment.objects.create(
                invoice=invoice,
                order=order,
                amount=total,
                currency="EUR",
                status=Payment.Status.PAID,
                paid_at=ISSUED_ON,
            )
        return invoice

    def _row(self, payload, invoice_id):
        rows = payload["results"] if isinstance(payload, dict) and "results" in payload else payload
        return next(row for row in rows if row["id"] == invoice_id)

    def test_plain_invoice_list_has_no_credit_note(self):
        invoice = self._invoice()
        response = self.client.get("/api/invoices/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        row = self._row(response.data, invoice.id)
        self.assertEqual(row["credit_note_count"], 0)
        self.assertEqual(row["credited_total"], "0.00")
        self.assertEqual(row["refund_due"], "0.00")

    def test_credited_paid_invoice_lists_refund_due(self):
        invoice = self._invoice(paid=True, number_suffix="2")
        CreditNote.objects.create(
            invoice=invoice,
            amount=Decimal("50.00"),
            reason="Licence cancelled",
        )
        response = self.client.get("/api/invoices/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        row = self._row(response.data, invoice.id)
        self.assertEqual(row["credit_note_count"], 1)
        self.assertEqual(row["credited_total"], "50.00")
        self.assertEqual(row["refund_due"], "50.00")

    def test_with_credit_note_filter_hides_plain_invoices(self):
        plain = self._invoice(number_suffix="3")
        credited = self._invoice(number_suffix="4")
        CreditNote.objects.create(
            invoice=credited,
            amount=Decimal("20.00"),
            reason="Licence cancelled",
        )
        response = self.client.get("/api/invoices/?credit=with_credit_note")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        rows = response.data["results"] if isinstance(response.data, dict) else response.data
        ids = {row["id"] for row in rows}
        self.assertIn(credited.id, ids)
        self.assertNotIn(plain.id, ids)

    def test_refund_due_filter_keeps_paid_credited_invoices(self):
        unpaid = self._invoice(number_suffix="5")
        CreditNote.objects.create(
            invoice=unpaid,
            amount=Decimal("20.00"),
            reason="Licence cancelled",
        )
        paid = self._invoice(paid=True, number_suffix="6")
        note = CreditNote.objects.create(
            invoice=paid,
            amount=Decimal("40.00"),
            reason="Licence cancelled",
        )
        settled = self._invoice(paid=True, number_suffix="7")
        settled_note = CreditNote.objects.create(
            invoice=settled,
            amount=Decimal("40.00"),
            reason="Licence cancelled",
        )
        Refund.objects.create(
            invoice=settled,
            credit_note=settled_note,
            amount=Decimal("40.00"),
            currency="EUR",
            method=Payment.Method.BANK_TRANSFER,
            refunded_on=date(2026, 12, 9),
            status=Refund.Status.COMPLETED,
        )
        response = self.client.get("/api/invoices/?credit=refund_due")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        rows = response.data["results"] if isinstance(response.data, dict) else response.data
        ids = {row["id"] for row in rows}
        self.assertIn(paid.id, ids)
        self.assertNotIn(unpaid.id, ids)
        self.assertNotIn(settled.id, ids)
        self.assertEqual(self._row(response.data, paid.id)["refund_due"], "40.00")
        self.assertEqual(note.amount, Decimal("40.00"))
