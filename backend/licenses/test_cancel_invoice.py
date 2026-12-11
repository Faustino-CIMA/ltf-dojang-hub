"""Cancel an unpaid issued invoice. Example Dojang, no real people."""

from datetime import date, datetime, timedelta
from decimal import Decimal

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from clubmgmt.models import Committee, CommitteeMandate
from clubs.models import Club
from licenses.models import CreditNote, FinanceAuditLog, Invoice, License, LicenseType, Order, OrderItem, Payment
from members.models import Member
from modules.codes import build_payload, sign_payload
from modules.entitlements import install_id_str, redeem_product_code, set_club_assignment
from modules.registry import CLUB_MANAGEMENT_MODULE_ID

ISSUED_ON = timezone.make_aware(datetime(2026, 12, 8, 12, 0))


def _invoice(club, ledger, *, status=Invoice.Status.ISSUED, total="120.00", issued_at=ISSUED_ON):
    order = Order.objects.create(
        club=club,
        ledger=ledger,
        status=Order.Status.PENDING,
        currency="EUR",
        subtotal=Decimal(total),
        tax_total=Decimal("0.00"),
        total=Decimal(total),
    )
    return Invoice.objects.create(
        order=order,
        club=club,
        status=status,
        currency="EUR",
        subtotal=Decimal(total),
        tax_total=Decimal("0.00"),
        total=Decimal(total),
        issued_at=issued_at,
    )


