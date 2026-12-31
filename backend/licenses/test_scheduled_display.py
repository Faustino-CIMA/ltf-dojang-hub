"""A paid license that starts later is scheduled. It is not a stuck order."""

from datetime import timedelta
from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from clubs.models import Club
from licenses.models import License, LicenseType, Order, OrderItem
from members.models import Member


class ScheduledLicenseDisplayTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.today = timezone.localdate()
        self.owner = User.objects.create_user(
            username="scheduled-owner",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.finance = User.objects.create_user(
            username="scheduled-finance",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
        )
        self.club = Club.objects.create(name="Example Dojang", created_by=self.owner)
        self.member = Member.objects.create(
            club=self.club,
            first_name="Lea",
            last_name="Keller",
            sex="F",
            email="lea.keller@example.test",
            ltf_licenseid="LTF-0099",
        )
        self.license_type = LicenseType.objects.create(name="Annual", code="scheduled-annual")

    def _license(self, *, year: int, paid: bool):
        order = Order.objects.create(
            club=self.club,
            member=self.member,
            ledger=Order.Ledger.FEDERATION,
            status=Order.Status.PAID if paid else Order.Status.PENDING,
            currency="EUR",
            subtotal=Decimal("10.00"),
            tax_total=Decimal("0.00"),
            total=Decimal("10.00"),
        )
        license_record = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=year,
            status=License.Status.PENDING,
        )
        OrderItem.objects.create(
            order=order,
            license=license_record,
            description="Year licence",
            price_snapshot=Decimal("10.00"),
            quantity=1,
        )
        return order, license_record

    def test_future_paid_license_is_scheduled_and_not_an_action(self):
        future_year = self.today.year + 1
        future_order, future_license = self._license(year=future_year, paid=True)
        stuck_order, stuck_license = self._license(year=self.today.year, paid=True)
        unpaid_order, unpaid_license = self._license(year=future_year, paid=False)
        self.assertGreater(future_license.start_date, self.today)
        self.assertLessEqual(stuck_license.start_date, self.today)

        self.client.force_authenticate(self.owner)
        future = self.client.get(f"/api/licenses/{future_license.id}/")
        stuck = self.client.get(f"/api/licenses/{stuck_license.id}/")
        unpaid = self.client.get(f"/api/licenses/{unpaid_license.id}/")
        self.assertEqual(future.status_code, 200)
        self.assertEqual(future.data["status"], "pending")
        self.assertEqual(future.data["display_status"], "scheduled")
        self.assertEqual(future.data["scheduled_activation_date"], future_license.start_date.isoformat())
        self.assertEqual(stuck.data["display_status"], "pending")
        self.assertIsNone(stuck.data["scheduled_activation_date"])
        self.assertEqual(unpaid.data["status"], "pending")
        self.assertEqual(unpaid.data["display_status"], "pending")

        self.client.force_authenticate(self.finance)
        listed = self.client.get("/api/orders/?issue=paid_pending_licenses")
        self.assertEqual(listed.status_code, 200)
        ids = {row["id"] for row in listed.data["results"]} if isinstance(listed.data, dict) else {row["id"] for row in listed.data}
        self.assertIn(stuck_order.id, ids)
        self.assertNotIn(future_order.id, ids)
        self.assertNotIn(unpaid_order.id, ids)
        stuck_row = next(
            row
            for row in (listed.data["results"] if isinstance(listed.data, dict) else listed.data)
            if row["id"] == stuck_order.id
        )
        self.assertEqual(stuck_row["stuck_license_reasons"][0]["code"], "could_not_activate")

        cache.clear()
        overview = self.client.get("/api/dashboard/overview/ltf-finance/")
        self.assertEqual(overview.status_code, 200)
        queue = {item["key"]: item for item in overview.data["action_queue"]}
        self.assertEqual(queue["paid_orders_with_pending_licenses"]["count"], 1)
        scheduled = overview.data["scheduled_licenses"]
        self.assertEqual(scheduled["count"], 1)
        self.assertEqual(scheduled["by_year"], [{"year": future_year, "count": 1}])
        self.assertEqual(scheduled["path"], "/dashboard/ltf-finance/orders?issue=scheduled_licenses")

        scheduled_orders = self.client.get(
            "/api/orders/?issue=scheduled_licenses",
            HTTP_X_DESK="ltf_finance",
        )
        self.assertEqual(scheduled_orders.status_code, 200)
        scheduled_ids = (
            {row["id"] for row in scheduled_orders.data["results"]}
            if isinstance(scheduled_orders.data, dict)
            else {row["id"] for row in scheduled_orders.data}
        )
        self.assertEqual(scheduled_ids, {future_order.id})

        finance_licenses = self.client.get(
            "/api/licenses/?display_status=scheduled",
            HTTP_X_DESK="ltf_finance",
        )
        self.assertEqual(finance_licenses.status_code, 200)
        finance_rows = (
            finance_licenses.data["results"]
            if isinstance(finance_licenses.data, dict)
            else finance_licenses.data
        )
        self.assertEqual([row["id"] for row in finance_rows], [future_license.id])

        self.client.force_authenticate(self.owner)
        only_scheduled = self.client.get("/api/licenses/?display_status=scheduled")
        self.assertEqual(only_scheduled.status_code, 200)
        shown = only_scheduled.data["results"] if isinstance(only_scheduled.data, dict) else only_scheduled.data
        self.assertEqual([row["id"] for row in shown], [future_license.id])

    def test_a_license_that_starts_today_stays_pending(self):
        order, license_record = self._license(year=self.today.year, paid=True)
        if license_record.start_date > self.today:
            license_record.start_date = self.today
            license_record.end_date = self.today + timedelta(days=30)
            license_record.save(update_fields=["start_date", "end_date", "updated_at"])
        self.client.force_authenticate(self.owner)
        response = self.client.get(f"/api/licenses/{license_record.id}/")
        self.assertEqual(response.data["display_status"], "pending")
        self.client.force_authenticate(self.finance)
        listed = self.client.get("/api/orders/?issue=paid_pending_licenses")
        ids = {row["id"] for row in listed.data["results"]} if isinstance(listed.data, dict) else {row["id"] for row in listed.data}
        self.assertIn(order.id, ids)
