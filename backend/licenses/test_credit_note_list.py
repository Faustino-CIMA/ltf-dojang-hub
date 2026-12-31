"""Credit-note list filters, refund status, and desk scoping. Fake names only."""

from datetime import date, datetime, timedelta
from decimal import Decimal

from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from accounts.models import User
from clubs.models import Club
from licenses.credit_note_list import (
    REFUND_DUE,
    REFUND_NONE,
    REFUND_PARTLY,
    REFUND_REFUNDED,
    credit_note_refund_status,
)
from licenses.models import CreditNote, CreditNoteLine, Invoice, Order, OrderItem, Payment, Refund
from members.models import Member


ISSUED_ON = timezone.make_aware(datetime(2026, 12, 8, 12, 0))


class CreditNoteRefundStatusTests(APITestCase):
    def test_unpaid_credit_has_no_refund_due(self):
        self.assertEqual(
            credit_note_refund_status(amount=Decimal("30.00"), refunded=Decimal("0.00"), paid=Decimal("0.00")),
            REFUND_NONE,
        )

    def test_paid_credit_without_refund_is_refund_due(self):
        self.assertEqual(
            credit_note_refund_status(amount=Decimal("30.00"), refunded=Decimal("0.00"), paid=Decimal("30.00")),
            REFUND_DUE,
        )

    def test_partial_refund_is_partly_refunded(self):
        self.assertEqual(
            credit_note_refund_status(amount=Decimal("30.00"), refunded=Decimal("10.00"), paid=Decimal("30.00")),
            REFUND_PARTLY,
        )

    def test_full_refund_is_refunded(self):
        self.assertEqual(
            credit_note_refund_status(amount=Decimal("30.00"), refunded=Decimal("30.00"), paid=Decimal("30.00")),
            REFUND_REFUNDED,
        )


