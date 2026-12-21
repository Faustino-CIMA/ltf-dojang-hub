from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import DeskGrant, User
from clubs.models import Club
from licenses.models import Invoice, Order


def _invoice(club, *, ledger, issued_at):
    order = Order.objects.create(
        club=club,
        ledger=ledger,
        status=Order.Status.PENDING,
        currency="EUR",
        subtotal=Decimal("25.00"),
        tax_total=Decimal("0.00"),
        total=Decimal("25.00"),
    )
    return Invoice.objects.create(
        order=order,
        club=club,
        status=Invoice.Status.ISSUED,
        currency="EUR",
        subtotal=Decimal("25.00"),
        tax_total=Decimal("0.00"),
        total=Decimal("25.00"),
        issued_at=issued_at,
    )


@patch("licenses.views.render_invoice_pdf", return_value=b"%PDF-1.4 test")
class InvoicePdfDeskTests(APITestCase):
    def setUp(self):
        self.finance = User.objects.create_user(
            username="pdf-finance",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
        )
        self.club_admin = User.objects.create_user(
            username="pdf-club-admin",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.club_a = Club.objects.create(name="PDF Club A", created_by=self.finance)
        self.club_b = Club.objects.create(name="PDF Club B", created_by=self.finance)
        self.club_a.admins.add(self.club_admin)
        DeskGrant.objects.create(
            user=self.club_admin,
            desk=DeskGrant.Desk.LTF_FINANCE,
            level=DeskGrant.Level.FULL,
            source=DeskGrant.Source.LEGACY,
            valid_from=timezone.localdate(),
        )
        overdue = timezone.now() - timedelta(days=8)
        self.federation_a = _invoice(self.club_a, ledger=Order.Ledger.FEDERATION, issued_at=overdue)
        self.federation_b = _invoice(self.club_b, ledger=Order.Ledger.FEDERATION, issued_at=overdue)
        self.club_ledger_b = _invoice(self.club_b, ledger=Order.Ledger.CLUB, issued_at=overdue)

    def _listed_ids(self, user, **headers):
        self.client.force_authenticate(user=user)
        response = self.client.get("/api/invoices/?issue=overdue_7d", **headers)
        self.assertEqual(response.status_code, 200, getattr(response, "data", None))
        rows = response.data if isinstance(response.data, list) else response.data["results"]
        return {row["id"] for row in rows}

    def test_finance_role_opens_any_club_on_the_overdue_list(self, _pdf):
        listed = self._listed_ids(self.finance)
        self.assertIn(self.federation_a.id, listed)
        self.assertIn(self.federation_b.id, listed)
        self.assertNotIn(self.club_ledger_b.id, listed)
        for invoice in (self.federation_a, self.federation_b):
            pdf = self.client.get(f"/api/invoices/{invoice.id}/pdf/")
            self.assertEqual(pdf.status_code, 200, getattr(pdf, "data", pdf.content[:80]))
            self.assertTrue(pdf.content.startswith(b"%PDF"))
        refused = self.client.get(f"/api/invoices/{self.club_ledger_b.id}/pdf/")
        self.assertEqual(refused.status_code, 403)

    def test_finance_desk_opens_another_clubs_invoice(self, _pdf):
        header = {"HTTP_X_DESK": "ltf_finance"}
        listed = self._listed_ids(self.club_admin, **header)
        self.assertIn(self.federation_b.id, listed)
        pdf = self.client.get(f"/api/invoices/{self.federation_b.id}/pdf/", **header)
        self.assertEqual(pdf.status_code, 200, getattr(pdf, "data", pdf.content[:80]))
        self.assertTrue(pdf.content.startswith(b"%PDF"))

    def test_club_desk_cannot_open_another_clubs_invoice(self, _pdf):
        header = {"HTTP_X_DESK": f"club_admin:{self.club_a.id}"}
        self.client.force_authenticate(user=self.club_admin)
        other = self.client.get(f"/api/invoices/{self.federation_b.id}/pdf/", **header)
        self.assertIn(other.status_code, (403, 404))
        own = self.client.get(f"/api/invoices/{self.federation_a.id}/pdf/", **header)
        self.assertEqual(own.status_code, 200, getattr(own, "data", own.content[:80]))
        self.assertTrue(own.content.startswith(b"%PDF"))
        club_other = _invoice(self.club_b, ledger=Order.Ledger.CLUB, issued_at=timezone.now())
        refused_club = self.client.get(f"/api/invoices/{club_other.id}/pdf/", **header)
        self.assertEqual(refused_club.status_code, 403)


class InvoiceArchiveTests(APITestCase):
    def test_download_name_is_the_invoice_number_and_lists_shown_payment_methods(self):
        from datetime import datetime

        from licenses.pdf_utils import build_invoice_context, invoice_download_filename

        owner = User.objects.create_user(username="archive-owner", password="pass12345", role=User.Roles.LTF_ADMIN)
        club = Club.objects.create(name="Example/Dojang", created_by=owner, iban="LU280019400644750000")
        member_user = User.objects.create_user(username="archive-member", password="pass12345", role=User.Roles.MEMBER)
        from members.models import Member

        person = Member.objects.create(
            club=club,
            user=member_user,
            first_name="Léa",
            last_name="KELLER",
        )
        other = Member.objects.create(club=club, first_name="Noa", last_name="OTHER")
        issued = timezone.make_aware(datetime(2026, 3, 15, 9, 0))
        order = Order.objects.create(
            club=club,
            ledger=Order.Ledger.CLUB,
            status=Order.Status.PAID,
            currency="EUR",
            subtotal=Decimal("12.00"),
            tax_total=Decimal("0.00"),
            total=Decimal("12.00"),
        )
        invoice = Invoice.objects.create(
            order=order,
            club=club,
            member=person,
            status=Invoice.Status.PAID,
            currency="EUR",
            subtotal=Decimal("12.00"),
            tax_total=Decimal("0.00"),
            total=Decimal("12.00"),
            issued_at=issued,
            paid_at=issued,
            bill_to_name="KELLER Léa",
        )
        name = invoice_download_filename(invoice)
        self.assertEqual(name, f"{invoice.invoice_number}.pdf")
        self.assertNotIn(" ", name)
        self.assertNotIn("/", name)
        self.assertNotIn("Example-Dojang", name)
        self.assertNotIn("paid", name)
        from clubs.models import PaymentReception

        shown = PaymentReception.objects.create(
            club=club,
            kind=PaymentReception.Kind.BANK_TRANSFER,
            name="Main account",
            enabled=True,
            show_on_invoices=True,
            is_default=True,
            account_holder="Example Dojang",
            iban="LU280019400644750000",
        )
        hidden_method = PaymentReception.objects.create(
            club=club,
            kind=PaymentReception.Kind.CASH,
            name="Cash desk",
            enabled=True,
            show_on_invoices=False,
            sort_order=1,
        )
        PaymentReception.objects.create(
            club=club,
            kind=PaymentReception.Kind.PAYPAL,
            name="Closed PayPal",
            alias="desk@example.test",
            enabled=False,
            show_on_invoices=True,
            sort_order=2,
        )
        context = build_invoice_context(invoice)
        self.assertNotIn("qr", context)
        self.assertEqual([method["name"] for method in context["payment_methods"]], ["Main account"])
        self.assertIn(invoice.invoice_number, context["payment_methods"][0]["lines"])
        self.assertNotIn("Cash desk", [method["name"] for method in context["payment_methods"]])
        hidden_method.show_on_invoices = True
        hidden_method.save()
        shown.enabled = False
        shown.save()
        hidden = build_invoice_context(invoice)
        self.assertEqual([method["name"] for method in hidden["payment_methods"]], ["Cash desk"])
        self.client.force_authenticate(user=member_user)
        own = self.client.get(f"/api/invoices/{invoice.id}/pdf/", HTTP_X_DESK="member")
        self.assertEqual(own.status_code, 200)
        self.assertIn("attachment", own["Content-Disposition"])
        self.assertIn(f"{invoice.invoice_number}.pdf", own["Content-Disposition"])
        self.assertNotIn("_paid", own["Content-Disposition"])
        stranger = User.objects.create_user(username="archive-stranger", password="pass12345", role=User.Roles.MEMBER)
        other.user = stranger
        other.save(update_fields=["user"])
        self.client.force_authenticate(user=stranger)
        refused = self.client.get(f"/api/invoices/{invoice.id}/pdf/", HTTP_X_DESK="member")
        self.assertEqual(refused.status_code, 403)
        listed = self.client.get("/api/my-invoices/", HTTP_X_DESK="member")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.data, [])
        self.client.force_authenticate(user=member_user)
        mine = self.client.get("/api/my-invoices/", HTTP_X_DESK="member")
        self.assertEqual(mine.status_code, 200)
        self.assertEqual([row["id"] for row in mine.data], [invoice.id])
