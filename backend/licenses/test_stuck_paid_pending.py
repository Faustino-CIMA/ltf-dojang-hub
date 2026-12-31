"""A paid license that should already be active stays on the Finance stuck list with a reason."""

from datetime import date, timedelta
from decimal import Decimal

from django.core.cache import cache
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from accounts.models import User
from clubs.models import Club
from licenses.models import Invoice, License, LicenseType, Order, OrderItem, Payment
from licenses.tasks import activate_eligible_paid_licenses
from members.models import Member


class StuckPaidPendingOrderTests(APITestCase):
    def setUp(self):
        self.today = timezone.localdate()
        self.owner = User.objects.create_user(
            username="stuck-owner",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.finance = User.objects.create_user(
            username="stuck-finance",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
        )
        self.club = Club.objects.create(name="Stuck Dojang", created_by=self.owner)
        self.member = Member.objects.create(
            club=self.club,
            first_name="Lea",
            last_name="Keller",
            sex="F",
            email="lea.keller.stuck@example.test",
            ltf_licenseid="LTF-0199",
        )
        self.annual = LicenseType.objects.create(
            name="Annual",
            code="stuck-annual",
            exclusivity_group="primary",
        )
        self.semi = LicenseType.objects.create(
            name="Semi",
            code="stuck-semi",
            exclusivity_group="primary",
        )

    def _auth(self, user, desk):
        token, _created = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}", HTTP_X_DESK=desk)

    def _paid_pending(self, license_type, *, year=None, start=None, end=None, member=None):
        member = member or self.member
        year = year or self.today.year
        order = Order.objects.create(
            club=self.club,
            member=member,
            ledger=Order.Ledger.FEDERATION,
            status=Order.Status.PAID,
            currency="EUR",
            subtotal=Decimal("30.00"),
            tax_total=Decimal("0.00"),
            total=Decimal("30.00"),
        )
        license_record = License.objects.create(
            member=member,
            club=self.club,
            license_type=license_type,
            year=year,
            start_date=start or date(year, 1, 1),
            end_date=end or date(year, 12, 31),
            status=License.Status.PENDING,
        )
        OrderItem.objects.create(
            order=order,
            license=license_record,
            description=f"{license_type.name} license",
            price_snapshot=Decimal("30.00"),
            quantity=1,
        )
        invoice = Invoice.objects.create(
            order=order,
            club=self.club,
            member=member,
            status=Invoice.Status.PAID,
            currency="EUR",
            subtotal=Decimal("30.00"),
            tax_total=Decimal("0.00"),
            total=Decimal("30.00"),
            issued_at=timezone.now(),
            paid_at=timezone.now(),
        )
        Payment.objects.create(
            invoice=invoice,
            order=order,
            amount=Decimal("30.00"),
            currency="EUR",
            status=Payment.Status.PAID,
            paid_at=timezone.now(),
        )
        return order, license_record, invoice

    def _listed_ids(self):
        listed = self.client.get("/api/orders/?issue=paid_pending_licenses")
        self.assertEqual(listed.status_code, 200, listed.data)
        rows = listed.data["results"] if isinstance(listed.data, dict) else listed.data
        return {row["id"]: row for row in rows}

    def test_a_2027_scheduled_license_is_absent_from_the_stuck_list(self):
        future_year = self.today.year + 1
        future_order, _license, _invoice = self._paid_pending(
            self.annual,
            year=future_year,
            start=date(future_year, 1, 1),
            end=date(future_year, 12, 31),
        )
        stuck_order, stuck_license, _invoice = self._paid_pending(self.annual)
        self._auth(self.finance, "ltf_finance")
        listed = self._listed_ids()
        self.assertNotIn(future_order.id, listed)
        self.assertIn(stuck_order.id, listed)
        reasons = listed[stuck_order.id]["stuck_license_reasons"]
        self.assertEqual(len(reasons), 1)
        self.assertEqual(reasons[0]["license_id"], stuck_license.id)
        self.assertEqual(reasons[0]["code"], "could_not_activate")

    def test_a_current_year_license_blocked_by_an_active_semi_is_listed_with_that_reason(self):
        License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.semi,
            year=self.today.year,
            start_date=date(self.today.year, 1, 1),
            end_date=date(self.today.year, 12, 31),
            status=License.Status.ACTIVE,
        )
        order, license_record, _invoice = self._paid_pending(self.annual)
        self._auth(self.finance, "ltf_finance")
        listed = self._listed_ids()
        self.assertIn(order.id, listed)
        reasons = listed[order.id]["stuck_license_reasons"]
        self.assertEqual(len(reasons), 1)
        self.assertEqual(reasons[0]["license_id"], license_record.id)
        self.assertEqual(reasons[0]["code"], "blocked_by_active")
        self.assertEqual(reasons[0]["conflicting_license_name"], "Semi")
        self.assertEqual(reasons[0]["conflicting_license_year"], self.today.year)
        self.assertEqual(reasons[0]["member_name"], "KELLER Lea")

        detail = self.client.get(f"/api/orders/{order.id}/")
        self.assertEqual(detail.status_code, 200, detail.data)
        self.assertEqual(detail.data["stuck_license_reasons"][0]["code"], "blocked_by_active")

        cache.clear()
        overview = self.client.get("/api/dashboard/overview/ltf-finance/")
        queue = {item["key"]: item for item in overview.data["action_queue"]}
        self.assertEqual(queue["paid_orders_with_pending_licenses"]["count"], 1)

    def test_an_open_cancellation_is_excluded_and_its_notice_stays(self):
        order, license_record, invoice = self._paid_pending(self.annual)
        self._auth(self.owner, "ltf_admin")
        created = self.client.post(
            "/api/license-cancellations/",
            {"license_ids": [license_record.id], "reason": "Wrong type"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.data)

        self._auth(self.finance, "ltf_finance")
        listed = self._listed_ids()
        self.assertNotIn(order.id, listed)

        cache.clear()
        overview = self.client.get("/api/dashboard/overview/ltf-finance/")
        queue = {item["key"]: item for item in overview.data["action_queue"]}
        self.assertEqual(queue["paid_orders_with_pending_licenses"]["count"], 0)

        notices = self.client.get("/api/notices/")
        self.assertEqual(notices.status_code, 200, notices.data)
        cancellation_notices = [row for row in notices.data if row.get("key") == "license_cancellation"]
        self.assertEqual(len(cancellation_notices), 1)
        self.assertEqual(cancellation_notices[0]["invoice_number"], invoice.invoice_number)
        stuck_notices = [row for row in notices.data if row.get("key") == "paid_orders_with_pending_licenses"]
        self.assertEqual(stuck_notices, [])

    def test_a_declined_cancellation_returns_a_still_pending_due_license_to_the_list(self):
        License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.semi,
            year=self.today.year,
            start_date=date(self.today.year, 1, 1),
            end_date=date(self.today.year, 12, 31),
            status=License.Status.ACTIVE,
        )
        order, license_record, _invoice = self._paid_pending(self.annual)
        self._auth(self.owner, "ltf_admin")
        created = self.client.post(
            "/api/license-cancellations/",
            {"license_ids": [license_record.id], "reason": "Keep Semi"},
            format="json",
        )
        request_id = created.data["requests"][0]["id"]

        self._auth(self.finance, "ltf_finance")
        self.assertNotIn(order.id, self._listed_ids())
        declined = self.client.post(
            f"/api/license-cancellations/{request_id}/decline/",
            {"reason": "Keep the Annual pending"},
            format="json",
        )
        self.assertEqual(declined.status_code, 200, declined.data)
        listed = self._listed_ids()
        self.assertIn(order.id, listed)
        self.assertEqual(listed[order.id]["stuck_license_reasons"][0]["code"], "blocked_by_active")
        license_record.refresh_from_db()
        self.assertEqual(license_record.status, License.Status.PENDING)

    def test_an_ended_license_year_is_listed_with_the_year_ended_reason(self):
        ended_year = self.today.year - 1
        order, license_record, _invoice = self._paid_pending(
            self.annual,
            year=ended_year,
            start=date(ended_year, 1, 1),
            end=date(ended_year, 12, 31),
        )
        self.assertLess(license_record.end_date, self.today)
        self._auth(self.finance, "ltf_finance")
        listed = self._listed_ids()
        self.assertIn(order.id, listed)
        reasons = listed[order.id]["stuck_license_reasons"]
        self.assertEqual(reasons[0]["code"], "year_ended")
        self.assertEqual(reasons[0]["license_id"], license_record.id)

    def test_the_hourly_task_skips_a_license_with_an_open_cancellation_request(self):
        order, license_record, _invoice = self._paid_pending(
            self.annual,
            start=self.today,
            end=self.today + timedelta(days=30),
        )
        self._auth(self.owner, "ltf_admin")
        created = self.client.post(
            "/api/license-cancellations/",
            {"license_ids": [license_record.id], "reason": "Hold activation"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.data)
        activated = activate_eligible_paid_licenses()
        license_record.refresh_from_db()
        self.assertEqual(activated, 0)
        self.assertEqual(license_record.status, License.Status.PENDING)
        self.assertEqual(order.status, Order.Status.PAID)
