"""Credit notes and manual refunds on a paid invoice. Example Dojang only."""

from datetime import date, datetime, timedelta
from decimal import Decimal

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from clubmgmt.models import Committee, CommitteeMandate
from clubs.models import Club
from licenses.models import CreditNote, FinanceAuditLog, Invoice, License, LicenseType, Order, Payment, Refund
from members.models import Member
from modules.codes import build_payload, sign_payload
from modules.entitlements import install_id_str, redeem_product_code, set_club_assignment
from modules.registry import CLUB_MANAGEMENT_MODULE_ID

ISSUED_ON = timezone.make_aware(datetime(2026, 12, 8, 12, 0))


@override_settings(DEBUG=True, MODULE_CODE_PUBLIC_KEY="", MODULE_CODE_PRIVATE_KEY="")
class PaidInvoiceRefundTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(
            username="refund-owner", password="pass12345", role=User.Roles.LTF_ADMIN
        )
        self.finance = User.objects.create_user(
            username="refund-finance", password="pass12345", role=User.Roles.LTF_FINANCE
        )
        self.club_admin = User.objects.create_user(
            username="refund-admin", password="pass12345", role=User.Roles.CLUB_ADMIN
        )
        self.club = Club.objects.create(name="Example Dojang", created_by=self.owner)
        self.club.admins.add(self.club_admin)
        today = date.today()
        self.member = Member.objects.create(
            club=self.club,
            user=self.club_admin,
            first_name="Lea",
            last_name="Keller",
            date_of_birth=date(today.year - 30, today.month, min(today.day, 28)),
        )
        self.child = Member.objects.create(
            club=self.club,
            first_name="Max",
            last_name="Keller",
            date_of_birth=date(2016, 3, 2),
        )
        token = sign_payload(build_payload(module_ids=[CLUB_MANAGEMENT_MODULE_ID], install_id=install_id_str()))
        redeem_product_code(token)
        set_club_assignment(club=self.club, module_id=CLUB_MANAGEMENT_MODULE_ID, enabled=True, user=self.owner)
        committee = Committee.objects.create(club=self.club, scope=Committee.Scope.CLUB, name="Board")
        CommitteeMandate.objects.create(
            committee=committee,
            role=CommitteeMandate.Role.TREASURER,
            member=self.member,
            started_on=date.today() - timedelta(days=10),
        )
        self.license_type = LicenseType.objects.create(name="Year licence", code="refund-licence")
        self.client.force_authenticate(self.club_admin)

    def _paid_invoice(self, ledger=Order.Ledger.CLUB):
        order = Order.objects.create(
            club=self.club,
            ledger=ledger,
            status=Order.Status.PAID,
            currency="EUR",
            subtotal=Decimal("120.00"),
            tax_total=Decimal("0.00"),
            total=Decimal("120.00"),
        )
        invoice = Invoice.objects.create(
            order=order,
            club=self.club,
            member=self.child,
            status=Invoice.Status.PAID,
            currency="EUR",
            subtotal=Decimal("120.00"),
            tax_total=Decimal("0.00"),
            total=Decimal("120.00"),
            issued_at=ISSUED_ON,
            paid_at=ISSUED_ON,
        )
        Payment.objects.create(
            invoice=invoice,
            order=order,
            amount=Decimal("120.00"),
            currency="EUR",
            status=Payment.Status.PAID,
            method=Payment.Method.BANK_TRANSFER,
            provider=Payment.Provider.MANUAL,
            paid_at=ISSUED_ON,
        )
        licence = License.objects.create(
            member=self.child,
            club=self.club,
            license_type=self.license_type,
            year=2026,
            status=License.Status.PENDING,
        )
        return invoice, licence

    def test_a_paid_club_invoice_is_credited_and_refunded_without_activating_a_licence(self):
        invoice, licence = self._paid_invoice()
        credited = self.client.post(
            f"/api/club-invoices/{invoice.id}/credit-note/",
            {"amount": "120.00", "reason": "The family left"},
            format="json",
        )
        self.assertEqual(credited.status_code, 200, getattr(credited, "data", None))
        self.assertEqual(credited.data["status"], Invoice.Status.PAID)
        self.assertEqual(credited.data["refund_due"], "120.00")
        self.assertEqual(credited.data["outstanding"], "0.00")
        note = CreditNote.objects.get(invoice=invoice)
        year = timezone.localdate().year
        self.assertRegex(note.credit_number, rf"^CN-(?:LTF|C\d+)-{year}-\d+$")
        licence.refresh_from_db()
        self.assertEqual(licence.status, License.Status.PENDING)
        self.assertTrue(FinanceAuditLog.objects.filter(action="invoice.credited", invoice=invoice).exists())

        too_much = self.client.post(
            f"/api/club-invoices/{invoice.id}/credit-note/",
            {"amount": "0.01", "reason": "Too much"},
            format="json",
        )
        self.assertEqual(too_much.status_code, 400)
        self.assertEqual(too_much.data["detail"], "credit_exceeds_invoice")

        refunded = self.client.post(
            f"/api/club-invoices/{invoice.id}/refunds/",
            {
                "amount": "120.00",
                "method": "bank_transfer",
                "refunded_on": "2026-12-08",
                "reference": "BANK-1",
            },
            format="json",
        )
        self.assertEqual(refunded.status_code, 200, getattr(refunded, "data", None))
        self.assertEqual(refunded.data["refund_due"], "0.00")
        self.assertEqual(refunded.data["refunds"][0]["status"], Refund.Status.COMPLETED)
        self.assertEqual(refunded.data["refunds"][0]["refunded_on"], "2026-12-08")
        invoice.order.refresh_from_db()
        self.assertEqual(invoice.order.status, Order.Status.REFUNDED)
        licence.refresh_from_db()
        self.assertEqual(licence.status, License.Status.PENDING)
        self.assertTrue(FinanceAuditLog.objects.filter(action="invoice.refund_recorded", invoice=invoice).exists())

        extra = self.client.post(
            f"/api/club-invoices/{invoice.id}/refunds/",
            {"amount": "0.01", "method": "cash", "refunded_on": "2026-12-08"},
            format="json",
        )
        self.assertEqual(extra.status_code, 400)
        self.assertEqual(extra.data["detail"], "refund_exceeds_paid")

        card = self.client.post(
            f"/api/club-invoices/{invoice.id}/refunds/",
            {"amount": "0.01", "method": "card", "refunded_on": "2026-12-08"},
            format="json",
        )
        self.assertEqual(card.status_code, 400)
        self.assertEqual(card.data["detail"], "refund_not_card")

    def test_federation_finance_records_the_refund_and_a_club_officer_cannot(self):
        invoice, _licence = self._paid_invoice(Order.Ledger.FEDERATION)
        self.client.force_authenticate(self.finance)
        credited = self.client.post(
            f"/api/invoices/{invoice.id}/credit-note/",
            {"amount": "50.00", "reason": "Partial"},
            format="json",
        )
        self.assertEqual(credited.status_code, 200, getattr(credited, "data", None))
        self.assertEqual(credited.data["refund_due"], "50.00")
        self.assertEqual(credited.data["status"], Invoice.Status.PAID)
        self.client.force_authenticate(self.club_admin)
        refused = self.client.post(
            f"/api/invoices/{invoice.id}/refunds/",
            {"amount": "50.00", "method": "cash", "refunded_on": "2026-12-08"},
            format="json",
        )
        self.assertEqual(refused.status_code, 403)
        self.client.force_authenticate(self.finance)
        recorded = self.client.post(
            f"/api/invoices/{invoice.id}/refunds/",
            {"amount": "50.00", "method": "cash", "refunded_on": "2026-12-08"},
            format="json",
        )
        self.assertEqual(recorded.status_code, 200, getattr(recorded, "data", None))
        self.assertEqual(recorded.data["refund_due"], "0.00")
        invoice.order.refresh_from_db()
        self.assertEqual(invoice.order.status, Order.Status.REFUNDED)

    def test_a_partial_refund_leaves_the_cancelled_order_and_the_rest_due(self):
        invoice, licence = self._paid_invoice()
        cancelled = self.client.post(
            f"/api/club-invoices/{invoice.id}/cancel/",
            {"reason": "The family left"},
            format="json",
        )
        self.assertEqual(cancelled.status_code, 200, getattr(cancelled, "data", None))
        self.assertEqual(cancelled.data["status"], Invoice.Status.VOID)
        self.assertEqual(cancelled.data["refund_due"], "120.00")
        invoice.order.refresh_from_db()
        self.assertEqual(invoice.order.status, Order.Status.CANCELLED)
        partial = self.client.post(
            f"/api/club-invoices/{invoice.id}/refunds/",
            {"amount": "40.00", "method": "cash", "refunded_on": "2026-12-08"},
            format="json",
        )
        self.assertEqual(partial.status_code, 200, getattr(partial, "data", None))
        self.assertEqual(partial.data["refund_due"], "80.00")
        invoice.order.refresh_from_db()
        self.assertEqual(invoice.order.status, Order.Status.CANCELLED)
        licence.refresh_from_db()
        self.assertEqual(licence.status, License.Status.PENDING)
        rest = self.client.post(
            f"/api/club-invoices/{invoice.id}/refunds/",
            {"amount": "80.00", "method": "bank_transfer", "refunded_on": "2026-12-08"},
            format="json",
        )
        self.assertEqual(rest.status_code, 200, getattr(rest, "data", None))
        self.assertEqual(rest.data["refund_due"], "0.00")
        invoice.order.refresh_from_db()
        self.assertEqual(invoice.order.status, Order.Status.REFUNDED)