class CreditNoteListApiTests(APITestCase):
    def setUp(self):
        self.finance = User.objects.create_user(
            username="cn-list-finance",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
        )
        self.owner = User.objects.create_user(
            username="cn-list-owner",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.club_admin = User.objects.create_user(
            username="cn-list-club",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.other_admin = User.objects.create_user(
            username="cn-list-other",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.club = Club.objects.create(name="Example Dojang", created_by=self.owner)
        self.other_club = Club.objects.create(name="Other Dojang", created_by=self.owner)
        self.club.admins.add(self.club_admin)
        self.other_club.admins.add(self.other_admin)
        self.member = Member.objects.create(
            club=self.club,
            first_name="Lea",
            last_name="Keller",
            date_of_birth=date(1996, 3, 2),
        )

    def _auth(self, user, desk):
        token, _created = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}", HTTP_X_DESK=desk)

    def _invoice(self, *, club, ledger, paid=False, member=None, number_suffix="1"):
        total = Decimal("120.00")
        order = Order.objects.create(
            club=club,
            ledger=ledger,
            status=Order.Status.PAID if paid else Order.Status.PENDING,
            currency="EUR",
            subtotal=total,
            tax_total=Decimal("0.00"),
            total=total,
        )
        invoice = Invoice.objects.create(
            order=order,
            club=club,
            member=member,
            status=Invoice.Status.PAID if paid else Invoice.Status.ISSUED,
            currency="EUR",
            subtotal=total,
            tax_total=Decimal("0.00"),
            total=total,
            issued_at=ISSUED_ON,
            paid_at=ISSUED_ON if paid else None,
        )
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

    def _note(self, invoice, *, amount="30.00", member_name="KELLER Lea"):
        note = CreditNote.objects.create(invoice=invoice, amount=Decimal(amount), reason="Cancelled line")
        item = OrderItem.objects.create(
            order=invoice.order,
            description="Annual license",
            price_snapshot=Decimal(amount),
            quantity=1,
        )
        CreditNoteLine.objects.create(
            credit_note=note,
            order_item=item,
            amount=Decimal(amount),
            member_name_snapshot=member_name,
            license_label_snapshot="Annual 2026",
        )
        return note

    def test_finance_lists_federation_credit_notes_newest_first(self):
        older_invoice = self._invoice(club=self.club, ledger=Order.Ledger.FEDERATION, member=self.member)
        newer_invoice = self._invoice(club=self.club, ledger=Order.Ledger.FEDERATION, member=self.member)
        older = self._note(older_invoice)
        newer = self._note(newer_invoice, member_name="KELLER Lea")
        CreditNote.objects.filter(pk=older.pk).update(created_at=ISSUED_ON)
        CreditNote.objects.filter(pk=newer.pk).update(created_at=ISSUED_ON + timedelta(days=1))
        club_invoice = self._invoice(club=self.club, ledger=Order.Ledger.CLUB, member=self.member)
        self._note(club_invoice)
        self._auth(self.finance, "ltf_finance")
        response = self.client.get("/api/credit-notes/?page=1&page_size=50")
        self.assertEqual(response.status_code, 200, response.data)
        ids = [row["id"] for row in response.data["results"]]
        self.assertEqual(ids, [newer.id, older.id])
        self.assertEqual(response.data["results"][0]["members_summary"], "KELLER Lea")
        self.assertEqual(response.data["results"][0]["refund_status"], REFUND_NONE)

    def test_search_finds_credit_note_invoice_club_and_member(self):
        invoice = self._invoice(club=self.club, ledger=Order.Ledger.FEDERATION, member=self.member)
        note = self._note(invoice)
        self._auth(self.finance, "ltf_finance")
        for query in (note.credit_number, invoice.invoice_number, "Example Dojang", "Keller"):
            response = self.client.get(f"/api/credit-notes/?page=1&page_size=50&q={query}")
            self.assertEqual(response.status_code, 200, query)
            self.assertEqual([row["id"] for row in response.data["results"]], [note.id], query)

    def test_refund_status_filter_uses_completed_refunds(self):
        unpaid = self._invoice(club=self.club, ledger=Order.Ledger.FEDERATION, paid=False)
        unpaid_note = self._note(unpaid)
        paid = self._invoice(club=self.club, ledger=Order.Ledger.FEDERATION, paid=True)
        due_note = self._note(paid, amount="40.00")
        partial_invoice = self._invoice(club=self.club, ledger=Order.Ledger.FEDERATION, paid=True)
        partial_note = self._note(partial_invoice, amount="40.00")
        Refund.objects.create(
            invoice=partial_invoice,
            credit_note=partial_note,
            amount=Decimal("10.00"),
            currency="EUR",
            method=Payment.Method.BANK_TRANSFER,
            refunded_on=date(2026, 12, 9),
            status=Refund.Status.COMPLETED,
        )
        full_invoice = self._invoice(club=self.club, ledger=Order.Ledger.FEDERATION, paid=True)
        full_note = self._note(full_invoice, amount="40.00")
        Refund.objects.create(
            invoice=full_invoice,
            credit_note=full_note,
            amount=Decimal("40.00"),
            currency="EUR",
            method=Payment.Method.BANK_TRANSFER,
            refunded_on=date(2026, 12, 9),
            status=Refund.Status.COMPLETED,
        )
        self._auth(self.finance, "ltf_finance")
        none = self.client.get("/api/credit-notes/?page=1&page_size=50&refund_status=no_refund_due")
        due = self.client.get("/api/credit-notes/?page=1&page_size=50&refund_status=refund_due")
        partly = self.client.get("/api/credit-notes/?page=1&page_size=50&refund_status=partly_refunded")
        refunded = self.client.get("/api/credit-notes/?page=1&page_size=50&refund_status=refunded")
        self.assertEqual([row["id"] for row in none.data["results"]], [unpaid_note.id])
        self.assertEqual([row["id"] for row in due.data["results"]], [due_note.id])
        self.assertEqual([row["id"] for row in partly.data["results"]], [partial_note.id])
        self.assertEqual([row["id"] for row in refunded.data["results"]], [full_note.id])

    def test_club_admin_sees_only_own_club_member_invoices(self):
        own_invoice = self._invoice(club=self.club, ledger=Order.Ledger.CLUB, member=self.member)
        own_note = self._note(own_invoice)
        other_invoice = self._invoice(club=self.other_club, ledger=Order.Ledger.CLUB)
        self._note(other_invoice, member_name="OTHER Member")
        federation = self._invoice(club=self.club, ledger=Order.Ledger.FEDERATION, member=self.member)
        self._note(federation)
        self._auth(self.club_admin, f"club_admin:{self.club.id}")
        response = self.client.get("/api/club-credit-notes/?page=1&page_size=50")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual([row["id"] for row in response.data["results"]], [own_note.id])
        finance_list = self.client.get("/api/credit-notes/?page=1&page_size=50")
        self.assertEqual(finance_list.status_code, 403)

    def test_other_roles_cannot_list_credit_notes(self):
        invoice = self._invoice(club=self.club, ledger=Order.Ledger.FEDERATION)
        self._note(invoice)
        self._auth(self.owner, "ltf_admin")
        self.assertEqual(self.client.get("/api/credit-notes/").status_code, 403)
        self._auth(self.club_admin, f"club_admin:{self.club.id}")
        self.assertEqual(self.client.get("/api/credit-notes/").status_code, 403)
        self._auth(self.finance, "ltf_finance")
        self.assertEqual(self.client.get("/api/club-credit-notes/").status_code, 403)

    def test_csv_export_returns_the_filtered_rows(self):
        invoice = self._invoice(club=self.club, ledger=Order.Ledger.FEDERATION, member=self.member)
        note = self._note(invoice)
        self._auth(self.finance, "ltf_finance")
        response = self.client.get("/api/credit-notes/?export=csv")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])
        body = response.content.decode()
        self.assertIn(note.credit_number, body)
        self.assertIn(invoice.invoice_number, body)
