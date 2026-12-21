"""Notices follow the active desk, not every desk the account can open."""

from datetime import date, timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import DeskGrant, User
from clubs.models import Club
from clubmgmt.models import BillingReminder
from members.models import AdminNotice, Member


class NoticeDeskScopeTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="notice-owner",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.user = User.objects.create_user(
            username="notice-both",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.finance = User.objects.create_user(
            username="notice-finance",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
        )
        self.club = Club.objects.create(name="Notice Club", created_by=self.owner)
        self.other = Club.objects.create(name="Other Notice Club", created_by=self.owner)
        self.club.admins.add(self.user)
        today = timezone.localdate()
        DeskGrant.objects.get_or_create(
            user=self.user,
            desk=DeskGrant.Desk.LTF_ADMIN,
            level=DeskGrant.Level.FULL,
            source=DeskGrant.Source.LEGACY,
            defaults={"valid_from": today - timedelta(days=1)},
        )
        self.member = Member.objects.create(
            club=self.club,
            first_name="Ada",
            last_name="Keller",
            date_of_birth=date(today.year - 12, 1, 1),
            is_competing=True,
            is_active=True,
        )
        BillingReminder.objects.create(
            club=self.club,
            member=self.member,
            due_on=today,
            status=BillingReminder.Status.PENDING,
        )
        AdminNotice.objects.create(kind=AdminNotice.Kind.FEE_REMINDER, club=self.club)
        AdminNotice.objects.create(
            kind=AdminNotice.Kind.PICTURE_REVIEW,
            club=self.club,
            member=self.member,
        )
        AdminNotice.objects.create(kind=AdminNotice.Kind.MEDICO_REMINDER, club=self.club)
        AdminNotice.objects.create(kind=AdminNotice.Kind.FEE_REMINDER, club=self.other)
        from members.test_verification import _open_grace

        _open_grace(self.user, self.finance, self.owner)
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def _kinds(self, desk: str):
        response = self.client.get("/api/notices/", HTTP_X_DESK=desk)
        self.assertEqual(response.status_code, 200, response.data)
        return response.data

    def test_club_admin_desk_sees_only_the_active_club(self):
        rows = self._kinds(f"club_admin:{self.club.id}")
        kinds = {row["kind"] for row in rows}
        self.assertIn("fee_reminder", kinds)
        self.assertIn("picture_review", kinds)
        self.assertIn("medico_reminder", kinds)
        self.assertTrue(all(row["club_id"] == self.club.id for row in rows))

    def test_ltf_admin_desk_hides_fee_reminders_and_keeps_photo_review(self):
        rows = self._kinds("ltf_admin")
        kinds = [row["kind"] for row in rows]
        self.assertNotIn("fee_reminder", kinds)
        self.assertIn("picture_review", kinds)
        self.assertIn("medico_reminder", kinds)

    def test_ltf_admin_hides_a_medico_reminder_when_no_competing_athlete_needs_it(self):
        self.member.is_competing = False
        self.member.save(update_fields=["is_competing"])
        rows = self._kinds("ltf_admin")
        self.assertNotIn("medico_reminder", [row["kind"] for row in rows])
        club_rows = self._kinds(f"club_admin:{self.club.id}")
        self.assertIn("medico_reminder", [row["kind"] for row in club_rows])

    def test_finance_desk_returns_prepaid_licenses_as_info(self):
        from decimal import Decimal

        from licenses.models import License, LicenseType, Order, OrderItem

        license_type = LicenseType.objects.create(name="Annual", code="notice-annual")
        order = Order.objects.create(
            club=self.club,
            member=self.member,
            ledger=Order.Ledger.FEDERATION,
            status=Order.Status.PAID,
            currency="EUR",
            subtotal=Decimal("10.00"),
            tax_total=Decimal("0.00"),
            total=Decimal("10.00"),
        )
        license_row = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=license_type,
            status=License.Status.PENDING,
            year=timezone.localdate().year + 1,
        )
        OrderItem.objects.create(
            order=order,
            license=license_row,
            description="Year licence",
            price_snapshot=Decimal("10.00"),
            quantity=1,
        )
        self.client.force_authenticate(user=self.finance)
        response = self.client.get("/api/notices/", HTTP_X_DESK="ltf_finance")
        self.assertEqual(response.status_code, 200, response.data)
        scheduled = [row for row in response.data if row.get("key") == "scheduled_licenses"]
        self.assertTrue(scheduled)
        self.assertEqual(scheduled[0]["severity"], "info")
        self.assertEqual(scheduled[0]["href"], "/dashboard/ltf-finance/orders?issue=scheduled_licenses")