@override_settings(DEBUG=True, MODULE_CODE_PUBLIC_KEY="", MODULE_CODE_PRIVATE_KEY="")
class CancelUnpaidInvoiceTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(
            username="cancel-owner", password="pass12345", role=User.Roles.LTF_ADMIN
        )
        self.finance = User.objects.create_user(
            username="cancel-finance", password="pass12345", role=User.Roles.LTF_FINANCE
        )
        self.club_admin = User.objects.create_user(
            username="cancel-admin", password="pass12345", role=User.Roles.CLUB_ADMIN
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
        token = sign_payload(
            build_payload(module_ids=[CLUB_MANAGEMENT_MODULE_ID], install_id=install_id_str())
        )
        redeem_product_code(token)
        set_club_assignment(
            club=self.club, module_id=CLUB_MANAGEMENT_MODULE_ID, enabled=True, user=self.owner
        )
        self.license_type = LicenseType.objects.create(name="Year licence", code="year-licence")

    def _mandate(self, role):
        committee = Committee.objects.create(club=self.club, scope=Committee.Scope.CLUB, name="Board")
        CommitteeMandate.objects.create(
            committee=committee,
            role=role,
            member=self.member,
            started_on=date.today() - timedelta(days=10),
        )

    def test_club_officer_cancels_an_unpaid_invoice_without_activating_a_licence(self):
        invoice = _invoice(self.club, Order.Ledger.CLUB)
        number = invoice.invoice_number
        licence = License.objects.create(
            member=self.child,
            club=self.club,
            license_type=self.license_type,
            year=2026,
            status=License.Status.PENDING,
        )
        OrderItem.objects.create(
            order=invoice.order,
            license=licence,
            description="Membership 2026 — KELLER Max",
            price_snapshot=Decimal("120.00"),
            quantity=1,
        )
        Payment.objects.create(
            invoice=invoice,
            order=invoice.order,
            amount=Decimal("120.00"),
            currency="EUR",
            status=Payment.Status.PENDING,
        )
        self._mandate(CommitteeMandate.Role.TREASURER)
        self.client.force_authenticate(self.club_admin)
        response = self.client.post(
            f"/api/club-invoices/{invoice.id}/cancel/",
            {"reason": "The family left the club"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, getattr(response, "data", None))
        self.assertEqual(response.data["status"], Invoice.Status.VOID)
        self.assertEqual(response.data["invoice_number"], number)
        self.assertEqual(response.data["credited_total"], "120.00")
        self.assertEqual(response.data["outstanding"], "0.00")
        note = CreditNote.objects.get(invoice=invoice)
        year = timezone.localdate().year
        self.assertRegex(note.credit_number, rf"^CN-(?:LTF|C\d+)-{year}-\d+$")
        self.assertEqual(note.amount, Decimal("120.00"))
        self.assertEqual(note.reason, "The family left the club")
        invoice.order.refresh_from_db()
        self.assertEqual(invoice.order.status, Order.Status.CANCELLED)
        self.assertEqual(invoice.order.order_number[:4], "ORD-")
        licence.refresh_from_db()
        self.assertEqual(licence.status, License.Status.PENDING)
        self.assertEqual(
            Payment.objects.get(invoice=invoice).status,
            Payment.Status.CANCELLED,
        )
        self.assertTrue(
            FinanceAuditLog.objects.filter(invoice=invoice, action="invoice.cancelled").exists()
        )
        self.assertFalse(
            FinanceAuditLog.objects.filter(invoice=invoice, action="invoice.credited").exists()
        )
        again = self.client.post(
            f"/api/club-invoices/{invoice.id}/cancel/",
            {"reason": "Again"},
            format="json",
        )
        self.assertEqual(again.status_code, 400)
        self.assertEqual(again.data["detail"], "invoice_already_void")
        self.assertEqual(CreditNote.objects.filter(invoice=invoice).count(), 1)

    def test_paid_and_draft_invoices_are_refused_and_the_wrong_desk_is_forbidden(self):
        issued = _invoice(self.club, Order.Ledger.CLUB)
        self.client.force_authenticate(self.club_admin)
        missing_role = self.client.post(
            f"/api/club-invoices/{issued.id}/cancel/",
            {"reason": "Left"},
            format="json",
        )
        self.assertEqual(missing_role.status_code, 403)
        self._mandate(CommitteeMandate.Role.COMMITTEE_MEMBER)
        committee = self.client.post(
            f"/api/club-invoices/{issued.id}/cancel/",
            {"reason": "Left"},
            format="json",
        )
        self.assertEqual(committee.status_code, 403)
        CommitteeMandate.objects.all().delete()
        self._mandate(CommitteeMandate.Role.TREASURER)

        paid = _invoice(self.club, Order.Ledger.CLUB)
        Payment.objects.create(
            invoice=paid,
            order=paid.order,
            amount=Decimal("40.00"),
            currency="EUR",
            status=Payment.Status.PAID,
            paid_at=timezone.now(),
        )
        partly = self.client.post(
            f"/api/club-invoices/{paid.id}/cancel/",
            {"reason": "Left"},
            format="json",
        )
        self.assertEqual(partly.status_code, 200, getattr(partly, "data", None))
        self.assertEqual(partly.data["status"], Invoice.Status.VOID)
        paid.order.refresh_from_db()
        self.assertEqual(paid.order.status, Order.Status.CANCELLED)
        self.assertEqual(paid.refunds.count(), 0)
        self.assertEqual(partly.data["refund_due"], "40.00")

        settled = _invoice(self.club, Order.Ledger.CLUB, status=Invoice.Status.PAID)
        settled_response = self.client.post(
            f"/api/club-invoices/{settled.id}/cancel/",
            {"reason": "Left"},
            format="json",
        )
        self.assertEqual(settled_response.status_code, 200, getattr(settled_response, "data", None))
        self.assertEqual(settled_response.data["status"], Invoice.Status.VOID)
        settled.order.refresh_from_db()
        self.assertEqual(settled.order.status, Order.Status.CANCELLED)

        draft = _invoice(self.club, Order.Ledger.CLUB, status=Invoice.Status.DRAFT, issued_at=None)
        draft_response = self.client.post(
            f"/api/club-invoices/{draft.id}/cancel/",
            {"reason": "Left"},
            format="json",
        )
        self.assertEqual(draft_response.status_code, 400)
        self.assertEqual(draft_response.data["detail"], "invoice_not_issued")
        self.assertTrue(Invoice.objects.filter(pk=draft.id).exists())

        blank = self.client.post(f"/api/club-invoices/{issued.id}/cancel/", {"reason": "  "}, format="json")
        self.assertEqual(blank.status_code, 400)
        self.assertEqual(blank.data["detail"], "reason_required")

        self.client.force_authenticate(self.finance)
        finance_on_club = self.client.post(
            f"/api/club-invoices/{issued.id}/cancel/",
            {"reason": "Left"},
            format="json",
        )
        self.assertEqual(finance_on_club.status_code, 403)

        federation = _invoice(self.club, Order.Ledger.FEDERATION)
        self.client.force_authenticate(self.club_admin)
        club_on_federation = self.client.post(
            f"/api/invoices/{federation.id}/cancel/",
            {"reason": "Left"},
            format="json",
        )
        self.assertEqual(club_on_federation.status_code, 403)
        self.client.force_authenticate(self.finance)
        cancelled = self.client.post(
            f"/api/invoices/{federation.id}/cancel/",
            {"reason": "The club withdrew"},
            format="json",
        )
        self.assertEqual(cancelled.status_code, 200, getattr(cancelled, "data", None))
        self.assertEqual(cancelled.data["status"], Invoice.Status.VOID)
        federation.order.refresh_from_db()
        self.assertEqual(federation.order.status, Order.Status.CANCELLED)
        self.assertTrue(cancelled.data["credit_notes"][0]["credit_number"].startswith("CN-"))
