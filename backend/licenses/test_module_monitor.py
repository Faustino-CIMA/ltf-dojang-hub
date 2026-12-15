from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from clubs.models import Club
from events.models import Event
from modules.codes import build_payload, sign_payload
from modules.entitlements import install_id_str, redeem_product_code, set_club_assignment
from modules.registry import CLUB_MANAGEMENT_MODULE_ID, COMPETITION_MODULE_ID, EVENT_CALENDAR_MODULE_ID

from .models import ClubFeePrice, ClubFeeType, FinanceAuditLog, Invoice, ModulePurchase, Order, OrderItem, Payment, Refund
from .module_policy import module_writes_allowed


class ModuleMonitorTests(APITestCase):
    def setUp(self):
        self.finance = User.objects.create_user(
            username="monitor-finance", password="pass12345", role=User.Roles.LTF_FINANCE
        )
        self.club_admin = User.objects.create_user(
            username="monitor-club", password="pass12345", role=User.Roles.CLUB_ADMIN
        )
        self.club = Club.objects.create(name="Example Dojang", created_by=self.finance, is_active=True)
        self.club.admins.add(self.club_admin)
        token = sign_payload(
            build_payload(
                module_ids=[CLUB_MANAGEMENT_MODULE_ID, COMPETITION_MODULE_ID, EVENT_CALENDAR_MODULE_ID],
                install_id=install_id_str(),
            )
        )
        redeem_product_code(token, user=self.finance)
        self.today = timezone.localdate()
        self.fee = ClubFeeType.objects.create(
            name="Club management",
            code="monitor-mgmt",
            module_id=CLUB_MANAGEMENT_MODULE_ID,
            cadence=ClubFeeType.Cadence.ANNUAL,
        )
        ClubFeePrice.objects.create(
            fee_type=self.fee,
            amount=Decimal("80.00"),
            currency="EUR",
            effective_from=self.today - timedelta(days=5),
        )
        self.client.force_authenticate(user=self.finance)

    def _purchase(self, *, ends_in, status_name=ModulePurchase.Status.ACTIVE, with_invoice=False):
        purchase = ModulePurchase.objects.create(
            club=self.club,
            fee_type=self.fee,
            module_ids=[CLUB_MANAGEMENT_MODULE_ID],
            description="Club management",
            price_snapshot=Decimal("80.00"),
            status=status_name,
            activated_at=timezone.now() if status_name == ModulePurchase.Status.ACTIVE else None,
            ends_at=self.today + timedelta(days=ends_in) if ends_in is not None else None,
        )
        if with_invoice:
            order = Order.objects.create(
                club=self.club,
                ledger=Order.Ledger.FEDERATION,
                status=Order.Status.PENDING,
                currency="EUR",
                subtotal=Decimal("80.00"),
                total=Decimal("80.00"),
            )
            item = OrderItem.objects.create(
                order=order,
                fee_type=self.fee,
                description="Club management",
                billing_club=self.club,
                price_snapshot=Decimal("80.00"),
                quantity=1,
                charged_amount=Decimal("80.00"),
            )
            invoice = Invoice.objects.create(
                order=order,
                club=self.club,
                status=Invoice.Status.ISSUED,
                currency="EUR",
                subtotal=Decimal("80.00"),
                total=Decimal("80.00"),
                issued_at=timezone.now() - timedelta(days=4),
            )
            purchase.order_item = item
            purchase.save(update_fields=["order_item"])
            return purchase, invoice
        return purchase, None

    def test_monitor_counts_each_status_and_filters_by_club(self):
        self._purchase(ends_in=200)
        self._purchase(ends_in=10)
        self._purchase(ends_in=-10)
        self._purchase(ends_in=-40)
        self._purchase(ends_in=None, status_name=ModulePurchase.Status.PENDING, with_invoice=True)
        listed = self.client.get("/api/module-monitor/")
        self.assertEqual(listed.status_code, status.HTTP_200_OK, listed.content)
        self.assertEqual(listed.data["counts"]["active"], 1)
        self.assertEqual(listed.data["counts"]["renewing"], 1)
        self.assertEqual(listed.data["counts"]["grace"], 1)
        self.assertEqual(listed.data["counts"]["readonly"], 1)
        self.assertEqual(listed.data["counts"]["unpaid"], 1)
        searched = self.client.get("/api/module-monitor/", {"q": "example", "status": "grace"})
        self.assertEqual(len(searched.data["rows"]), 1)
        self.assertEqual(searched.data["rows"][0]["status"], "grace")
        self.assertEqual(searched.data["rows"][0]["next_amount"], "80.00")
        self.client.force_authenticate(user=self.club_admin)
        refused = self.client.get("/api/module-monitor/")
        self.assertEqual(refused.status_code, status.HTTP_403_FORBIDDEN)

    @patch("licenses.tasks.send_invoice_email.delay")
    def test_mark_paid_uses_the_shared_activation_path(self, _email):
        purchase, invoice = self._purchase(ends_in=None, status_name=ModulePurchase.Status.PENDING, with_invoice=True)
        missing = self.client.post("/api/module-monitor/mark-paid/", {"invoice_id": invoice.id}, format="json")
        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST)
        paid = self.client.post(
            "/api/module-monitor/mark-paid/",
            {"invoice_id": invoice.id, "reason": "Bank transfer arrived."},
            format="json",
        )
        self.assertEqual(paid.status_code, status.HTTP_200_OK, paid.content)
        invoice.refresh_from_db()
        purchase.refresh_from_db()
        self.assertEqual(invoice.status, Invoice.Status.PAID)
        self.assertEqual(purchase.status, ModulePurchase.Status.ACTIVE)
        self.assertIsNotNone(purchase.ends_at)
        self.assertTrue(
            FinanceAuditLog.objects.filter(action="module.mark_paid", metadata__reason="Bank transfer arrived.").exists()
        )
        self.client.force_authenticate(user=self.club_admin)
        again = self.client.post(
            "/api/module-monitor/mark-paid/",
            {"invoice_id": invoice.id, "reason": "No."},
            format="json",
        )
        self.assertEqual(again.status_code, status.HTTP_403_FORBIDDEN)

    def test_free_grant_extends_and_records_the_reason(self):
        granted = self.client.post(
            "/api/module-monitor/grant/",
            {"club_id": self.club.id, "module_id": CLUB_MANAGEMENT_MODULE_ID, "reason": "Courtesy year."},
            format="json",
        )
        self.assertEqual(granted.status_code, status.HTTP_201_CREATED, granted.content)
        purchase = ModulePurchase.objects.get(pk=granted.data["purchase_id"])
        self.assertEqual(purchase.status, ModulePurchase.Status.ACTIVE)
        self.assertTrue(
            FinanceAuditLog.objects.filter(action="module.free_grant", metadata__reason="Courtesy year.").exists()
        )
        self.client.force_authenticate(user=self.club_admin)
        refused = self.client.post(
            "/api/module-monitor/grant/",
            {"club_id": self.club.id, "module_id": CLUB_MANAGEMENT_MODULE_ID, "reason": "No."},
            format="json",
        )
        self.assertEqual(refused.status_code, status.HTTP_403_FORBIDDEN)

    @patch("licenses.finance_mail.send_credit_note_email")
    def test_cancel_unpaid_and_record_a_manual_refund(self, _mail):
        _pending, invoice = self._purchase(ends_in=None, status_name=ModulePurchase.Status.PENDING, with_invoice=True)
        cancelled = self.client.post(
            "/api/module-monitor/cancel/",
            {"invoice_id": invoice.id, "reason": "Ordered by mistake."},
            format="json",
        )
        self.assertEqual(cancelled.status_code, status.HTTP_200_OK, cancelled.content)
        invoice.refresh_from_db()
        self.assertEqual(invoice.status, Invoice.Status.VOID)
        self.assertTrue(FinanceAuditLog.objects.filter(action="module.order_cancelled").exists())
        self.client.force_authenticate(user=self.club_admin)
        refused = self.client.post(
            "/api/module-monitor/cancel/",
            {"invoice_id": invoice.id, "reason": "No."},
            format="json",
        )
        self.assertEqual(refused.status_code, status.HTTP_403_FORBIDDEN)

    @patch("licenses.finance_mail.send_credit_note_email")
    @patch("licenses.tasks.send_invoice_email.delay")
    def test_paid_refund_is_manual_and_ends_the_period(self, _email, _mail):
        purchase, invoice = self._purchase(ends_in=None, status_name=ModulePurchase.Status.PENDING, with_invoice=True)
        paid = self.client.post(
            "/api/module-monitor/mark-paid/",
            {"invoice_id": invoice.id, "reason": "Transfer received."},
            format="json",
        )
        self.assertEqual(paid.status_code, status.HTTP_200_OK, paid.content)
        refunded = self.client.post(
            "/api/module-monitor/cancel/",
            {"invoice_id": invoice.id, "reason": "Club asked to stop."},
            format="json",
        )
        self.assertEqual(refunded.status_code, status.HTTP_200_OK, refunded.content)
        purchase.refresh_from_db()
        self.assertEqual(purchase.ends_at, self.today)
        refund = Refund.objects.get(invoice=invoice)
        self.assertEqual(refund.provider, Payment.Provider.MANUAL)
        self.assertEqual(refund.method, Payment.Method.BANK_TRANSFER)
        self.assertTrue(
            FinanceAuditLog.objects.filter(
                action="module.refund_recorded", metadata__reason="Club asked to stop."
            ).exists()
        )

    def test_read_only_blocks_club_writes_and_not_finance(self):
        self._purchase(ends_in=-40)
        ModulePurchase.objects.create(
            club=self.club,
            module_ids=[COMPETITION_MODULE_ID],
            description="Competition",
            price_snapshot=Decimal("0.00"),
            status=ModulePurchase.Status.ACTIVE,
            source=ModulePurchase.Source.LEGACY,
            ends_at=self.today - timedelta(days=40),
        )
        ModulePurchase.objects.create(
            club=self.club,
            module_ids=[EVENT_CALENDAR_MODULE_ID],
            description="Event calendar",
            price_snapshot=Decimal("0.00"),
            status=ModulePurchase.Status.ACTIVE,
            source=ModulePurchase.Source.LEGACY,
            ends_at=self.today - timedelta(days=40),
        )
        set_club_assignment(club=self.club, module_id=CLUB_MANAGEMENT_MODULE_ID, enabled=True, user=self.finance)
        set_club_assignment(club=self.club, module_id=COMPETITION_MODULE_ID, enabled=True, user=self.finance)
        set_club_assignment(club=self.club, module_id=EVENT_CALENDAR_MODULE_ID, enabled=True, user=self.finance)
        self.assertFalse(module_writes_allowed(self.club_admin, self.club.id, CLUB_MANAGEMENT_MODULE_ID))
        self.assertTrue(module_writes_allowed(self.finance, self.club.id, CLUB_MANAGEMENT_MODULE_ID))
        self.assertFalse(module_writes_allowed(self.club_admin, self.club.id, COMPETITION_MODULE_ID))
        self.assertFalse(module_writes_allowed(self.club_admin, self.club.id, EVENT_CALENDAR_MODULE_ID))
        self.client.force_authenticate(user=self.club_admin)
        refused = self.client.post(
            "/api/club-management/membership-fees/",
            {"club": self.club.id, "name": "Monthly", "amount": "25.00"},
            format="json",
        )
        self.assertEqual(refused.status_code, status.HTTP_403_FORBIDDEN)
        listing = self.client.get("/api/club-management/membership-fees/", {"club": self.club.id})
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        start = timezone.now() + timedelta(days=2)
        calendar = self.client.post(
            "/api/events/",
            {
                "title": "Open training",
                "description": "All belts",
                "kind": Event.Kind.CALENDAR,
                "owner_scope": Event.OwnerScope.CLUB,
                "club": self.club.id,
                "venue_name": "Example dojang",
                "starts_at": start.isoformat(),
                "ends_at": (start + timedelta(hours=2)).isoformat(),
                "all_day": False,
                "visibility": Event.Visibility.PUBLIC,
            },
            format="json",
        )
        self.assertEqual(calendar.status_code, status.HTTP_403_FORBIDDEN)
        calendar_list = self.client.get(f"/api/events/?scope=club&club={self.club.id}")
        self.assertEqual(calendar_list.status_code, status.HTTP_200_OK)
        team = self.client.post(
            "/api/club-management/teams/",
            {"club": self.club.id, "name": "Example squad"},
            format="json",
        )
        self.assertEqual(team.status_code, status.HTTP_403_FORBIDDEN)
        admin = User.objects.create_user(username="monitor-admin", password="pass12345", role=User.Roles.LTF_ADMIN)
        self.client.force_authenticate(user=admin)
        allowed = self.client.post(
            "/api/club-management/membership-fees/",
            {"club": self.club.id, "name": "Monthly", "amount": "25.00"},
            format="json",
        )
        self.assertEqual(allowed.status_code, status.HTTP_201_CREATED, allowed.content)
