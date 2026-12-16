from datetime import date, datetime, timedelta
import hashlib
import hmac
import json
import time
from unittest.mock import patch
from decimal import Decimal
from urllib.error import URLError

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import User
from clubs.models import Club
from members.models import Member

from .models import (
    ClubFeePrice,
    ClubFeeType,
    Expense,
    ExpenseCategory,
    Income,
    IncomeCategory,
    FinanceAuditLog,
    FinanceYearOpening,
    Invoice,
    License,
    LicenseHistoryEvent,
    LicensePrice,
    LicenseType,
    LicenseTypePolicy,
    Order,
    OrderItem,
    Payment,
)
from .pdf_utils import build_invoice_context, invoice_item_label, license_product_label, render_invoice_pdf
from .services import apply_payment_and_activate
from .stripe_checkout import checkout_return_area
from .tasks import (
    activate_eligible_paid_licenses,
    reconcile_expired_licenses,
    reconcile_pending_stripe_orders,
)


class LicenseModelTests(TestCase):
    def test_license_dates_default_to_calendar_year(self):
        admin = User.objects.create_user(
            username="admin",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        club = Club.objects.create(name="Elite Club", created_by=admin)
        member = Member.objects.create(
            club=club,
            first_name="Kai",
            last_name="Zhang",
        )
        license_type = LicenseType.objects.create(name="Model Annual", code="model-annual")
        license_record = License.objects.create(
            member=member,
            club=club,
            license_type=license_type,
            year=2026,
        )

        self.assertEqual(license_record.start_date, date(2026, 1, 1))
        self.assertEqual(license_record.end_date, date(2026, 12, 31))

    def test_license_simple_history_created(self):
        admin = User.objects.create_user(
            username="historyadmin",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        club = Club.objects.create(name="History Club", created_by=admin)
        member = Member.objects.create(club=club, first_name="Ana", last_name="Park")
        license_type = LicenseType.objects.create(
            name="History Annual",
            code="history-annual",
        )
        license_record = License.objects.create(
            member=member,
            club=club,
            license_type=license_type,
            year=2027,
        )
        license_record.status = License.Status.ACTIVE
        license_record.save(update_fields=["status", "updated_at"])

        self.assertGreaterEqual(license_record.history.count(), 2)

    def test_license_history_event_is_immutable(self):
        admin = User.objects.create_user(
            username="immutadmin",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        club = Club.objects.create(name="Immutable Club", created_by=admin)
        member = Member.objects.create(club=club, first_name="Noah", last_name="Stone")
        license_type = LicenseType.objects.create(
            name="Immutable Annual",
            code="immutable-annual",
        )
        license_record = License.objects.create(
            member=member,
            club=club,
            license_type=license_type,
            year=2028,
        )
        event = LicenseHistoryEvent.objects.create(
            member=member,
            license=license_record,
            club=club,
            actor=admin,
            event_type=LicenseHistoryEvent.EventType.ISSUED,
            license_year=license_record.year,
            status_after=license_record.status,
            club_name_snapshot=club.name,
        )

        event.reason = "updated"
        with self.assertRaises(ValidationError):
            event.save()
        with self.assertRaises(ValidationError):
            event.delete()


class LicenseHistoryTaskTests(TestCase):
    def test_reconcile_expired_licenses_creates_events(self):
        admin = User.objects.create_user(
            username="expiryadmin",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        club = Club.objects.create(name="Expiry Club", created_by=admin)
        member = Member.objects.create(club=club, first_name="Mila", last_name="Fox")
        license_type = LicenseType.objects.create(name="Expiry Annual", code="expiry-annual")
        old_license = License.objects.create(
            member=member,
            club=club,
            license_type=license_type,
            year=2024,
        )
        old_license.status = License.Status.ACTIVE
        old_license.end_date = date(2024, 12, 31)
        old_license.save(update_fields=["status", "end_date", "updated_at"])

        expired_count = reconcile_expired_licenses()
        old_license.refresh_from_db()

        self.assertEqual(expired_count, 1)
        self.assertEqual(old_license.status, License.Status.EXPIRED)
        self.assertTrue(
            LicenseHistoryEvent.objects.filter(
                license=old_license, event_type=LicenseHistoryEvent.EventType.EXPIRED
            ).exists()
        )


class MemberDeletionCascadeTests(TestCase):
    def test_member_delete_cascades_licenses(self):
        admin = User.objects.create_user(
            username="admin2",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        club = Club.objects.create(name="Cascade Club", created_by=admin)
        member = Member.objects.create(
            club=club,
            first_name="Lina",
            last_name="Meyer",
        )
        license_type = LicenseType.objects.create(
            name="Cascade Annual",
            code="cascade-annual",
        )
        License.objects.create(
            member=member,
            club=club,
            license_type=license_type,
            year=2026,
        )

        member.delete()

        self.assertEqual(License.objects.count(), 0)


class LicenseTypeApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.ltf_admin = User.objects.create_user(
            username="ltfadmin",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.ltf_finance = User.objects.create_user(
            username="ltffinance-license-type",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
        )
        self.club_admin = User.objects.create_user(
            username="clubadmin",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )

    def test_ltf_finance_can_create_license_type(self):
        self.client.force_authenticate(user=self.ltf_finance)
        response = self.client.post(
            "/api/license-types/", {"name": "Premium"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["name"], "Premium")

    def test_ltf_finance_can_set_initial_price_on_create(self):
        self.client.force_authenticate(user=self.ltf_finance)
        response = self.client.post(
            "/api/license-types/",
            {
                "name": "WithPrice",
                "initial_price_amount": "45.00",
                "initial_price_currency": "EUR",
                "initial_price_effective_from": "2026-01-01",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        license_type_id = response.data["id"]
        self.assertTrue(
            LicensePrice.objects.filter(
                license_type_id=license_type_id,
                amount=Decimal("45.00"),
                currency="EUR",
                effective_from=date(2026, 1, 1),
            ).exists()
        )

    def test_ltf_finance_can_set_free_initial_price(self):
        self.client.force_authenticate(user=self.ltf_finance)
        response = self.client.post(
            "/api/license-types/",
            {
                "name": "FreeTier",
                "initial_price_amount": "0.00",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        license_type_id = response.data["id"]
        self.assertTrue(
            LicensePrice.objects.filter(
                license_type_id=license_type_id,
                amount=Decimal("0.00"),
            ).exists()
        )

    def test_ltf_admin_cannot_create_license_type(self):
        self.client.force_authenticate(user=self.ltf_admin)
        response = self.client.post("/api/license-types/", {"name": "AdminType"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_non_ltf_cannot_create_license_type(self):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post("/api/license-types/", {"name": "Free"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_authenticated_user_can_list_license_types(self):
        LicenseType.objects.create(name="Standard", code="standard")
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.get("/api/license-types/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        names = {item["name"] for item in response.data}
        self.assertIn("Standard", names)

    def test_delete_in_use_archives_the_type(self):
        self.client.force_authenticate(user=self.ltf_finance)
        license_type = LicenseType.objects.create(name="In Use", code="in-use")
        club = Club.objects.create(name="Locked Club", created_by=self.ltf_admin)
        member = Member.objects.create(club=club, first_name="Dina", last_name="Lopez")
        License.objects.create(member=member, club=club, year=2026, license_type=license_type)

        response = self.client.delete(f"/api/license-types/{license_type.id}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["archived"])
        license_type.refresh_from_db()
        self.assertIsNotNone(license_type.archived_at)

    def test_ltf_finance_can_update_policy(self):
        license_type = LicenseType.objects.create(name="Windowed", code="windowed")
        self.client.force_authenticate(user=self.ltf_finance)
        response = self.client.patch(
            f"/api/license-types/{license_type.id}/policy/",
            {
                "allow_current_year_order": False,
                "allow_next_year_preorder": True,
                "next_start_month": 9,
                "next_start_day": 1,
                "next_end_month": 12,
                "next_end_day": 31,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        policy = LicenseTypePolicy.objects.get(license_type=license_type)
        self.assertFalse(policy.allow_current_year_order)
        self.assertTrue(policy.allow_next_year_preorder)

    def test_saved_type_policy_is_still_there_after_reload(self):
        license_type = LicenseType.objects.create(name="Renewal", code="renewal")
        self.client.force_authenticate(user=self.ltf_finance)
        saved = self.client.patch(
            f"/api/license-types/{license_type.id}/",
            {
                "name": "Renewal",
                "policy": {
                    "allow_next_year_preorder": True,
                    "next_start_month": 11,
                    "next_start_day": 2,
                    "next_end_month": 12,
                    "next_end_day": 15,
                    "reminders_enabled": True,
                    "reminder_offsets": [60, 30, 7],
                },
            },
            format="json",
        )
        self.assertEqual(saved.status_code, status.HTTP_200_OK, saved.content)
        stored = LicenseTypePolicy.objects.get(license_type=license_type)
        self.assertTrue(stored.allow_next_year_preorder)
        self.assertEqual((stored.next_start_month, stored.next_start_day), (11, 2))
        self.assertEqual((stored.next_end_month, stored.next_end_day), (12, 15))
        self.assertTrue(stored.reminders_enabled)

        def assert_saved(policy):
            self.assertTrue(policy["allow_next_year_preorder"])
            self.assertEqual(policy["next_start_month"], 11)
            self.assertEqual(policy["next_start_day"], 2)
            self.assertEqual(policy["next_end_month"], 12)
            self.assertEqual(policy["next_end_day"], 15)
            self.assertTrue(policy["reminders_enabled"])

        assert_saved(saved.data["policy"])
        again = self.client.get(f"/api/license-types/{license_type.id}/")
        self.assertEqual(again.status_code, status.HTTP_200_OK)
        assert_saved(again.data["policy"])
        listed = self.client.get("/api/license-types/")
        row = next(item for item in listed.data if item["id"] == license_type.id)
        assert_saved(row["policy"])

    def test_ltf_admin_cannot_update_policy(self):
        license_type = LicenseType.objects.create(name="Locked", code="locked")
        self.client.force_authenticate(user=self.ltf_admin)
        response = self.client.patch(
            f"/api/license-types/{license_type.id}/policy/",
            {"allow_current_year_order": False},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class LicenseValidityTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.finance = User.objects.create_user(
            username="validity-finance",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
        )
        self.admin = User.objects.create_user(
            username="validity-admin",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.club_admin = User.objects.create_user(
            username="validity-club",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.club = Club.objects.create(name="Validity Club", created_by=self.finance)
        self.member = Member.objects.create(club=self.club, first_name="Noa", last_name="Keller")
        self.client.force_authenticate(user=self.finance)

    def _duration_type(self, years=1, days=0, name="Season pass"):
        created = self.client.post(
            "/api/license-types/",
            {
                "name": name,
                "initial_price_amount": "10.00",
                "policy": {
                    "validity_mode": "duration",
                    "duration_years": years,
                    "duration_days": days,
                    "reminders_enabled": False,
                    "reminder_offsets": [60, 30, 7],
                },
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        return LicenseType.objects.get(pk=created.data["id"])

    def test_calendar_year_stays_31_december_when_the_type_changes(self):
        created = self.client.post("/api/license-types/", {"name": "Annual"}, format="json")
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        license_type = LicenseType.objects.get(pk=created.data["id"])
        self.assertEqual(license_type.policy.validity_mode, "calendar_year")
        licence = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=license_type,
            year=2026,
        )
        self.assertEqual(licence.start_date, date(2026, 1, 1))
        self.assertEqual(licence.end_date, date(2026, 12, 31))
        self.assertTrue(licence.expiry_locked)
        saved = self.client.patch(
            f"/api/license-types/{license_type.id}/",
            {
                "name": "Annual",
                "policy": {
                    "validity_mode": "duration",
                    "duration_years": 2,
                    "duration_days": 10,
                    "reminders_enabled": True,
                    "reminder_offsets": [60, 30, 7],
                },
            },
            format="json",
        )
        self.assertEqual(saved.status_code, status.HTTP_200_OK, saved.data)
        licence.refresh_from_db()
        self.assertEqual(licence.start_date, date(2026, 1, 1))
        self.assertEqual(licence.end_date, date(2026, 12, 31))
        self.assertTrue(
            FinanceAuditLog.objects.filter(action="license_type.policy_saved").exists()
        )

    def test_duration_from_29_february_locks_on_first_activation(self):
        license_type = self._duration_type(years=1, days=0, name="Leap pass")
        pending = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=license_type,
            year=2024,
        )
        self.assertEqual(pending.start_date, date(2024, 1, 1))
        self.assertEqual(pending.end_date, date(2024, 12, 31))
        self.assertFalse(pending.expiry_locked)
        pending.status = License.Status.ACTIVE
        pending.issued_at = timezone.make_aware(datetime(2024, 2, 29, 9, 0))
        pending.save()
        pending.refresh_from_db()
        self.assertTrue(pending.expiry_locked)
        self.assertEqual(pending.start_date, date(2024, 2, 29))
        self.assertEqual(pending.end_date, date(2025, 2, 28))
        license_type.policy.duration_years = 4
        license_type.policy.save()
        pending.save()
        pending.refresh_from_db()
        self.assertEqual(pending.end_date, date(2025, 2, 28))

    def test_zero_duration_is_rejected_and_does_not_leave_a_type(self):
        before = LicenseType.objects.count()
        response = self.client.post(
            "/api/license-types/",
            {
                "name": "Empty duration",
                "initial_price_amount": "12.00",
                "policy": {
                    "validity_mode": "duration",
                    "duration_years": 0,
                    "duration_days": 0,
                    "reminders_enabled": False,
                    "reminder_offsets": [30],
                },
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST, response.data)
        self.assertEqual(LicenseType.objects.count(), before)
        self.assertFalse(LicensePrice.objects.filter(amount=Decimal("12.00")).exists())

    def test_club_admin_and_ltf_admin_cannot_save_validity(self):
        license_type = LicenseType.objects.create(name="Guarded", code="guarded")
        payload = {
            "validity_mode": "duration",
            "duration_years": 1,
            "duration_days": 0,
        }
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(
            self.client.patch(f"/api/license-types/{license_type.id}/policy/", payload, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.client.force_authenticate(user=self.club_admin)
        self.assertEqual(
            self.client.patch(f"/api/license-types/{license_type.id}/policy/", payload, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_activation_expires_a_finished_license_before_the_renewal_starts(self):
        license_type = self._duration_type(years=1, days=0, name="Renewal pass")
        today = timezone.localdate()
        yesterday = today - timedelta(days=1)
        current = License.objects.create(
            member=self.member,
            club=None,
            license_type=license_type,
            year=yesterday.year,
            status=License.Status.ACTIVE,
        )
        current.end_date = yesterday
        current.expiry_locked = True
        current.save(update_fields=["end_date", "expiry_locked", "updated_at"])
        renewal = License.objects.create(
            member=self.member,
            club=None,
            license_type=license_type,
            year=today.year,
        )
        self.assertFalse(renewal.expiry_locked)
        activated = activate_eligible_paid_licenses()
        current.refresh_from_db()
        renewal.refresh_from_db()
        self.assertGreaterEqual(activated, 1)
        self.assertEqual(current.status, License.Status.EXPIRED)
        self.assertEqual(renewal.status, License.Status.ACTIVE)
        self.assertEqual(renewal.start_date, today)
        self.assertEqual(renewal.start_date, current.end_date + timedelta(days=1))
        self.assertTrue(renewal.expiry_locked)
        self.assertEqual(renewal.end_date, date(today.year + 1, today.month, today.day) if not (today.month == 2 and today.day == 29) else date(today.year + 1, 2, 28))


class ClubFeeApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.ltf_finance = User.objects.create_user(
            username="ltffinance-club-fees",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
        )
        self.club_admin = User.objects.create_user(
            username="clubadmin-club-fees",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )

    def test_ltf_finance_can_create_fee_type_with_initial_amount(self):
        self.client.force_authenticate(user=self.ltf_finance)
        response = self.client.post(
            "/api/club-fee-types/",
            {
                "name": "Affiliation",
                "cadence": "annual",
                "description": "Yearly club affiliation",
                "initial_amount": "150.00",
                "initial_currency": "EUR",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["name"], "Affiliation")
        self.assertEqual(response.data["current_amount"], "150.00")
        self.assertTrue(
            ClubFeePrice.objects.filter(
                fee_type_id=response.data["id"],
                amount=Decimal("150.00"),
            ).exists()
        )

    def test_ltf_finance_can_add_fee_price(self):
        self.client.force_authenticate(user=self.ltf_finance)
        fee_type = ClubFeeType.objects.create(name="Transfer fee", code="transfer-fee")
        response = self.client.post(
            "/api/club-fee-prices/",
            {
                "fee_type": fee_type.id,
                "amount": "25.00",
                "currency": "EUR",
                "effective_from": "2026-09-01",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["amount"], "25.00")

    def test_club_admin_cannot_create_fee_type(self):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            "/api/club-fee-types/",
            {"name": "Hidden fee"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_ltf_finance_can_update_club_fee(self):
        self.client.force_authenticate(user=self.ltf_finance)
        created = self.client.post(
            "/api/club-fee-types/",
            {
                "name": "Affiliation",
                "cadence": "annual",
                "description": "Yearly club affiliation",
                "is_active": True,
                "initial_amount": "150.00",
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        fee_id = created.data["id"]
        response = self.client.patch(
            f"/api/club-fee-types/{fee_id}/",
            {
                "name": "Club affiliation",
                "cadence": "one_off",
                "description": "Charged once",
                "is_active": False,
                "initial_amount": "175.00",
                "initial_currency": "EUR",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertEqual(response.data["name"], "Club affiliation")
        self.assertEqual(response.data["cadence"], "one_off")
        self.assertEqual(response.data["description"], "Charged once")
        self.assertFalse(response.data["is_active"])
        self.assertEqual(response.data["current_amount"], "175.00")
        fee = ClubFeeType.objects.get(id=fee_id)
        self.assertEqual(fee.prices.count(), 2)
        self.assertEqual(fee.code, "affiliation")

        blank = self.client.patch(
            f"/api/club-fee-types/{fee_id}/",
            {"name": "   "},
            format="json",
        )
        self.assertEqual(blank.status_code, status.HTTP_400_BAD_REQUEST)
        fee.refresh_from_db()
        self.assertEqual(fee.name, "Club affiliation")

    def test_club_admin_and_ltf_admin_cannot_update_club_fee(self):
        fee = ClubFeeType.objects.create(name="Insurance", code="insurance", cadence="annual")
        ltf_admin = User.objects.create_user(
            username="ltfadmin-club-fees",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        for user in (self.club_admin, ltf_admin):
            self.client.force_authenticate(user=user)
            response = self.client.patch(
                f"/api/club-fee-types/{fee.id}/",
                {"name": "Changed", "cadence": "one_off"},
                format="json",
            )
            self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        fee.refresh_from_db()
        self.assertEqual(fee.name, "Insurance")

    def test_ltf_finance_can_bill_active_clubs(self):
        from clubs.models import Club

        from .models import Invoice

        club = Club.objects.create(
            name="Billable Club",
            created_by=self.ltf_finance,
            is_active=True,
        )
        inactive = Club.objects.create(
            name="Inactive Club",
            created_by=self.ltf_finance,
            is_active=False,
        )
        self.client.force_authenticate(user=self.ltf_finance)
        created = self.client.post(
            "/api/club-fee-types/",
            {"name": "Affiliation", "cadence": "annual", "initial_amount": "100.00"},
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        with patch("licenses.tasks.send_invoice_email.delay"):
            response = self.client.post(
                "/api/club-fee-billings/",
                {
                    "fee_type_ids": [created.data["id"]],
                    "billed_on": str(timezone.localdate()),
                    "recurring": True,
                    "recurrence": "annual",
                },
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["invoice_count"], 1)
        self.assertEqual(Invoice.objects.filter(club=club).count(), 1)
        self.assertEqual(Invoice.objects.filter(club=inactive).count(), 0)
        with patch("licenses.tasks.send_invoice_email.delay"):
            duplicate = self.client.post(
                "/api/club-fee-billings/",
                {
                    "fee_type_ids": [created.data["id"]],
                    "billed_on": str(timezone.localdate()),
                    "period_year": timezone.localdate().year,
                },
                format="json",
            )
        self.assertEqual(duplicate.status_code, status.HTTP_201_CREATED)
        self.assertEqual(duplicate.data["invoice_count"], 0)
        self.assertEqual(len(duplicate.data["skipped"]), 1)
        self.assertEqual(Invoice.objects.filter(club=club, status=Invoice.Status.ISSUED).count(), 1)
        issued = Invoice.objects.get(club=club, status=Invoice.Status.ISSUED)
        pending_payment = Payment.objects.create(
            invoice=issued,
            order=issued.order,
            amount=issued.total,
            currency=issued.currency,
            method=Payment.Method.OTHER,
            provider=Payment.Provider.PAYCONIQ,
            status=Payment.Status.PENDING,
            reference=issued.invoice_number,
        )
        with patch("licenses.tasks.send_invoice_email.delay"):
            rebilled = self.client.post(
                "/api/club-fee-billings/",
                {
                    "fee_type_ids": [created.data["id"]],
                    "billed_on": str(timezone.localdate()),
                    "period_year": timezone.localdate().year,
                    "rebill": True,
                },
                format="json",
            )
        self.assertEqual(rebilled.status_code, status.HTTP_201_CREATED)
        self.assertEqual(rebilled.data["invoice_count"], 1)
        self.assertEqual(Invoice.objects.filter(club=club, status=Invoice.Status.VOID).count(), 1)
        self.assertEqual(Invoice.objects.filter(club=club, status=Invoice.Status.ISSUED).count(), 1)
        pending_payment.refresh_from_db()
        self.assertEqual(pending_payment.status, Payment.Status.CANCELLED)
        status_response = self.client.get(
            "/api/club-fee-billings/",
            {"year": timezone.localdate().year},
        )
        self.assertEqual(status_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(status_response.data["charges"]), 1)
        self.assertEqual(status_response.data["charges"][0]["club_name"], club.name)

        paid_invoice = Invoice.objects.get(club=club, status=Invoice.Status.ISSUED)
        paid_invoice.status = Invoice.Status.PAID
        paid_invoice.save(update_fields=["status", "updated_at"])
        with patch("licenses.tasks.send_invoice_email.delay"):
            paid_rebill = self.client.post(
                "/api/club-fee-billings/",
                {
                    "fee_type_ids": [created.data["id"]],
                    "billed_on": str(timezone.localdate()),
                    "period_year": timezone.localdate().year,
                    "rebill": True,
                },
                format="json",
            )
        self.assertEqual(paid_rebill.status_code, status.HTTP_201_CREATED)
        self.assertEqual(paid_rebill.data["invoice_count"], 0)
        self.assertEqual(paid_rebill.data["skipped"][0]["reason"], "paid")
        self.assertEqual(Invoice.objects.filter(club=club, status=Invoice.Status.PAID).count(), 1)
        self.assertEqual(Invoice.objects.filter(club=club, status=Invoice.Status.ISSUED).count(), 0)

        with patch("licenses.tasks.send_invoice_email.delay"):
            next_year = self.client.post(
                "/api/club-fee-billings/",
                {
                    "fee_type_ids": [created.data["id"]],
                    "billed_on": str(timezone.localdate()),
                    "period_year": timezone.localdate().year + 1,
                },
                format="json",
            )
        self.assertEqual(next_year.status_code, status.HTTP_201_CREATED)
        self.assertEqual(next_year.data["invoice_count"], 1)
        fee_item = Invoice.objects.get(club=club, status=Invoice.Status.ISSUED).order.items.get()
        self.assertIn(str(timezone.localdate().year + 1), invoice_item_label(fee_item))
        self.assertTrue(invoice_item_label(fee_item).startswith("Affiliation"))

    def test_confirm_payment_for_club_fee_order_without_licenses(self):
        from clubs.models import Club

        club = Club.objects.create(
            name="Fee Payment Club",
            created_by=self.ltf_finance,
            is_active=True,
        )
        self.client.force_authenticate(user=self.ltf_finance)
        created = self.client.post(
            "/api/club-fee-types/",
            {"name": "Affiliation", "cadence": "annual", "initial_amount": "100.00"},
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        with patch("licenses.tasks.send_invoice_email.delay"):
            billed = self.client.post(
                "/api/club-fee-billings/",
                {
                    "fee_type_ids": [created.data["id"]],
                    "billed_on": str(timezone.localdate()),
                },
                format="json",
            )
        self.assertEqual(billed.status_code, status.HTTP_201_CREATED)
        invoice = Invoice.objects.get(club=club)
        order = invoice.order
        self.assertTrue(order.items.filter(license__isnull=True).exists())

        with patch("licenses.tasks.send_invoice_email.delay"):
            response = self.client.post(
                f"/api/orders/{order.id}/confirm-payment/",
                {
                    "payment_method": "bank_transfer",
                    "payment_provider": "manual",
                    "payment_reference": invoice.invoice_number,
                },
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        invoice.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)
        self.assertEqual(invoice.status, Invoice.Status.PAID)
        self.assertTrue(Payment.objects.filter(order=order, status=Payment.Status.PAID).exists())
        self.assertFalse(License.objects.filter(order_items__order=order).exists())
        audit = FinanceAuditLog.objects.filter(order=order, action="order.paid").first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.message, "Payment confirmed.")
        self.assertEqual(audit.metadata.get("activated_license_ids"), [])


class InvoiceRecipientEmailTests(TestCase):
    def test_prefers_club_email_over_admin_emails(self):
        from licenses.tasks import invoice_recipient_emails

        admin = User.objects.create_user(
            username="invoice-admin",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        club_admin = User.objects.create_user(
            username="invoice-club-admin",
            password="pass12345",
            email="admin@example.com",
            role=User.Roles.CLUB_ADMIN,
        )
        club = Club.objects.create(
            name="Mail Club",
            created_by=admin,
            email="club@example.com",
        )
        club.admins.add(club_admin)
        member = Member.objects.create(
            club=club,
            first_name="Ann",
            last_name="Mail",
            email="member@example.com",
        )
        invoice = type("Invoice", (), {"member": member, "club": club})()
        self.assertEqual(
            invoice_recipient_emails(invoice),
            ["member@example.com", "club@example.com"],
        )

        club.email = ""
        club.save(update_fields=["email"])
        self.assertEqual(
            invoice_recipient_emails(invoice),
            ["member@example.com", "admin@example.com"],
        )


class LicenseApiPermissionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.ltf_admin = User.objects.create_user(
            username="license_ltf_admin",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.club_admin = User.objects.create_user(
            username="license_club_admin",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.club = Club.objects.create(name="License Club", created_by=self.ltf_admin)
        self.club.admins.add(self.club_admin)
        self.member = Member.objects.create(
            club=self.club,
            first_name="Lio",
            last_name="Kraus",
        )
        self.license_type = LicenseType.objects.create(name="Annual", code="annual")
        self.license_record = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=2026,
            status=License.Status.PENDING,
        )

    def _payload(self):
        return {
            "member": self.member.id,
            "club": self.club.id,
            "license_type": self.license_type.id,
            "year": 2027,
            "status": License.Status.PENDING,
        }

    def test_club_admin_can_list_licenses(self):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.get("/api/licenses/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        returned_ids = {item["id"] for item in response.data}
        self.assertIn(self.license_record.id, returned_ids)

    def test_license_list_sorts_by_end_date_and_ignores_writes(self):
        from datetime import date

        self.license_record.end_date = date(2026, 12, 31)
        self.license_record.save(update_fields=["end_date"])
        sooner = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=2025,
            status=License.Status.ACTIVE,
        )
        sooner.end_date = date(2025, 3, 1)
        sooner.save(update_fields=["end_date"])
        self.client.force_authenticate(user=self.ltf_admin)
        response = self.client.get("/api/licenses/?ordering=end_date")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        rows = response.data["results"] if isinstance(response.data, dict) else response.data
        ids = [row["id"] for row in rows]
        self.assertLess(ids.index(sooner.id), ids.index(self.license_record.id))
        self.assertEqual(rows[ids.index(sooner.id)]["end_date"], "2025-03-01")
        patched = self.client.patch(
            f"/api/licenses/{self.license_record.id}/",
            {"end_date": "2030-01-01"},
            format="json",
        )
        self.assertEqual(patched.status_code, status.HTTP_200_OK)
        self.license_record.refresh_from_db()
        self.assertEqual(self.license_record.end_date, date(2026, 12, 31))

    def test_club_admin_cannot_create_license(self):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post("/api/licenses/", self._payload(), format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_club_admin_cannot_update_license(self):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.patch(
            f"/api/licenses/{self.license_record.id}/",
            {"status": License.Status.ACTIVE},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_club_admin_cannot_delete_license(self):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.delete(f"/api/licenses/{self.license_record.id}/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_ltf_admin_can_create_update_and_delete_license(self):
        self.client.force_authenticate(user=self.ltf_admin)
        create_response = self.client.post("/api/licenses/", self._payload(), format="json")
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        created_license_id = create_response.data["id"]

        update_response = self.client.patch(
            f"/api/licenses/{created_license_id}/",
            {"status": License.Status.ACTIVE},
            format="json",
        )
        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.assertEqual(update_response.data["status"], License.Status.ACTIVE)
        self.assertIsNotNone(update_response.data["issued_at"])

        delete_response = self.client.delete(f"/api/licenses/{created_license_id}/")
        self.assertEqual(delete_response.status_code, status.HTTP_204_NO_CONTENT)

    def test_ltf_admin_create_active_license_sets_issued_at(self):
        self.client.force_authenticate(user=self.ltf_admin)
        payload = self._payload()
        payload["status"] = License.Status.ACTIVE
        response = self.client.post("/api/licenses/", payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["status"], License.Status.ACTIVE)
        self.assertIsNotNone(response.data["issued_at"])

    def test_pending_license_create_leaves_issued_at_empty(self):
        self.client.force_authenticate(user=self.ltf_admin)
        response = self.client.post("/api/licenses/", self._payload(), format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["status"], License.Status.PENDING)
        self.assertIsNone(response.data["issued_at"])


class FinanceModelTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="financeadmin",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.club = Club.objects.create(name="Finance Club", created_by=self.admin)
        self.member = Member.objects.create(
            club=self.club,
            first_name="Maya",
            last_name="Rossi",
        )
        self.license_type = LicenseType.objects.create(
            name="Finance Annual",
            code="finance-annual",
        )
        self.license_record = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=2026,
        )

    def test_order_and_invoice_defaults(self):
        order = Order.objects.create(
            club=self.club,
            member=self.member,
            subtotal=Decimal("25.00"),
            tax_total=Decimal("5.00"),
            total=Decimal("30.00"),
        )
        self.assertEqual(order.currency, "EUR")
        self.assertTrue(order.order_number.startswith("ORD-"))

        invoice = Invoice.objects.create(
            order=order,
            club=self.club,
            member=self.member,
            subtotal=Decimal("25.00"),
            tax_total=Decimal("5.00"),
            total=Decimal("30.00"),
        )
        self.assertEqual(invoice.currency, "EUR")
        self.assertEqual(invoice.invoice_number, "")
        self.assertEqual(invoice.status, Invoice.Status.DRAFT)

    def test_order_number_is_unique(self):
        order_one = Order.objects.create(club=self.club, member=self.member)
        order_two = Order.objects.create(club=self.club, member=self.member)
        self.assertNotEqual(order_one.order_number, order_two.order_number)

    def test_order_item_price_snapshot_and_quantity(self):
        order = Order.objects.create(club=self.club, member=self.member)
        item = OrderItem.objects.create(
            order=order,
            license=self.license_record,
            price_snapshot=Decimal("30.00"),
            quantity=2,
        )
        self.assertEqual(item.price_snapshot, Decimal("30.00"))
        self.assertEqual(item.quantity, 2)

    def test_finance_audit_log_links(self):
        order = Order.objects.create(club=self.club, member=self.member)
        invoice = Invoice.objects.create(
            order=order,
            club=self.club,
            member=self.member,
            total=Decimal("30.00"),
        )
        log = FinanceAuditLog.objects.create(
            action="invoice.created",
            actor=self.admin,
            club=self.club,
            member=self.member,
            license=self.license_record,
            order=order,
            invoice=invoice,
            message="Created invoice for member",
        )
        self.assertEqual(log.order, order)
        self.assertEqual(log.invoice, invoice)


class OrderApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.ltf_admin = User.objects.create_user(
            username="ltfadmin2",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.ltf_finance = User.objects.create_user(
            username="ltffinance",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
        )
        self.club_admin = User.objects.create_user(
            username="clubadmin2",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.club = Club.objects.create(name="Orders Club", created_by=self.ltf_admin)
        self.member = Member.objects.create(
            club=self.club,
            first_name="Ria",
            last_name="Bauer",
        )
        self.license_type = LicenseType.objects.create(
            name="Orders Annual",
            code="orders-annual",
        )

    def _order_payload(self):
        return {
            "club": self.club.id,
            "member": self.member.id,
            "currency": "EUR",
            "tax_total": "5.00",
            "items": [
                {
                    "license_type": self.license_type.id,
                    "year": 2026,
                    "price_snapshot": "30.00",
                    "quantity": 1,
                }
            ],
        }

    def test_finance_can_create_order(self):
        self.client.force_authenticate(user=self.ltf_finance)
        response = self.client.post("/api/orders/", self._order_payload(), format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["status"], Order.Status.PENDING)
        self.assertIsNotNone(response.data.get("invoice"))
        order_id = response.data["id"]
        order = Order.objects.select_related("invoice").get(id=order_id)
        self.assertEqual(order.invoice.status, Invoice.Status.ISSUED)
        self.assertIsNotNone(order.invoice.issued_at)
        self.assertTrue(
            FinanceAuditLog.objects.filter(order_id=order_id, action="order.created").exists()
        )
        self.assertTrue(
            FinanceAuditLog.objects.filter(order_id=order_id, action="invoice.created").exists()
        )
        self.assertTrue(
            FinanceAuditLog.objects.filter(order_id=order_id, action="licenses.created").exists()
        )

    def test_non_finance_cannot_create_order(self):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post("/api/orders/", self._order_payload(), format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_batch_create_orders(self):
        self.client.force_authenticate(user=self.ltf_finance)
        payload = [self._order_payload(), self._order_payload()]
        response = self.client.post("/api/orders/batch/", payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(response.data), 2)

    def test_confirm_payment_allows_admin_fallback(self):
        self.client.force_authenticate(user=self.ltf_finance)
        create_response = self.client.post(
            "/api/orders/", self._order_payload(), format="json"
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        order_id = create_response.data["id"]
        self.client.force_authenticate(user=self.ltf_admin)
        response = self.client.post(
            f"/api/orders/{order_id}/confirm-payment/",
            {
                "stripe_payment_intent_id": "pi_admin_fallback",
                "club_admin_consent_confirmed": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_confirm_payment_transitions_statuses(self):
        self.client.force_authenticate(user=self.ltf_finance)
        create_response = self.client.post(
            "/api/orders/", self._order_payload(), format="json"
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        order_id = create_response.data["id"]
        payer = User.objects.create_user(
            username="finance-payer",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
        )
        self.client.force_authenticate(user=payer)
        response = self.client.post(
            f"/api/orders/{order_id}/confirm-payment/",
            {"stripe_payment_intent_id": "pi_123", "club_admin_consent_confirmed": True},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        order = Order.objects.get(id=order_id)
        self.assertEqual(order.status, Order.Status.PAID)
        self.assertEqual(order.invoice.status, Invoice.Status.PAID)

        licenses = License.objects.filter(order_items__order=order).distinct()
        self.assertTrue(licenses.exists())
        for license_record in licenses:
            self.assertEqual(license_record.status, License.Status.ACTIVE)
            self.assertIsNotNone(license_record.issued_at)
            self.assertLessEqual(license_record.issued_at, timezone.now())
        payment = Payment.objects.filter(order=order).order_by("-created_at").first()
        self.assertIsNotNone(payment)
        self.assertEqual(payment.status, Payment.Status.PAID)
        self.assertEqual(payment.provider, Payment.Provider.STRIPE)
        self.assertEqual(payment.method, Payment.Method.CARD)
        self.assertTrue(
            FinanceAuditLog.objects.filter(order_id=order_id, action="order.paid").exists()
        )

    def test_ltf_admin_cannot_list_orders(self):
        self.client.force_authenticate(user=self.ltf_admin)
        response = self.client.get("/api/orders/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_ltf_finance_can_list_orders(self):
        self.client.force_authenticate(user=self.ltf_finance)
        response = self.client.get("/api/orders/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_ltf_finance_order_list_uses_lightweight_serializer(self):
        self.client.force_authenticate(user=self.ltf_finance)
        create_response = self.client.post(
            "/api/orders/", self._order_payload(), format="json"
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)

        response = self.client.get("/api/orders/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(response.data), 1)
        row = response.data[0]
        self.assertIn("item_quantity", row)
        self.assertEqual(row["club_name"], self.club.name)
        self.assertNotIn("items", row)
        self.assertNotIn("stripe_payment_intent_id", row)

    def test_ltf_finance_invoice_list_uses_lightweight_serializer(self):
        self.client.force_authenticate(user=self.ltf_finance)
        create_response = self.client.post(
            "/api/orders/", self._order_payload(), format="json"
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)

        response = self.client.get("/api/invoices/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(response.data), 1)
        row = response.data[0]
        self.assertIn("item_quantity", row)
        self.assertEqual(row["club_name"], self.club.name)
        self.assertNotIn("stripe_invoice_id", row)
        self.assertNotIn("stripe_customer_id", row)

    def test_ltf_finance_invoice_totals_outstanding_amount(self):
        self.client.force_authenticate(user=self.ltf_finance)
        create_response = self.client.post(
            "/api/orders/", self._order_payload(), format="json"
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        invoice = Invoice.objects.get(id=create_response.data["invoice"]["id"])
        invoice.status = Invoice.Status.ISSUED
        invoice.total = Decimal("30.00")
        invoice.save(update_fields=["status", "total"])

        response = self.client.get("/api/invoices/totals/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["outstanding_amount"], "30.00")
        self.assertEqual(response.data["currency"], "EUR")

    def test_ltf_finance_credit_note_reduces_outstanding(self):
        self.client.force_authenticate(user=self.ltf_finance)
        create_response = self.client.post(
            "/api/orders/", self._order_payload(), format="json"
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        invoice_id = create_response.data["invoice"]["id"]
        invoice = Invoice.objects.get(id=invoice_id)
        invoice.status = Invoice.Status.ISSUED
        invoice.total = Decimal("30.00")
        invoice.save(update_fields=["status", "total"])

        credited = self.client.post(
            f"/api/invoices/{invoice_id}/credit-note/",
            {"amount": "5.00", "reason": "Adjustment"},
            format="json",
        )
        self.assertEqual(credited.status_code, status.HTTP_200_OK)
        self.assertEqual(credited.data["credited_total"], "5.00")
        self.assertEqual(credited.data["outstanding"], "25.00")
        self.assertEqual(credited.data["status"], Invoice.Status.ISSUED)

        totals = self.client.get("/api/invoices/totals/")
        self.assertEqual(totals.status_code, status.HTTP_200_OK)
        self.assertEqual(totals.data["outstanding_amount"], "25.00")

    def test_full_credit_note_settles_invoice_and_activates_licenses(self):
        self.client.force_authenticate(user=self.ltf_finance)
        create_response = self.client.post("/api/orders/", self._order_payload(), format="json")
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        invoice_id = create_response.data["invoice"]["id"]
        order_id = create_response.data["id"]
        invoice = Invoice.objects.get(id=invoice_id)
        amount = str(invoice.outstanding())
        credited = self.client.post(
            f"/api/invoices/{invoice_id}/credit-note/",
            {"amount": amount, "reason": "Sponsored licenses"},
            format="json",
        )
        self.assertEqual(credited.status_code, status.HTTP_200_OK)
        self.assertEqual(credited.data["outstanding"], "0.00")
        self.assertEqual(credited.data["status"], Invoice.Status.PAID)
        self.assertEqual(credited.data["credited_total"], amount)
        order = Order.objects.get(id=order_id)
        self.assertEqual(order.status, Order.Status.PAID)
        self.assertFalse(
            Payment.objects.filter(invoice_id=invoice_id, status=Payment.Status.PAID).exists()
        )
        today = timezone.localdate()
        licenses = License.objects.filter(order_items__order=order).distinct()
        self.assertTrue(licenses.exists())
        for license_record in licenses:
            if license_record.start_date <= today <= license_record.end_date:
                self.assertEqual(license_record.status, License.Status.ACTIVE)

    def test_club_admin_can_see_federation_credit_notes(self):
        self.club.admins.add(self.club_admin)
        self.client.force_authenticate(user=self.ltf_finance)
        create_response = self.client.post("/api/orders/", self._order_payload(), format="json")
        invoice_id = create_response.data["invoice"]["id"]
        self.client.post(
            f"/api/invoices/{invoice_id}/credit-note/",
            {"amount": "5.00", "reason": "Partial waiver"},
            format="json",
        )
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.get(f"/api/club-invoices/{invoice_id}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["credit_notes"]), 1)
        self.assertEqual(response.data["credit_notes"][0]["reason"], "Partial waiver")
        self.assertEqual(response.data["credited_total"], "5.00")
        blocked = self.client.post(
            f"/api/club-invoices/{invoice_id}/credit-note/",
            {"amount": "1.00", "reason": "Club must not credit federation invoices"},
            format="json",
        )
        self.assertEqual(blocked.status_code, status.HTTP_400_BAD_REQUEST)

    def test_ltf_finance_budget_round_trip(self):
        self.client.force_authenticate(user=self.ltf_finance)
        year = date.today().year
        response = self.client.get(f"/api/finance-budgets/?year={year}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["ledger"], "federation")
        saved = self.client.put(
            "/api/finance-budgets/",
            {"year": year, "lines": [{"kind": "license_fees", "amount": "200.00"}]},
            format="json",
        )
        self.assertEqual(saved.status_code, status.HTTP_200_OK)
        license_line = next(line for line in saved.data["lines"] if line["kind"] == "license_fees")
        self.assertEqual(license_line["budget"], "200.00")

    def test_ltf_finance_payment_list_includes_invoice_and_club(self):
        self.client.force_authenticate(user=self.ltf_finance)
        create_response = self.client.post(
            "/api/orders/", self._order_payload(), format="json"
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get(id=create_response.data["id"])
        invoice = Invoice.objects.get(id=create_response.data["invoice"]["id"])
        Payment.objects.create(
            invoice=invoice,
            order=order,
            amount=Decimal("30.00"),
            currency="EUR",
            method=Payment.Method.BANK_TRANSFER,
            provider=Payment.Provider.MANUAL,
            status=Payment.Status.PAID,
            reference=invoice.invoice_number,
        )

        response = self.client.get("/api/payments/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(response.data), 1)
        row = response.data[0]
        self.assertEqual(row["invoice_number"], invoice.invoice_number)
        self.assertEqual(row["club_name"], self.club.name)
        self.assertEqual(row["club"], self.club.id)

    def test_ltf_admin_cannot_list_invoices(self):
        self.client.force_authenticate(user=self.ltf_admin)
        response = self.client.get("/api/invoices/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_ltf_admin_cannot_list_audit_logs(self):
        self.client.force_authenticate(user=self.ltf_admin)
        response = self.client.get("/api/finance-audit-logs/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_ltf_finance_audit_logs_support_search_and_optional_pagination(self):
        self.client.force_authenticate(user=self.ltf_finance)
        FinanceAuditLog.objects.create(
            action="order.alpha",
            message="alpha marker",
            actor=self.ltf_finance,
            club=self.club,
        )
        FinanceAuditLog.objects.create(
            action="invoice.beta",
            message="beta marker",
            actor=self.ltf_finance,
            club=self.club,
        )

        response = self.client.get("/api/finance-audit-logs/?q=alpha")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsInstance(response.data, list)
        self.assertTrue(any(row["action"] == "order.alpha" for row in response.data))
        self.assertFalse(any(row["action"] == "invoice.beta" for row in response.data))

        paged_response = self.client.get("/api/finance-audit-logs/?q=alpha&page=1&page_size=1")
        self.assertEqual(paged_response.status_code, status.HTTP_200_OK)
        self.assertIn("results", paged_response.data)
        self.assertEqual(paged_response.data["count"], 1)
        self.assertEqual(len(paged_response.data["results"]), 1)
        self.assertEqual(paged_response.data["results"][0]["action"], "order.alpha")

    def test_ltf_finance_audit_logs_include_display_names(self):
        self.ltf_finance.first_name = "Finance"
        self.ltf_finance.last_name = "Officer"
        self.ltf_finance.save(update_fields=["first_name", "last_name"])
        self.member.ltf_licenseid = "LTF-1001"
        self.member.save(update_fields=["ltf_licenseid"])
        self.client.force_authenticate(user=self.ltf_finance)
        order = Order.objects.create(club=self.club, member=self.member)
        invoice = Invoice.objects.create(
            order=order,
            club=self.club,
            member=self.member,
            total=Decimal("10.00"),
        )
        license_record = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=2026,
        )
        FinanceAuditLog.objects.create(
            action="order.paid",
            message="Payment confirmed.",
            actor=self.ltf_finance,
            club=self.club,
            member=self.member,
            license=license_record,
            order=order,
            invoice=invoice,
            metadata={"activated_license_ids": [license_record.id]},
        )

        response = self.client.get("/api/finance-audit-logs/?q=Payment confirmed")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        row = next(item for item in response.data if item["action"] == "order.paid")
        self.assertEqual(row["actor_name"], "Finance Officer")
        self.assertEqual(row["club_name"], self.club.name)
        member_name = f"{self.member.first_name} {self.member.last_name}".strip()
        self.assertEqual(row["member_name"], member_name)
        self.assertEqual(row["member_ltf_licenseid"], "LTF-1001")
        self.assertEqual(row["order_number"], order.order_number)
        self.assertEqual(row["invoice_number"], invoice.invoice_number)
        self.assertIn(member_name, row["license_label"])
        self.assertIn("Orders Annual", row["license_label"])
        metadata_display = {item["key"]: item["value"] for item in row["metadata_display"]}
        self.assertIn(member_name, metadata_display["activated_license_ids"])

    def test_confirm_payment_allows_stripe_without_consent_confirmation(self):
        self.client.force_authenticate(user=self.ltf_finance)
        order = Order.objects.create(
            club=self.club,
            member=self.member,
            subtotal=Decimal("25.00"),
            tax_total=Decimal("5.00"),
            total=Decimal("30.00"),
        )
        response = self.client.post(
            f"/api/orders/{order.id}/confirm-payment/",
            {"stripe_payment_intent_id": "pi_no_consent"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)

    def test_confirm_payment_manual_does_not_require_consent(self):
        self.client.force_authenticate(user=self.ltf_finance)
        create_response = self.client.post(
            "/api/orders/", self._order_payload(), format="json"
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        order_id = create_response.data["id"]
        payer = User.objects.create_user(
            username="finance-payer-manual",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
        )
        self.client.force_authenticate(user=payer)
        response = self.client.post(
            f"/api/orders/{order_id}/confirm-payment/",
            {
                "payment_method": "bank_transfer",
                "payment_provider": "manual",
                "payment_reference": "BANK-REF-001",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        order = Order.objects.get(id=order_id)
        payment = Payment.objects.filter(order=order).order_by("-created_at").first()
        self.assertIsNotNone(payment)
        self.assertEqual(payment.status, Payment.Status.PAID)
        self.assertEqual(payment.provider, Payment.Provider.MANUAL)
        self.assertEqual(payment.method, Payment.Method.BANK_TRANSFER)

    @override_settings(STRIPE_SECRET_KEY="sk_test_checkout")
    @patch("licenses.stripe_adapter.create_checkout_session")
    def test_checkout_allows_member_without_consent(self, session_create_mock):
        member_user = User.objects.create_user(
            username="member1",
            password="pass12345",
            role=User.Roles.MEMBER,
        )
        self.member.user = member_user
        self.member.save(update_fields=["user"])
        order = Order.objects.create(
            club=self.club,
            member=self.member,
            subtotal=Decimal("25.00"),
            tax_total=Decimal("5.00"),
            total=Decimal("30.00"),
        )
        self.client.force_authenticate(user=self.ltf_finance)
        response = self.client.post(
            f"/api/orders/{order.id}/create-checkout-session/", {}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        session_create_mock.assert_called_once()

    def test_confirm_payment_allows_member_without_consent(self):
        member_user = User.objects.create_user(
            username="member2",
            password="pass12345",
            role=User.Roles.MEMBER,
        )
        self.member.user = member_user
        self.member.save(update_fields=["user"])
        self.client.force_authenticate(user=self.ltf_finance)
        create_response = self.client.post(
            "/api/orders/", self._order_payload(), format="json"
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        order_id = create_response.data["id"]
        payer = User.objects.create_user(
            username="finance-payer-consent",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
        )
        self.client.force_authenticate(user=payer)
        response = self.client.post(
            f"/api/orders/{order_id}/confirm-payment/",
            {"stripe_payment_intent_id": "pi_123"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_activate_licenses_allows_admin(self):
        self.client.force_authenticate(user=self.ltf_finance)
        create_response = self.client.post(
            "/api/orders/", self._order_payload(), format="json"
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        order_id = create_response.data["id"]
        self.client.force_authenticate(user=self.ltf_admin)
        order = Order.objects.get(id=order_id)
        order.status = Order.Status.PAID
        order.save(update_fields=["status"])
        response = self.client.post(
            f"/api/orders/{order_id}/activate-licenses/", {}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        order = Order.objects.get(id=order_id)
        licenses = License.objects.filter(order_items__order=order).distinct()
        self.assertTrue(licenses.exists())
        for license_record in licenses:
            self.assertEqual(license_record.status, License.Status.ACTIVE)

    def test_activate_licenses_blocks_when_unpaid(self):
        self.client.force_authenticate(user=self.ltf_finance)
        create_response = self.client.post(
            "/api/orders/", self._order_payload(), format="json"
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        order_id = create_response.data["id"]
        response = self.client.post(
            f"/api/orders/{order_id}/activate-licenses/", {}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class LicenseOrderingPolicyTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.ltf_admin = User.objects.create_user(
            username="policy_ltf_admin",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.ltf_finance = User.objects.create_user(
            username="policy_ltf_finance",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
        )
        self.club_admin = User.objects.create_user(
            username="policy_club_admin",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.club = Club.objects.create(name="Policy Club", created_by=self.ltf_admin)
        self.club.admins.add(self.club_admin)
        self.member = Member.objects.create(
            club=self.club,
            first_name="Iva",
            last_name="Muller",
        )
        self.license_type = LicenseType.objects.create(name="Policy Annual", code="policy-annual")
        self.policy = LicenseTypePolicy.objects.create(license_type=self.license_type)
        LicensePrice.objects.create(
            license_type=self.license_type,
            amount=Decimal("30.00"),
            currency="EUR",
            effective_from=timezone.localdate(),
            created_by=self.ltf_finance,
        )

    def _club_batch_payload(self, year: int):
        return {
            "club": self.club.id,
            "license_type": self.license_type.id,
            "member_ids": [self.member.id],
            "year": year,
            "quantity": 1,
            "tax_total": "0.00",
        }

    def _club_eligibility_payload(self, year: int):
        return {
            "club": self.club.id,
            "member_ids": [self.member.id],
            "year": year,
        }

    def test_club_batch_rejects_when_current_year_window_disabled(self):
        self.policy.allow_current_year_order = False
        self.policy.save(update_fields=["allow_current_year_order", "updated_at"])
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            "/api/club-orders/batch/",
            self._club_batch_payload(year=timezone.localdate().year),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_club_eligibility_returns_filtered_license_types(self):
        self.policy.allow_current_year_order = False
        self.policy.save(update_fields=["allow_current_year_order", "updated_at"])

        eligible_type = LicenseType.objects.create(name="Window Open", code="window-open")
        LicensePrice.objects.create(
            license_type=eligible_type,
            amount=Decimal("20.00"),
            currency="EUR",
            effective_from=timezone.localdate(),
            created_by=self.ltf_finance,
        )

        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            "/api/club-orders/eligibility/",
            self._club_eligibility_payload(year=timezone.localdate().year),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        eligible_ids = {item["id"] for item in response.data["eligible_license_types"]}
        self.assertIn(eligible_type.id, eligible_ids)
        self.assertNotIn(self.license_type.id, eligible_ids)

        ineligible = next(
            item for item in response.data["ineligible_license_types"] if item["id"] == self.license_type.id
        )
        reason_codes = {reason["code"] for reason in ineligible["reason_counts"]}
        self.assertIn("current_year_disabled", reason_codes)
        self.assertIn("ineligible_members", ineligible)
        self.assertEqual(len(ineligible["ineligible_members"]), 1)
        self.assertEqual(ineligible["ineligible_members"][0]["member_id"], self.member.id)
        self.assertEqual(
            ineligible["ineligible_members"][0]["reason_code"], "current_year_disabled"
        )
        self.assertIn("availability", ineligible)
        self.assertFalse(ineligible["availability"]["enabled"])
        self.assertFalse(ineligible["availability"]["is_open"])
        self.assertIsNone(ineligible["availability"]["opens_at"])

    def test_club_eligibility_includes_upcoming_window(self):
        today = timezone.localdate()
        opens_on = today + timedelta(days=10)
        if opens_on.year != today.year:
            self.skipTest("Not enough days remain in the year for a future window.")
        self.policy.current_start_month = opens_on.month
        self.policy.current_start_day = opens_on.day
        self.policy.current_end_month = 12
        self.policy.current_end_day = 31
        self.policy.save(
            update_fields=[
                "current_start_month",
                "current_start_day",
                "current_end_month",
                "current_end_day",
                "updated_at",
            ]
        )

        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            "/api/club-orders/eligibility/",
            self._club_eligibility_payload(year=today.year),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ineligible = next(
            item for item in response.data["ineligible_license_types"] if item["id"] == self.license_type.id
        )
        reason_codes = {reason["code"] for reason in ineligible["reason_counts"]}
        self.assertIn("window_closed", reason_codes)
        availability = ineligible["availability"]
        self.assertTrue(availability["enabled"])
        self.assertFalse(availability["is_open"])
        self.assertEqual(availability["window_start"], opens_on.isoformat())
        self.assertEqual(availability["window_end"], date(today.year, 12, 31).isoformat())
        self.assertIsNotNone(availability["opens_at"])
        self.assertTrue(availability["opens_at"].startswith(opens_on.isoformat()))

    def test_club_eligibility_future_price_exposes_opens_at(self):
        missing_price_type = LicenseType.objects.create(
            name="Priced Later",
            code="priced-later",
        )
        LicenseTypePolicy.objects.create(license_type=missing_price_type)
        opens_on = timezone.localdate() + timedelta(days=14)
        LicensePrice.objects.create(
            license_type=missing_price_type,
            amount=Decimal("40.00"),
            currency="EUR",
            effective_from=opens_on,
            created_by=self.ltf_finance,
        )

        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            "/api/club-orders/eligibility/",
            self._club_eligibility_payload(year=timezone.localdate().year),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ineligible = next(
            item
            for item in response.data["ineligible_license_types"]
            if item["id"] == missing_price_type.id
        )
        self.assertIsNotNone(ineligible["availability"]["opens_at"])
        self.assertTrue(ineligible["availability"]["opens_at"].startswith(opens_on.isoformat()))

    def test_club_eligibility_flags_license_type_without_active_price(self):
        missing_price_type = LicenseType.objects.create(
            name="Future Price Type",
            code="future-price-type",
        )
        LicensePrice.objects.create(
            license_type=missing_price_type,
            amount=Decimal("99.00"),
            currency="EUR",
            effective_from=timezone.localdate() + timedelta(days=30),
            created_by=self.ltf_finance,
        )

        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            "/api/club-orders/eligibility/",
            self._club_eligibility_payload(year=timezone.localdate().year),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ineligible = next(
            item
            for item in response.data["ineligible_license_types"]
            if item["id"] == missing_price_type.id
        )
        reason_codes = {reason["code"] for reason in ineligible["reason_counts"]}
        self.assertIn("no_active_price", reason_codes)
        self.assertIn("ineligible_members", ineligible)
        self.assertEqual(len(ineligible["ineligible_members"]), 1)
        self.assertEqual(ineligible["ineligible_members"][0]["member_id"], self.member.id)
        self.assertEqual(ineligible["ineligible_members"][0]["reason_code"], "no_active_price")

    def test_club_eligibility_exposes_duplicate_member_details(self):
        existing_license = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=timezone.localdate().year,
            status=License.Status.ACTIVE,
        )
        self.assertIsNotNone(existing_license.id)

        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            "/api/club-orders/eligibility/",
            self._club_eligibility_payload(year=timezone.localdate().year),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ineligible = next(
            item for item in response.data["ineligible_license_types"] if item["id"] == self.license_type.id
        )
        duplicate_members = [
            item
            for item in ineligible["ineligible_members"]
            if item["reason_code"] == "duplicate_pending_or_active"
        ]
        self.assertEqual(len(duplicate_members), 1)
        self.assertEqual(duplicate_members[0]["member_id"], self.member.id)
        self.assertEqual(duplicate_members[0]["license_status"], License.Status.ACTIVE)
        self.assertTrue(ineligible["availability"]["is_open"])
        self.assertIsNone(ineligible["availability"]["opens_at"])

    def test_club_batch_allows_next_year_when_preorder_enabled(self):
        self.policy.allow_current_year_order = False
        self.policy.allow_next_year_preorder = True
        self.policy.next_start_month = 1
        self.policy.next_start_day = 1
        self.policy.next_end_month = 12
        self.policy.next_end_day = 31
        self.policy.save(
            update_fields=[
                "allow_current_year_order",
                "allow_next_year_preorder",
                "next_start_month",
                "next_start_day",
                "next_end_month",
                "next_end_day",
                "updated_at",
            ]
        )
        self.client.force_authenticate(user=self.club_admin)
        next_year = timezone.localdate().year + 1
        response = self.client.post(
            "/api/club-orders/batch/",
            self._club_batch_payload(year=next_year),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        order = Order.objects.select_related("invoice").get(id=response.data["id"])
        self.assertEqual(order.invoice.status, Invoice.Status.ISSUED)
        self.assertIsNotNone(order.invoice.issued_at)
        created_license = License.objects.filter(
            club=self.club, member=self.member, year=next_year
        ).first()
        self.assertIsNotNone(created_license)
        self.assertEqual(created_license.license_type_id, self.license_type.id)
        history_event = created_license.history_events.first()
        self.assertIsNotNone(history_event)
        self.assertEqual(history_event.status_after, License.Status.PENDING)
        self.assertEqual(history_event.event_type, LicenseHistoryEvent.EventType.ISSUED)

    def test_finance_order_rejects_when_current_year_window_disabled(self):
        self.policy.allow_current_year_order = False
        self.policy.save(update_fields=["allow_current_year_order", "updated_at"])
        self.client.force_authenticate(user=self.ltf_finance)
        response = self.client.post(
            "/api/orders/",
            {
                "club": self.club.id,
                "member": self.member.id,
                "currency": "EUR",
                "tax_total": "0.00",
                "items": [
                    {
                        "license_type": self.license_type.id,
                        "year": timezone.localdate().year,
                        "price_snapshot": "30.00",
                        "quantity": 1,
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_club_batch_allows_free_price_license_type(self):
        LicensePrice.objects.create(
            license_type=self.license_type,
            amount=Decimal("0.00"),
            currency="EUR",
            effective_from=timezone.localdate(),
            created_by=self.ltf_finance,
        )
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            "/api/club-orders/batch/",
            self._club_batch_payload(year=timezone.localdate().year),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get(id=response.data["id"])
        self.assertEqual(order.subtotal, Decimal("0.00"))
        self.assertEqual(order.total, Decimal("0.00"))
        self.assertEqual(order.invoice.status, Invoice.Status.ISSUED)
        self.assertIsNotNone(order.invoice.issued_at)

    def test_club_order_detail_includes_item_member_names(self):
        self.client.force_authenticate(user=self.club_admin)
        created = self.client.post(
            "/api/club-orders/batch/",
            self._club_batch_payload(year=timezone.localdate().year),
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(created.data["member"])
        item = created.data["items"][0]
        self.assertEqual(item["member_id"], self.member.id)
        self.assertEqual(item["member_first_name"], self.member.first_name)
        self.assertEqual(item["member_last_name"], self.member.last_name)
        detail = self.client.get(f"/api/club-orders/{created.data['id']}/")
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertEqual(detail.data["items"][0]["member_id"], self.member.id)
        self.assertEqual(detail.data["items"][0]["member_first_name"], "Iva")


class LicenseActivationRulesTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.ltf_admin = User.objects.create_user(
            username="activation_ltf_admin",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.ltf_finance = User.objects.create_user(
            username="activation_ltf_finance",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
        )
        self.club = Club.objects.create(name="Activation Club", created_by=self.ltf_admin)
        self.member = Member.objects.create(
            club=self.club,
            first_name="Nia",
            last_name="Roy",
        )
        self.license_type = LicenseType.objects.create(name="Activation Annual", code="activation-annual")

    def _create_paid_order_for_license(self, license_record: License):
        order = Order.objects.create(
            club=license_record.club,
            member=license_record.member,
            status=Order.Status.PAID,
            subtotal=Decimal("25.00"),
            tax_total=Decimal("5.00"),
            total=Decimal("30.00"),
        )
        invoice = Invoice.objects.create(
            order=order,
            club=license_record.club,
            member=license_record.member,
            status=Invoice.Status.PAID,
            subtotal=Decimal("25.00"),
            tax_total=Decimal("5.00"),
            total=Decimal("30.00"),
            issued_at=timezone.now(),
            paid_at=timezone.now(),
        )
        OrderItem.objects.create(
            order=order,
            license=license_record,
            price_snapshot=Decimal("30.00"),
            quantity=1,
        )
        return order, invoice

    def _create_pending_order_for_license(self, license_record: License):
        order = Order.objects.create(
            club=license_record.club,
            member=license_record.member,
            status=Order.Status.PENDING,
            subtotal=Decimal("25.00"),
            tax_total=Decimal("5.00"),
            total=Decimal("30.00"),
        )
        invoice = Invoice.objects.create(
            order=order,
            club=license_record.club,
            member=license_record.member,
            status=Invoice.Status.DRAFT,
            subtotal=Decimal("25.00"),
            tax_total=Decimal("5.00"),
            total=Decimal("30.00"),
            issued_at=timezone.now(),
        )
        OrderItem.objects.create(
            order=order,
            license=license_record,
            price_snapshot=Decimal("30.00"),
            quantity=1,
        )
        return order, invoice

    def test_active_license_constraint_blocks_second_active_license(self):
        current_year = timezone.localdate().year
        License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=current_year,
            status=License.Status.ACTIVE,
        )
        with self.assertRaises(IntegrityError):
            License.objects.create(
                member=self.member,
                club=self.club,
                license_type=self.license_type,
                year=current_year + 1,
                status=License.Status.ACTIVE,
            )

    def test_payment_activation_defers_future_license(self):
        future_year = timezone.localdate().year + 1
        license_record = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=future_year,
            status=License.Status.PENDING,
            start_date=date(future_year, 1, 1),
            end_date=date(future_year, 12, 31),
        )
        order = Order.objects.create(
            club=self.club,
            member=self.member,
            status=Order.Status.PENDING,
            subtotal=Decimal("25.00"),
            tax_total=Decimal("5.00"),
            total=Decimal("30.00"),
        )
        Invoice.objects.create(
            order=order,
            club=self.club,
            member=self.member,
            status=Invoice.Status.DRAFT,
            subtotal=Decimal("25.00"),
            tax_total=Decimal("5.00"),
            total=Decimal("30.00"),
        )
        OrderItem.objects.create(
            order=order,
            license=license_record,
            price_snapshot=Decimal("30.00"),
            quantity=1,
        )

        apply_payment_and_activate(
            order,
            actor=self.ltf_finance,
            payment_details={
                "payment_method": "bank_transfer",
                "payment_provider": "manual",
                "payment_reference": "BANK-REF-42",
            },
        )
        order.refresh_from_db()
        license_record.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)
        self.assertEqual(order.invoice.status, Invoice.Status.PAID)
        self.assertEqual(license_record.status, License.Status.PENDING)

    def test_apply_payment_cancels_leftover_pending_payconiq(self):
        today = timezone.localdate()
        license_record = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=today.year,
            status=License.Status.PENDING,
            start_date=today,
            end_date=today + timedelta(days=30),
        )
        order, invoice = self._create_pending_order_for_license(license_record)
        pending = Payment.objects.create(
            invoice=invoice,
            order=order,
            amount=order.total,
            currency=order.currency,
            method=Payment.Method.OTHER,
            provider=Payment.Provider.PAYCONIQ,
            status=Payment.Status.PENDING,
            reference=invoice.invoice_number,
        )
        apply_payment_and_activate(
            order,
            actor=self.ltf_finance,
            payment_details={
                "payment_method": "card",
                "payment_provider": "stripe",
                "payment_reference": "pi_stripe_example",
            },
        )
        pending.refresh_from_db()
        self.assertEqual(pending.status, Payment.Status.CANCELLED)
        self.assertEqual(
            Payment.objects.filter(invoice=invoice, status=Payment.Status.PAID).count(),
            1,
        )

    def test_activate_eligible_paid_licenses_task_activates_pending(self):
        today = timezone.localdate()
        license_record = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=today.year,
            status=License.Status.PENDING,
            start_date=today,
            end_date=today + timedelta(days=30),
        )
        self._create_paid_order_for_license(license_record)
        activated_count = activate_eligible_paid_licenses()
        license_record.refresh_from_db()
        self.assertEqual(activated_count, 1)
        self.assertEqual(license_record.status, License.Status.ACTIVE)

    def test_activate_eligible_paid_licenses_respects_existing_active_license(self):
        today = timezone.localdate()
        License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=today.year,
            status=License.Status.ACTIVE,
            start_date=today - timedelta(days=1),
            end_date=today + timedelta(days=30),
        )
        pending_license = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=today.year + 1,
            status=License.Status.PENDING,
            start_date=today,
            end_date=today + timedelta(days=30),
        )
        self._create_paid_order_for_license(pending_license)
        activated_count = activate_eligible_paid_licenses()
        pending_license.refresh_from_db()
        self.assertEqual(activated_count, 0)
        self.assertEqual(pending_license.status, License.Status.PENDING)

    @override_settings(STRIPE_SECRET_KEY="sk_test_reconcile")
    @patch("licenses.stripe_adapter.retrieve_payment_intent")
    def test_reconcile_pending_stripe_orders_uses_payment_intent(self, payment_intent_mock):
        today = timezone.localdate()
        license_record = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=today.year,
            status=License.Status.PENDING,
            start_date=today,
            end_date=today + timedelta(days=30),
        )
        order, _invoice = self._create_pending_order_for_license(license_record)
        order.stripe_payment_intent_id = "pi_reconcile_123"
        order.save(update_fields=["stripe_payment_intent_id", "updated_at"])

        payment_intent_mock.return_value = {
            "id": "pi_reconcile_123",
            "status": "succeeded",
            "customer": "cus_reconcile_123",
            "charges": {
                "data": [
                    {
                        "payment_method_details": {
                            "card": {
                                "brand": "visa",
                                "last4": "4242",
                                "exp_month": 12,
                                "exp_year": 2030,
                            }
                        }
                    }
                ]
            },
        }

        processed_count = reconcile_pending_stripe_orders()
        self.assertEqual(processed_count, 1)

        order.refresh_from_db()
        license_record.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)
        self.assertEqual(order.invoice.status, Invoice.Status.PAID)
        self.assertEqual(license_record.status, License.Status.ACTIVE)
        self.assertEqual(order.invoice.stripe_customer_id, "cus_reconcile_123")

        payment = Payment.objects.filter(order=order).order_by("-created_at").first()
        self.assertIsNotNone(payment)
        self.assertEqual(payment.status, Payment.Status.PAID)
        self.assertEqual(payment.provider, Payment.Provider.STRIPE)
        self.assertEqual(payment.method, Payment.Method.CARD)

    @override_settings(STRIPE_SECRET_KEY="sk_test_reconcile")
    @patch("licenses.stripe_adapter.retrieve_payment_intent")
    def test_reconcile_pending_stripe_orders_reuses_payment_intent_lookup(
        self, payment_intent_mock
    ):
        today = timezone.localdate()
        second_member = Member.objects.create(
            club=self.club,
            first_name="Ivy",
            last_name="Stone",
        )
        first_license = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=today.year,
            status=License.Status.PENDING,
            start_date=today,
            end_date=today + timedelta(days=30),
        )
        second_license = License.objects.create(
            member=second_member,
            club=self.club,
            license_type=self.license_type,
            year=today.year,
            status=License.Status.PENDING,
            start_date=today,
            end_date=today + timedelta(days=30),
        )

        first_order, _ = self._create_pending_order_for_license(first_license)
        second_order, _ = self._create_pending_order_for_license(second_license)
        for order in (first_order, second_order):
            order.stripe_payment_intent_id = "pi_reconcile_shared"
            order.save(update_fields=["stripe_payment_intent_id", "updated_at"])

        payment_intent_mock.return_value = {
            "id": "pi_reconcile_shared",
            "status": "succeeded",
            "customer": "cus_reconcile_shared",
            "charges": {
                "data": [
                    {
                        "payment_method_details": {
                            "card": {
                                "brand": "visa",
                                "last4": "4242",
                                "exp_month": 12,
                                "exp_year": 2030,
                            }
                        }
                    }
                ]
            },
        }

        processed_count = reconcile_pending_stripe_orders()
        self.assertEqual(processed_count, 2)
        self.assertEqual(payment_intent_mock.call_count, 1)

    @override_settings(STRIPE_SECRET_KEY="sk_test_reconcile")
    @patch("licenses.stripe_adapter.retrieve_payment_intent")
    @patch("licenses.stripe_adapter.retrieve_checkout_session")
    def test_reconcile_pending_stripe_orders_uses_checkout_session(
        self,
        session_mock,
        payment_intent_mock,
    ):
        today = timezone.localdate()
        license_record = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=today.year,
            status=License.Status.PENDING,
            start_date=today,
            end_date=today + timedelta(days=30),
        )
        order, _invoice = self._create_pending_order_for_license(license_record)
        order.stripe_checkout_session_id = "cs_reconcile_123"
        order.save(update_fields=["stripe_checkout_session_id", "updated_at"])

        session_mock.return_value = {
            "id": "cs_reconcile_123",
            "payment_status": "paid",
            "customer": "cus_checkout_123",
            "payment_intent": "pi_from_checkout_123",
        }
        payment_intent_mock.return_value = {
            "id": "pi_from_checkout_123",
            "status": "succeeded",
            "customer": "cus_checkout_123",
            "charges": {
                "data": [
                    {
                        "payment_method_details": {
                            "card": {
                                "brand": "mastercard",
                                "last4": "4444",
                                "exp_month": 8,
                                "exp_year": 2032,
                            }
                        }
                    }
                ]
            },
        }

        processed_count = reconcile_pending_stripe_orders()
        self.assertEqual(processed_count, 1)

        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)
        self.assertEqual(order.stripe_payment_intent_id, "pi_from_checkout_123")
        self.assertEqual(order.invoice.stripe_customer_id, "cus_checkout_123")


class ClubOrderCheckoutTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.ltf_admin = User.objects.create_user(
            username="ltfadmin4",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.club_admin = User.objects.create_user(
            username="clubadmin3",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.club = Club.objects.create(name="Club Checkout", created_by=self.ltf_admin)
        self.club.admins.add(self.club_admin)
        self.member = Member.objects.create(
            club=self.club,
            first_name="Nora",
            last_name="Klein",
        )
        self.license_type = LicenseType.objects.create(
            name="Checkout Annual",
            code="checkout-annual",
        )
        self.license_record = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=2026,
        )
        self.order = Order.objects.create(
            club=self.club,
            member=self.member,
            status=Order.Status.PENDING,
            subtotal=Decimal("25.00"),
            tax_total=Decimal("5.00"),
            total=Decimal("30.00"),
        )
        OrderItem.objects.create(
            order=self.order,
            license=self.license_record,
            price_snapshot=Decimal("30.00"),
            quantity=1,
        )

    @override_settings(STRIPE_SECRET_KEY="sk_test_checkout")
    @patch("licenses.stripe_adapter.create_checkout_session")
    def test_club_checkout_requires_consent_confirmation(self, session_create_mock):
        session_create_mock.return_value = type(
            "Session",
            (),
            {"id": "cs_test_123", "url": "https://stripe.test/session", "payment_intent": "pi_test"},
        )()
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            f"/api/club-orders/{self.order.id}/create-checkout-session/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_club_order_list_uses_lightweight_serializer(self):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.get("/api/club-orders/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(response.data), 1)
        row = response.data[0]
        self.assertIn("item_quantity", row)
        self.assertNotIn("items", row)
        self.assertNotIn("stripe_payment_intent_id", row)

    @override_settings(STRIPE_SECRET_KEY="sk_test_checkout")
    @patch("licenses.stripe_adapter.create_checkout_session")
    def test_club_checkout_success_url_includes_session_id(self, session_create_mock):
        session_create_mock.return_value = type(
            "Session",
            (),
            {"id": "cs_test_123", "url": "https://stripe.test/session", "payment_intent": "pi_test"},
        )()
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            f"/api/club-orders/{self.order.id}/create-checkout-session/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        success_url = session_create_mock.call_args.kwargs["success_url"]
        self.assertIn("session_id={CHECKOUT_SESSION_ID}", success_url)


class CheckoutReturnAreaTests(TestCase):
    def setUp(self):
        self.ltf_admin = User.objects.create_user(
            username="return-ltf-admin",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.ltf_finance = User.objects.create_user(
            username="return-ltf-finance",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
        )
        self.club_admin = User.objects.create_user(
            username="return-club-admin",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
            is_superuser=True,
        )
        self.member_user = User.objects.create_user(
            username="return-member",
            password="pass12345",
            role=User.Roles.MEMBER,
        )
        self.club = Club.objects.create(name="Return Club", created_by=self.ltf_admin)
        self.club.admins.add(self.club_admin)
        self.member = Member.objects.create(
            club=self.club,
            first_name="Nora",
            last_name="Klein",
            user=self.member_user,
        )
        self.order = Order.objects.create(
            club=self.club,
            member=self.member,
            ledger=Order.Ledger.FEDERATION,
            status=Order.Status.PENDING,
            subtotal=Decimal("10.00"),
            tax_total=Decimal("0.00"),
            total=Decimal("10.00"),
        )

    def test_superuser_club_admin_returns_to_the_club_area(self):
        self.assertTrue(self.club_admin.is_superuser)
        self.assertEqual(checkout_return_area(self.club_admin, self.order), "club")

    def test_ltf_finance_returns_to_finance_area(self):
        self.assertEqual(checkout_return_area(self.ltf_finance, self.order), "ltf-finance")

    def test_ltf_admin_returns_to_ltf_area_even_when_superuser(self):
        self.ltf_admin.is_superuser = True
        self.ltf_admin.save(update_fields=["is_superuser"])
        self.assertEqual(checkout_return_area(self.ltf_admin, self.order), "ltf")

    def test_member_on_the_order_returns_to_the_member_area(self):
        self.assertEqual(checkout_return_area(self.member_user, self.order), "member")

    def test_club_ledger_order_returns_to_the_club_area(self):
        coach = User.objects.create_user(
            username="return-coach",
            password="pass12345",
            role=User.Roles.COACH,
        )
        self.order.ledger = Order.Ledger.CLUB
        self.order.save(update_fields=["ledger", "updated_at"])
        self.assertEqual(checkout_return_area(coach, self.order), "club")

    def test_superuser_without_a_dashboard_role_falls_back_to_ops(self):
        operator = User.objects.create_user(
            username="return-ops",
            password="pass12345",
            role="operator",
            is_superuser=True,
        )
        self.assertEqual(checkout_return_area(operator, self.order), "ops")


class StripeConfirmCheckoutTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.ltf_admin = User.objects.create_user(
            username="ltfadmin-confirm",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.club_admin = User.objects.create_user(
            username="clubadmin-confirm",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.other_admin = User.objects.create_user(
            username="clubadmin-other",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.club = Club.objects.create(name="Confirm Club", created_by=self.ltf_admin)
        self.club.admins.add(self.club_admin)
        self.member = Member.objects.create(
            club=self.club,
            first_name="Ivy",
            last_name="Beck",
        )
        self.license_type = LicenseType.objects.create(
            name="Confirm Annual",
            code="confirm-annual",
        )
        today = timezone.localdate()
        self.license_record = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=today.year,
            status=License.Status.PENDING,
            start_date=today,
            end_date=today + timedelta(days=30),
        )
        self.order = Order.objects.create(
            club=self.club,
            member=self.member,
            status=Order.Status.PENDING,
            subtotal=Decimal("25.00"),
            tax_total=Decimal("5.00"),
            total=Decimal("30.00"),
            stripe_checkout_session_id="cs_confirm_123",
        )
        OrderItem.objects.create(
            order=self.order,
            license=self.license_record,
            price_snapshot=Decimal("30.00"),
            quantity=1,
        )
        self.invoice = Invoice.objects.create(
            order=self.order,
            club=self.club,
            member=self.member,
            status=Invoice.Status.ISSUED,
            subtotal=Decimal("25.00"),
            tax_total=Decimal("5.00"),
            total=Decimal("30.00"),
        )

    @override_settings(STRIPE_SECRET_KEY="sk_test_confirm")
    @patch("licenses.stripe_adapter.retrieve_checkout_session")
    def test_confirm_checkout_marks_paid_and_activates_license(self, retrieve_mock):
        retrieve_mock.return_value = {
            "id": "cs_confirm_123",
            "payment_status": "paid",
            "payment_intent": "pi_confirm_123",
            "customer": "cus_confirm_123",
            "metadata": {"order_id": str(self.order.id)},
        }
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            "/api/stripe/confirm-checkout/",
            {"session_id": "cs_confirm_123"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "paid")
        self.assertEqual(response.data["order_id"], self.order.id)
        self.assertEqual(response.data["return_area"], "club")
        self.order.refresh_from_db()
        self.invoice.refresh_from_db()
        self.license_record.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PAID)
        self.assertEqual(self.invoice.status, Invoice.Status.PAID)
        self.assertEqual(self.license_record.status, License.Status.ACTIVE)

    @override_settings(STRIPE_SECRET_KEY="sk_test_confirm")
    @patch("licenses.stripe_adapter.retrieve_checkout_session")
    def test_confirm_checkout_pending_when_stripe_not_paid(self, retrieve_mock):
        retrieve_mock.return_value = {
            "id": "cs_confirm_123",
            "payment_status": "unpaid",
            "payment_intent": "pi_confirm_123",
            "metadata": {"order_id": str(self.order.id)},
        }
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            "/api/stripe/confirm-checkout/",
            {"session_id": "cs_confirm_123"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "pending")
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PENDING)

    @override_settings(STRIPE_SECRET_KEY="sk_test_confirm")
    def test_confirm_checkout_is_idempotent_when_already_paid(self):
        self.order.status = Order.Status.PAID
        self.order.save(update_fields=["status", "updated_at"])
        self.invoice.status = Invoice.Status.PAID
        self.invoice.save(update_fields=["status", "updated_at"])
        self.license_record.status = License.Status.ACTIVE
        self.license_record.save(update_fields=["status", "updated_at"])
        self.client.force_authenticate(user=self.club_admin)
        with patch("licenses.stripe_adapter.retrieve_checkout_session") as retrieve_mock:
            response = self.client.post(
                "/api/stripe/confirm-checkout/",
                {"session_id": "cs_confirm_123"},
                format="json",
            )
            retrieve_mock.assert_not_called()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "paid")

    @override_settings(STRIPE_SECRET_KEY="sk_test_confirm")
    @patch("licenses.stripe_adapter.retrieve_payment_intent")
    @patch("licenses.stripe_adapter.retrieve_checkout_session")
    def test_confirm_checkout_reads_order_id_from_a_session_object(self, retrieve_mock, intent_mock):
        class _Meta:
            order_id = str(self.order.id)

        class _Session:
            id = "cs_from_metadata"
            payment_status = "paid"
            payment_intent = "pi_from_metadata"
            customer = "cus_from_metadata"
            metadata = _Meta()

        retrieve_mock.return_value = _Session()
        intent_mock.return_value = {}
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            "/api/stripe/confirm-checkout/",
            {"session_id": "cs_from_metadata"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "paid")
        self.order.refresh_from_db()
        self.license_record.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PAID)
        self.assertEqual(self.license_record.status, License.Status.ACTIVE)
        self.assertEqual(self.order.stripe_checkout_session_id, "cs_from_metadata")

    def test_confirm_checkout_rejects_other_club_admin(self):
        self.client.force_authenticate(user=self.other_admin)
        response = self.client.post(
            "/api/stripe/confirm-checkout/",
            {"session_id": "cs_confirm_123"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class StripeWebhookSignatureTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.ltf_admin = User.objects.create_user(
            username="ltfadmin3",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.member_user = User.objects.create_user(
            username="member-consent",
            password="pass12345",
            role=User.Roles.MEMBER,
        )
        self.member_user.give_consent()
        self.club = Club.objects.create(name="Webhook Club", created_by=self.ltf_admin)
        self.member = Member.objects.create(
            club=self.club,
            first_name="Lena",
            last_name="Fox",
            user=self.member_user,
        )
        self.order = Order.objects.create(
            club=self.club,
            member=self.member,
            subtotal=Decimal("25.00"),
            tax_total=Decimal("5.00"),
            total=Decimal("30.00"),
        )
        self.invoice = Invoice.objects.create(
            order=self.order,
            club=self.club,
            member=self.member,
            status=Invoice.Status.DRAFT,
            subtotal=Decimal("25.00"),
            tax_total=Decimal("5.00"),
            total=Decimal("30.00"),
        )

    def _sign_payload(self, payload: str, secret: str) -> str:
        timestamp = int(time.time())
        signed_payload = f"{timestamp}.{payload}"
        signature = hmac.new(
            secret.encode("utf-8"),
            signed_payload.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return f"t={timestamp},v1={signature}"

    @override_settings(STRIPE_WEBHOOK_SECRET="whsec_test")
    def test_webhook_rejects_invalid_signature(self):
        payload = json.dumps(
            {
                "type": "payment_intent.succeeded",
                "data": {"object": {"metadata": {"order_id": str(self.order.id)}}},
            }
        )
        response = self.client.post(
            "/api/stripe/webhook/",
            data=payload,
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE="t=123,v1=invalid",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    @override_settings(
        STRIPE_WEBHOOK_SECRET="whsec_test",
        CELERY_TASK_ALWAYS_EAGER=True,
        CELERY_TASK_EAGER_PROPAGATES=True,
    )
    def test_webhook_accepts_valid_signature(self):
        payload = json.dumps(
            {
                "type": "payment_intent.succeeded",
                "data": {
                    "object": {
                        "id": "pi_test_123",
                        "metadata": {"order_id": str(self.order.id)},
                    }
                },
            }
        )
        signature = self._sign_payload(payload, "whsec_test")
        response = self.client.post(
            "/api/stripe/webhook/",
            data=payload,
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE=signature,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PAID)
        payment = Payment.objects.filter(order=self.order).order_by("-created_at").first()
        self.assertIsNotNone(payment)
        self.assertEqual(payment.status, Payment.Status.PAID)
        self.assertEqual(payment.provider, Payment.Provider.STRIPE)
        self.assertEqual(payment.method, Payment.Method.CARD)
        self.assertTrue(
            FinanceAuditLog.objects.filter(order=self.order, action="order.paid").exists()
        )

    @override_settings(
        STRIPE_WEBHOOK_SECRET="whsec_test",
        CELERY_TASK_ALWAYS_EAGER=True,
        CELERY_TASK_EAGER_PROPAGATES=True,
    )
    def test_signed_checkout_session_activates_the_license(self):
        today = timezone.localdate()
        license_type = LicenseType.objects.create(name="Webhook Annual", code="webhook-annual")
        license_record = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=license_type,
            year=today.year,
            status=License.Status.PENDING,
            start_date=today,
            end_date=today + timedelta(days=30),
        )
        OrderItem.objects.create(
            order=self.order,
            license=license_record,
            price_snapshot=Decimal("30.00"),
            quantity=1,
        )
        payload = json.dumps(
            {
                "id": "evt_checkout_1",
                "object": "event",
                "type": "checkout.session.completed",
                "data": {
                    "object": {
                        "id": "cs_webhook_123",
                        "object": "checkout.session",
                        "payment_intent": "pi_webhook_123",
                        "customer": "cus_webhook_123",
                        "metadata": {"order_id": str(self.order.id)},
                    }
                },
            }
        )
        signature = self._sign_payload(payload, "whsec_test")
        with patch("licenses.stripe_adapter.retrieve_payment_intent", return_value={}):
            response = self.client.post(
                "/api/stripe/webhook/",
                data=payload,
                content_type="application/json",
                HTTP_STRIPE_SIGNATURE=signature,
            )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.order.refresh_from_db()
        license_record.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PAID)
        self.assertEqual(self.order.stripe_checkout_session_id, "cs_webhook_123")
        self.assertEqual(license_record.status, License.Status.ACTIVE)

    @override_settings(
        STRIPE_WEBHOOK_SECRET="whsec_test",
        CELERY_TASK_ALWAYS_EAGER=True,
        CELERY_TASK_EAGER_PROPAGATES=True,
    )
    def test_webhook_allows_processing_without_consent(self):
        no_consent_user = User.objects.create_user(
            username="member-no-consent",
            password="pass12345",
            role=User.Roles.MEMBER,
        )
        member = Member.objects.create(
            club=self.club,
            first_name="No",
            last_name="Consent",
            user=no_consent_user,
        )
        order = Order.objects.create(
            club=self.club,
            member=member,
            subtotal=Decimal("25.00"),
            tax_total=Decimal("5.00"),
            total=Decimal("30.00"),
        )
        payload = json.dumps(
            {
                "type": "payment_intent.succeeded",
                "data": {
                    "object": {
                        "id": "pi_test_999",
                        "metadata": {"order_id": str(order.id)},
                    }
                },
            }
        )
        signature = self._sign_payload(payload, "whsec_test")
        response = self.client.post(
            "/api/stripe/webhook/",
            data=payload,
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE=signature,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)
        self.assertFalse(
            FinanceAuditLog.objects.filter(order=order, action="order.payment_blocked").exists()
        )
        self.assertTrue(
            FinanceAuditLog.objects.filter(order=order, action="order.paid").exists()
        )


class PayconiqPaymentTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.ltf_admin = User.objects.create_user(
            username="ltfadmin-payconiq",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.club_admin = User.objects.create_user(
            username="clubadmin-payconiq",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.other_club_admin = User.objects.create_user(
            username="clubadmin-other",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.club = Club.objects.create(name="Payconiq Club", created_by=self.ltf_admin)
        self.club.admins.add(self.club_admin)
        self.member = Member.objects.create(
            club=self.club,
            first_name="Pay",
            last_name="Coniq",
        )
        self.order = Order.objects.create(
            club=self.club,
            member=self.member,
            subtotal=Decimal("25.00"),
            tax_total=Decimal("5.00"),
            total=Decimal("30.00"),
        )
        self.invoice = Invoice.objects.create(
            order=self.order,
            club=self.club,
            member=self.member,
            subtotal=Decimal("25.00"),
            tax_total=Decimal("5.00"),
            total=Decimal("30.00"),
        )

    def _http_response(self, payload):
        class MockHttpResponse:
            def __init__(self, body):
                self._body = body.encode("utf-8")

            def read(self):
                return self._body

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_val, exc_tb):
                return False

        return MockHttpResponse(json.dumps(payload))

    @override_settings(PAYCONIQ_MODE="mock", PAYCONIQ_BASE_URL="https://payconiq.mock")
    def test_club_admin_can_create_payconiq_payment(self):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            "/api/payconiq/create/",
            {"invoice_id": self.invoice.id},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["provider"], "payconiq")
        self.assertTrue(response.data["payconiq_payment_url"].startswith("https://payconiq.mock"))
        self.assertTrue(
            FinanceAuditLog.objects.filter(order=self.order, action="payconiq.created").exists()
        )

    @override_settings(
        PAYCONIQ_MODE="aggregator",
        PAYCONIQ_API_KEY="sandbox_api_key",
        PAYCONIQ_MERCHANT_ID="merchant_sandbox_123",
        PAYCONIQ_BASE_URL="https://sandbox-aggregator.example.test",
        PAYCONIQ_CREATE_PATH="/v1/payments",
        PAYCONIQ_STATUS_PATH="/v1/payments/{payment_id}",
        PAYCONIQ_TIMEOUT_SECONDS=5,
        PAYCONIQ_AUTH_SCHEME="Bearer",
    )
    @patch("licenses.payconiq.urlopen")
    def test_aggregator_create_payment_success(self, urlopen_mock):
        urlopen_mock.return_value = self._http_response(
            {
                "id": "agg_payment_123",
                "checkout_url": "https://pay.example.test/checkout/agg_payment_123",
                "status": "created",
            }
        )
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            "/api/payconiq/create/",
            {"invoice_id": self.invoice.id},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["provider"], "payconiq")
        self.assertEqual(response.data["payconiq_status"], "PENDING")
        self.assertEqual(response.data["payconiq_payment_id"], "agg_payment_123")
        self.assertEqual(
            response.data["payconiq_payment_url"],
            "https://pay.example.test/checkout/agg_payment_123",
        )

        request_obj = urlopen_mock.call_args.args[0]
        self.assertEqual(
            request_obj.full_url, "https://sandbox-aggregator.example.test/v1/payments"
        )
        header_map = {key.lower(): value for key, value in request_obj.header_items()}
        self.assertEqual(header_map.get("authorization"), "Bearer sandbox_api_key")
        self.assertEqual(header_map.get("x-merchant-id"), "merchant_sandbox_123")

        request_payload = json.loads(request_obj.data.decode("utf-8"))
        self.assertEqual(request_payload["reference"], self.invoice.invoice_number)
        self.assertEqual(request_payload["currency"], "EUR")
        self.assertEqual(request_payload["amount"], "30.00")

    @override_settings(
        PAYCONIQ_MODE="aggregator",
        PAYCONIQ_API_KEY="sandbox_api_key",
        PAYCONIQ_MERCHANT_ID="merchant_sandbox_123",
        PAYCONIQ_BASE_URL="https://sandbox-aggregator.example.test",
        PAYCONIQ_CREATE_PATH="/v1/payments",
        PAYCONIQ_STATUS_PATH="/v1/payments/{payment_id}",
    )
    @patch("licenses.payconiq.urlopen")
    def test_aggregator_status_paid_is_idempotent(self, urlopen_mock):
        urlopen_mock.side_effect = [
            self._http_response(
                {
                    "id": "agg_payment_456",
                    "checkout_url": "https://pay.example.test/checkout/agg_payment_456",
                    "status": "open",
                }
            ),
            self._http_response({"id": "agg_payment_456", "status": "succeeded"}),
            self._http_response({"id": "agg_payment_456", "status": "succeeded"}),
        ]
        self.client.force_authenticate(user=self.club_admin)
        create_response = self.client.post(
            "/api/payconiq/create/",
            {"invoice_id": self.invoice.id},
            format="json",
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        payment_id = create_response.data["id"]

        first_status_response = self.client.get(f"/api/payconiq/{payment_id}/status/")
        second_status_response = self.client.get(f"/api/payconiq/{payment_id}/status/")
        self.assertEqual(first_status_response.status_code, status.HTTP_200_OK)
        self.assertEqual(second_status_response.status_code, status.HTTP_200_OK)
        self.assertEqual(first_status_response.data["payconiq_status"], "PAID")
        self.assertEqual(second_status_response.data["payconiq_status"], "PAID")
        self.assertEqual(first_status_response.data["status"], Payment.Status.PAID)
        self.assertEqual(second_status_response.data["status"], Payment.Status.PAID)

        self.order.refresh_from_db()
        self.invoice.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PAID)
        self.assertEqual(self.invoice.status, Invoice.Status.PAID)
        self.assertEqual(
            Payment.objects.filter(order=self.order, provider=Payment.Provider.PAYCONIQ).count(),
            1,
        )
        self.assertEqual(
            FinanceAuditLog.objects.filter(order=self.order, action="order.paid").count(),
            1,
        )

    @override_settings(
        PAYCONIQ_MODE="aggregator",
        PAYCONIQ_API_KEY="secret_api_key",
        PAYCONIQ_MERCHANT_ID="merchant_sandbox_123",
        PAYCONIQ_BASE_URL="https://sandbox-aggregator.example.test",
        PAYCONIQ_CREATE_PATH="/v1/payments",
    )
    @patch("licenses.payconiq.urlopen", side_effect=URLError("connection refused"))
    def test_aggregator_create_payment_returns_sanitized_provider_error(self, urlopen_mock):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            "/api/payconiq/create/",
            {"invoice_id": self.invoice.id},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_502_BAD_GATEWAY)
        self.assertIn("unavailable", response.data["detail"].lower())
        self.assertNotIn("secret_api_key", response.data["detail"])
        urlopen_mock.assert_called_once()

    @override_settings(
        PAYCONIQ_MODE="aggregator",
        PAYCONIQ_API_KEY="",
        PAYCONIQ_MERCHANT_ID="",
        PAYCONIQ_BASE_URL="https://sandbox-aggregator.example.test",
        PAYCONIQ_CREATE_PATH="/v1/payments",
    )
    @patch("licenses.payconiq.urlopen")
    def test_aggregator_create_payment_requires_credentials(self, urlopen_mock):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            "/api/payconiq/create/",
            {"invoice_id": self.invoice.id},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertIn("configuration is incomplete", response.data["detail"].lower())
        urlopen_mock.assert_not_called()

    @override_settings(PAYCONIQ_MODE="mock")
    def test_club_admin_blocked_for_other_club(self):
        other_club = Club.objects.create(name="Other Club", created_by=self.ltf_admin)
        other_member = Member.objects.create(
            club=other_club,
            first_name="Other",
            last_name="Club",
        )
        other_order = Order.objects.create(
            club=other_club,
            member=other_member,
            subtotal=Decimal("25.00"),
            tax_total=Decimal("5.00"),
            total=Decimal("30.00"),
        )
        other_invoice = Invoice.objects.create(
            order=other_order,
            club=other_club,
            member=other_member,
            subtotal=Decimal("25.00"),
            tax_total=Decimal("5.00"),
            total=Decimal("30.00"),
        )

        self.client.force_authenticate(user=self.other_club_admin)
        response = self.client.post(
            "/api/payconiq/create/",
            {"invoice_id": other_invoice.id},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    @override_settings(PAYCONIQ_MODE="mock")
    def test_payconiq_status_endpoint(self):
        self.client.force_authenticate(user=self.club_admin)
        create_response = self.client.post(
            "/api/payconiq/create/",
            {"invoice_id": self.invoice.id},
            format="json",
        )
        payment_id = create_response.data["id"]
        status_response = self.client.get(f"/api/payconiq/{payment_id}/status/")
        self.assertEqual(status_response.status_code, status.HTTP_200_OK)
        self.assertEqual(status_response.data["payconiq_status"], "PENDING")

    @override_settings(PAYCONIQ_MODE="mock")
    @patch("licenses.views.get_status", return_value="PAID")
    def test_payconiq_status_paid_finalizes_order_and_invoice(self, status_mock):
        self.client.force_authenticate(user=self.club_admin)
        create_response = self.client.post(
            "/api/payconiq/create/",
            {"invoice_id": self.invoice.id},
            format="json",
        )
        payment_id = create_response.data["id"]

        status_response = self.client.get(f"/api/payconiq/{payment_id}/status/")
        self.assertEqual(status_response.status_code, status.HTTP_200_OK)
        self.assertEqual(status_response.data["payconiq_status"], "PAID")
        self.assertEqual(status_response.data["status"], Payment.Status.PAID)

        self.order.refresh_from_db()
        self.invoice.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PAID)
        self.assertEqual(self.invoice.status, Invoice.Status.PAID)
        self.assertIsNotNone(self.invoice.paid_at)
        self.assertTrue(
            FinanceAuditLog.objects.filter(order=self.order, action="order.paid").exists()
        )

    @override_settings(PAYCONIQ_MODE="mock")
    def test_payconiq_create_rejected_when_invoice_already_paid(self):
        self.invoice.status = Invoice.Status.PAID
        self.invoice.paid_at = timezone.now()
        self.invoice.save(update_fields=["status", "paid_at", "updated_at"])
        self.order.status = Order.Status.PAID
        self.order.save(update_fields=["status", "updated_at"])
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            "/api/payconiq/create/",
            {"invoice_id": self.invoice.id},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("already paid", response.data["detail"].lower())

    @override_settings(
        PAYCONIQ_MODE="mock",
        INVOICE_SEPA_BENEFICIARY="LTF License Manager",
        INVOICE_SEPA_IBAN="LU123000000000000000",
        INVOICE_SEPA_BIC="TESTBIC",
        INVOICE_SEPA_REMITTANCE_PREFIX="Invoice",
    )
    def test_invoice_context_does_not_embed_payment_qr_codes(self):
        self.client.force_authenticate(user=self.club_admin)
        self.client.post(
            "/api/payconiq/create/",
            {"invoice_id": self.invoice.id},
            format="json",
        )
        context = build_invoice_context(self.invoice)
        self.assertNotIn("payconiq_qr", context)
        self.assertNotIn("sepa_qr", context)
        self.assertNotIn("sepa_slot_qr", context)
        self.assertNotIn("wero_slot_qr", context)
        self.assertNotIn("payconiq_url", context)
        self.assertNotIn("data:image/png;base64", str(context))


class OverviewApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.ltf_admin = User.objects.create_user(
            username="overview-ltf-admin",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.ltf_finance = User.objects.create_user(
            username="overview-ltf-finance",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
        )

        self.club_one = Club.objects.create(name="Overview Club A", created_by=self.ltf_admin)
        self.club_two = Club.objects.create(name="Overview Club B", created_by=self.ltf_admin)
        self.club_one.admins.add(self.ltf_admin)

        self.member_active_with_id = Member.objects.create(
            club=self.club_one,
            first_name="Ari",
            last_name="One",
            ltf_licenseid="LTF-100",
            is_active=True,
        )
        self.member_active_missing_id = Member.objects.create(
            club=self.club_one,
            first_name="Bea",
            last_name="Two",
            ltf_licenseid="",
            is_active=True,
        )
        Member.objects.create(
            club=self.club_two,
            first_name="Cid",
            last_name="Three",
            ltf_licenseid="LTF-200",
            is_active=False,
        )

        self.license_type_paid = LicenseType.objects.create(name="Overview Paid", code="overview-paid")
        self.license_type_special = LicenseType.objects.create(
            name="Overview Special",
            code="overview-special",
        )
        LicensePrice.objects.create(
            license_type=self.license_type_paid,
            amount=Decimal("30.00"),
            currency="EUR",
            effective_from=timezone.localdate() - timedelta(days=1),
            created_by=self.ltf_finance,
        )
        LicensePrice.objects.create(
            license_type=self.license_type_special,
            amount=Decimal("45.00"),
            currency="EUR",
            effective_from=timezone.localdate() + timedelta(days=30),
            created_by=self.ltf_finance,
        )

        self.license_active = License.objects.create(
            member=self.member_active_with_id,
            club=self.club_one,
            license_type=self.license_type_paid,
            year=timezone.localdate().year,
            status=License.Status.ACTIVE,
            start_date=timezone.localdate() - timedelta(days=10),
            end_date=timezone.localdate() + timedelta(days=10),
        )
        self.license_pending = License.objects.create(
            member=self.member_active_with_id,
            club=self.club_one,
            license_type=self.license_type_paid,
            year=timezone.localdate().year + 1,
            status=License.Status.PENDING,
        )
        License.objects.create(
            member=self.member_active_missing_id,
            club=self.club_one,
            license_type=self.license_type_paid,
            year=timezone.localdate().year - 1,
            status=License.Status.EXPIRED,
        )
        License.objects.create(
            member=self.member_active_missing_id,
            club=self.club_one,
            license_type=self.license_type_paid,
            year=timezone.localdate().year - 2,
            status=License.Status.REVOKED,
        )

        self.order_draft = Order.objects.create(
            club=self.club_one,
            member=self.member_active_with_id,
            status=Order.Status.DRAFT,
            currency="EUR",
            subtotal=Decimal("30.00"),
            total=Decimal("30.00"),
        )
        self.order_pending = Order.objects.create(
            club=self.club_one,
            member=self.member_active_with_id,
            status=Order.Status.PENDING,
            currency="EUR",
            subtotal=Decimal("30.00"),
            total=Decimal("30.00"),
        )
        self.order_paid = Order.objects.create(
            club=self.club_one,
            member=self.member_active_with_id,
            status=Order.Status.PAID,
            currency="EUR",
            subtotal=Decimal("30.00"),
            total=Decimal("30.00"),
        )
        self.order_cancelled = Order.objects.create(
            club=self.club_one,
            member=self.member_active_with_id,
            status=Order.Status.CANCELLED,
            currency="EUR",
            subtotal=Decimal("30.00"),
            total=Decimal("30.00"),
        )
        self.order_refunded = Order.objects.create(
            club=self.club_one,
            member=self.member_active_with_id,
            status=Order.Status.REFUNDED,
            currency="EUR",
            subtotal=Decimal("30.00"),
            total=Decimal("30.00"),
        )
        OrderItem.objects.create(
            order=self.order_paid,
            license=self.license_pending,
            price_snapshot=Decimal("30.00"),
            quantity=1,
        )

        self.invoice_issued_old = Invoice.objects.create(
            order=self.order_draft,
            club=self.club_one,
            member=self.member_active_with_id,
            status=Invoice.Status.ISSUED,
            currency="EUR",
            subtotal=Decimal("30.00"),
            total=Decimal("30.00"),
            issued_at=timezone.now() - timedelta(days=8),
        )
        self.invoice_paid = Invoice.objects.create(
            order=self.order_paid,
            club=self.club_one,
            member=self.member_active_with_id,
            status=Invoice.Status.PAID,
            currency="EUR",
            subtotal=Decimal("30.00"),
            total=Decimal("30.00"),
            paid_at=timezone.now(),
        )
        Invoice.objects.create(
            order=self.order_pending,
            club=self.club_one,
            member=self.member_active_with_id,
            status=Invoice.Status.DRAFT,
            currency="EUR",
            subtotal=Decimal("30.00"),
            total=Decimal("30.00"),
        )
        Invoice.objects.create(
            order=self.order_cancelled,
            club=self.club_one,
            member=self.member_active_with_id,
            status=Invoice.Status.VOID,
            currency="EUR",
            subtotal=Decimal("30.00"),
            total=Decimal("30.00"),
        )

        Payment.objects.create(
            invoice=self.invoice_paid,
            order=self.order_paid,
            amount=Decimal("30.00"),
            currency="EUR",
            status=Payment.Status.PAID,
            paid_at=timezone.now(),
            created_by=self.ltf_finance,
        )
        Payment.objects.create(
            invoice=self.invoice_issued_old,
            order=self.order_draft,
            amount=Decimal("30.00"),
            currency="EUR",
            status=Payment.Status.FAILED,
            created_by=self.ltf_finance,
        )

        FinanceAuditLog.objects.create(
            action="invoice.created",
            message="Overview test event",
            actor=self.ltf_finance,
            club=self.club_one,
            order=self.order_draft,
            invoice=self.invoice_issued_old,
        )

    def test_ltf_admin_overview_requires_ltf_admin_role(self):
        self.client.force_authenticate(user=self.ltf_finance)
        response = self.client.get("/api/dashboard/overview/ltf-admin/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_ltf_admin_overview_hides_finance_fields(self):
        self.client.force_authenticate(user=self.ltf_admin)
        response = self.client.get("/api/dashboard/overview/ltf-admin/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("cards", response.data)
        self.assertNotIn("currency", response.data)
        self.assertNotIn("recent_activity", response.data)
        self.assertEqual(response.data["cards"]["total_clubs"], 2)
        self.assertEqual(response.data["cards"]["active_members"], 2)
        self.assertEqual(response.data["cards"]["active_licenses"], 1)

    def test_ltf_admin_overview_action_queue_links_include_issue_filters(self):
        cache.clear()
        self.client.force_authenticate(user=self.ltf_admin)
        response = self.client.get("/api/dashboard/overview/ltf-admin/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        queue = {item["key"]: item for item in response.data["action_queue"]}
        self.assertEqual(
            queue["clubs_without_admin"]["link"]["path"],
            "/dashboard/ltf/club-admins?issue=no_admin",
        )
        self.assertEqual(
            queue["members_missing_ltf_licenseid"]["link"]["path"],
            "/dashboard/ltf/members?issue=missing_ltf_licenseid",
        )
        self.assertEqual(
            queue["members_without_active_or_pending_license"]["link"]["path"],
            "/dashboard/ltf/members?issue=no_valid_license",
        )

    def test_ltf_finance_overview_requires_ltf_finance_role(self):
        self.client.force_authenticate(user=self.ltf_admin)
        response = self.client.get("/api/dashboard/overview/ltf-finance/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_ltf_finance_overview_contains_finance_metrics(self):
        cache.clear()
        self.client.force_authenticate(user=self.ltf_finance)
        response = self.client.get("/api/dashboard/overview/ltf-finance/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["cards"]["received_orders"], 2)
        self.assertEqual(response.data["cards"]["delivered_orders"], 1)
        self.assertEqual(response.data["cards"]["cancelled_orders"], 2)
        self.assertGreaterEqual(
            response.data["cards"]["pricing_coverage"]["missing_active_price"],
            1,
        )
        self.assertTrue(
            any(
                item["key"] == "license_types_without_active_price"
                for item in response.data["action_queue"]
            )
        )
        finance_queue = {item["key"]: item for item in response.data["action_queue"]}
        self.assertEqual(
            finance_queue["issued_invoices_overdue_7d"]["link"]["path"],
            "/dashboard/ltf-finance/invoices?issue=overdue_7d",
        )
        self.assertEqual(
            finance_queue["license_types_without_active_price"]["link"]["path"],
            "/dashboard/ltf-finance/license-settings?issue=missing_price",
        )
        self.assertEqual(
            finance_queue["paid_orders_with_pending_licenses"]["link"]["path"],
            "/dashboard/ltf-finance/orders?issue=paid_pending_licenses",
        )
        self.assertEqual(
            finance_queue["failed_or_cancelled_payments_30d"]["link"]["path"],
            "/dashboard/ltf-finance/payments?issue=failed_or_cancelled_30d",
        )
        activity = response.data["recent_activity"]
        self.assertGreaterEqual(len(activity), 1)
        invoice_created = next(item for item in activity if item["action"] == "invoice.created")
        self.assertEqual(invoice_created["club_name"], self.club_one.name)
        self.assertEqual(invoice_created["order_number"], self.order_draft.order_number)
        self.assertEqual(invoice_created["invoice_number"], self.invoice_issued_old.invoice_number)
        self.assertNotEqual(invoice_created["club_name"], invoice_created["club_id"])


class FinanceBooksTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.ltf_finance = User.objects.create_user(
            username="booksfinance",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
        )
        self.club_admin = User.objects.create_user(
            username="booksclub",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.club = Club.objects.create(name="Books Club", created_by=self.ltf_finance)
        self.category, _ = ExpenseCategory.objects.get_or_create(
            code="competitions",
            defaults={"name": "Competitions & events", "sort_order": 10},
        )
        self.member = Member.objects.create(
            club=self.club,
            first_name="Lea",
            last_name="Weber",
        )
        self.license_type = LicenseType.objects.create(
            name="Books Annual",
            code="books-annual",
        )
        LicensePrice.objects.create(
            license_type=self.license_type,
            amount=Decimal("40.00"),
            currency="EUR",
            effective_from=date(2026, 1, 1),
        )

    def _create_paid_invoice(self, total="40.00"):
        order = Order.objects.create(
            club=self.club,
            member=self.member,
            status=Order.Status.PAID,
            currency="EUR",
            subtotal=Decimal(total),
            total=Decimal(total),
        )
        license_record = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=2026,
        )
        OrderItem.objects.create(
            order=order,
            license=license_record,
            price_snapshot=Decimal(total),
            quantity=1,
        )
        issued_at = timezone.make_aware(datetime(2026, 3, 10))
        invoice = Invoice.objects.create(
            order=order,
            club=self.club,
            member=self.member,
            status=Invoice.Status.PAID,
            currency="EUR",
            subtotal=Decimal(total),
            total=Decimal(total),
            issued_at=issued_at,
            paid_at=issued_at,
        )
        Payment.objects.create(
            invoice=invoice,
            order=order,
            amount=Decimal(total),
            currency="EUR",
            status=Payment.Status.PAID,
            paid_at=issued_at,
        )
        return invoice

    def test_finance_can_record_and_pay_expense(self):
        self.client.force_authenticate(user=self.ltf_finance)
        create_response = self.client.post(
            "/api/expenses/",
            {
                "category": self.category.id,
                "description": "ETU championship entry",
                "payee": "ETU",
                "amount": "250.00",
                "expense_date": "2026-04-02",
                "currency": "EUR",
            },
            format="json",
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_response.data["status"], Expense.Status.RECORDED)
        self.assertTrue(create_response.data["expense_number"].startswith("EXP-2026-"))
        expense_id = create_response.data["id"]
        paid_response = self.client.post(
            f"/api/expenses/{expense_id}/mark-paid/",
            {"payment_method": "bank_transfer", "reference": "VIR-44"},
            format="json",
        )
        self.assertEqual(paid_response.status_code, status.HTTP_200_OK)
        self.assertEqual(paid_response.data["status"], Expense.Status.PAID)
        self.assertTrue(
            FinanceAuditLog.objects.filter(action="expense.created").exists()
        )
        self.assertTrue(
            FinanceAuditLog.objects.filter(action="expense.paid").exists()
        )

    def test_finance_can_record_other_income(self):
        self.client.force_authenticate(user=self.ltf_finance)
        category, _ = IncomeCategory.objects.get_or_create(
            code="donations",
            defaults={"name": "Donations", "sort_order": 30},
        )
        response = self.client.post(
            "/api/incomes/",
            {
                "category": category.id,
                "description": "Club anniversary donation",
                "payer": "Private donor",
                "amount": "75.00",
                "income_date": "2026-04-10",
                "payment_method": "bank_transfer",
                "reference": "DON-2026-01",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["status"], Income.Status.RECEIVED)
        self.assertTrue(response.data["income_number"].startswith("INC-2026-"))
        self.assertTrue(FinanceAuditLog.objects.filter(action="income.created").exists())

    def test_non_finance_cannot_create_expense(self):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            "/api/expenses/",
            {
                "category": self.category.id,
                "description": "Blocked",
                "amount": "10.00",
                "expense_date": "2026-04-02",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_report_balances_and_excel_export(self):
        self._create_paid_invoice("40.00")
        unpaid_order = Order.objects.create(
            club=self.club,
            status=Order.Status.PENDING,
            currency="EUR",
            total=Decimal("80.00"),
        )
        Invoice.objects.create(
            order=unpaid_order,
            club=self.club,
            status=Invoice.Status.ISSUED,
            currency="EUR",
            total=Decimal("80.00"),
            issued_at=timezone.make_aware(datetime(2026, 5, 1)),
        )
        Expense.objects.create(
            category=self.category,
            description="Mats",
            payee="Supplier",
            amount=Decimal("25.00"),
            expense_date=date(2026, 4, 15),
            status=Expense.Status.PAID,
            paid_at=timezone.make_aware(datetime(2026, 4, 16)),
            payment_method=Payment.Method.BANK_TRANSFER,
        )
        Expense.objects.create(
            category=self.category,
            description="Insurance installment",
            payee="AXA",
            amount=Decimal("15.00"),
            expense_date=date(2026, 6, 1),
            status=Expense.Status.RECORDED,
        )
        income_category, _ = IncomeCategory.objects.get_or_create(
            code="subsidies",
            defaults={"name": "Government subsidies", "sort_order": 10},
        )
        Income.objects.create(
            category=income_category,
            description="Ministry of Sport annual subsidy",
            payer="Ministry of Sport",
            amount=Decimal("50.00"),
            income_date=date(2026, 4, 1),
            status=Income.Status.RECEIVED,
            received_at=timezone.make_aware(datetime(2026, 4, 1)),
        )
        FinanceYearOpening.objects.create(year=2026, opening_cash=Decimal("100.00"))
        self.client.force_authenticate(user=self.ltf_finance)
        report_response = self.client.get("/api/finance-reports/", {"year": 2026})
        self.assertEqual(report_response.status_code, status.HTTP_200_OK)
        data = report_response.data
        self.assertEqual(data["income_statement"]["revenue_license_fees"], "120.00")
        self.assertEqual(data["income_statement"]["other_income"], "50.00")
        self.assertEqual(data["income_statement"]["expenses_total"], "40.00")
        self.assertEqual(data["income_statement"]["surplus"], "130.00")
        self.assertEqual(data["cash_movement"]["opening_cash"], "100.00")
        self.assertEqual(data["cash_movement"]["receipts"], "40.00")
        self.assertEqual(data["cash_movement"]["other_income"], "50.00")
        self.assertEqual(data["cash_movement"]["disbursements"], "25.00")
        self.assertEqual(data["cash_movement"]["closing_cash"], "165.00")
        self.assertEqual(data["balance_sheet"]["assets"]["cash"], "165.00")
        self.assertEqual(data["balance_sheet"]["assets"]["accounts_receivable"], "80.00")
        self.assertEqual(data["balance_sheet"]["assets"]["total"], "245.00")
        self.assertEqual(data["balance_sheet"]["liabilities"]["accounts_payable"], "15.00")
        self.assertEqual(data["balance_sheet"]["equity"]["net_assets"], "230.00")
        self.assertEqual(data["balance_sheet"]["liabilities_and_equity_total"], "245.00")

        export_response = self.client.get("/api/finance-reports/export/", {"year": 2026})
        self.assertEqual(export_response.status_code, status.HTTP_200_OK)
        self.assertIn(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            export_response["Content-Type"],
        )
        self.assertGreater(len(export_response.content), 1000)

    def test_void_expense_excluded_from_books(self):
        self.client.force_authenticate(user=self.ltf_finance)
        create_response = self.client.post(
            "/api/expenses/",
            {
                "category": self.category.id,
                "description": "Duplicate booking",
                "amount": "99.00",
                "expense_date": "2026-07-01",
            },
            format="json",
        )
        expense_id = create_response.data["id"]
        void_response = self.client.post(f"/api/expenses/{expense_id}/void/", format="json")
        self.assertEqual(void_response.status_code, status.HTTP_200_OK)
        report_response = self.client.get("/api/finance-reports/", {"year": 2026})
        self.assertEqual(report_response.data["income_statement"]["expenses_total"], "0.00")
        self.assertEqual(report_response.data["balance_sheet"]["liabilities"]["accounts_payable"], "0.00")


class LtfLicenseInvoicePdfTests(TestCase):
    def test_annual_standard_label_abbreviates_standard(self):
        self.assertEqual(license_product_label("Annual Standard", 2026), "Annual St 2026")
        self.assertEqual(license_product_label("Semiannual Standard", 2026), "Semiannual St 2026")

    def test_license_invoice_uses_model_columns(self):
        from io import BytesIO

        from pypdf import PdfReader

        admin = User.objects.create_user(username="ltf-inv-admin", password="pass12345", role=User.Roles.LTF_ADMIN)
        club = Club.objects.create(
            name="Taekwondo Vichten",
            address_line1="52b Rue Principale",
            postal_code="9190",
            locality="Vichten",
            created_by=admin,
        )
        member = Member.objects.create(
            club=club,
            first_name="Faustino",
            last_name="Cima",
            ltf_licenseid="LTF-3142",
        )
        license_type = LicenseType.objects.create(name="Annual Standard", code="annual-standard-pdf")
        license_row = License.objects.create(
            member=member,
            club=club,
            license_type=license_type,
            year=2026,
            status=License.Status.ACTIVE,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
        )
        order = Order.objects.create(club=club, ledger=Order.Ledger.FEDERATION, status=Order.Status.PAID)
        OrderItem.objects.create(order=order, license=license_row, price_snapshot=Decimal("30.00"), quantity=1)
        invoice = Invoice.objects.create(
            order=order,
            club=club,
            status=Invoice.Status.PAID,
            subtotal=Decimal("30.00"),
            total=Decimal("30.00"),
            issued_at=timezone.now(),
            paid_at=timezone.now(),
        )
        context = build_invoice_context(invoice)
        self.assertTrue(context["license_invoice"])
        self.assertEqual(context["license_rows"][0]["license"], "Annual St 2026")
        self.assertEqual(context["license_rows"][0]["license_id"], "LTF-3142")
        self.assertEqual(context["license_rows"][0]["name"], "CIMA Faustino")
        self.assertEqual(context["recipient_lines"][-1], "L-9190 Vichten")
        pdf = render_invoice_pdf(invoice, base_url="http://localhost")
        self.assertIsNotNone(pdf)
        text = "\n".join((page.extract_text() or "") for page in PdfReader(BytesIO(pdf)).pages)
        self.assertIn("License ID", text)
        self.assertIn("Subtotal", text)
        self.assertIn("Annual St 2026", text)
        self.assertIn("LTF-3142", text)
        self.assertIn("CIMA Faustino", text)
        self.assertIn("Qty : 1", text)
        self.assertIn("30,00 €", text)
        self.assertIn("Placed", text)
        self.assertIn("Delivered", text)
        self.assertNotIn("Year", text)

    def test_club_member_invoice_uses_the_model_layout(self):
        from io import BytesIO

        from pypdf import PdfReader

        from clubmgmt.models import MemberAddress

        admin = User.objects.create_user(username="club-inv-admin", password="pass12345", role=User.Roles.LTF_ADMIN)
        club = Club.objects.create(
            name="Taekwondo Vichten",
            address_line1="52b, Rue Principale",
            postal_code="9190",
            locality="Vichten",
            iban="LU510001111111111111",
            email="club@vichten.lu",
            created_by=admin,
        )
        member = Member.objects.create(club=club, first_name="Jose Carlos", last_name="Da Costa Ribeiro")
        MemberAddress.objects.create(
            member=member,
            house_number="352d",
            street="Rue des sute",
            postal_code="3287",
            locality="Mondorf-les-Bains",
            use_for_invoice=True,
        )
        order = Order.objects.create(
            club=club,
            member=member,
            ledger=Order.Ledger.CLUB,
            status=Order.Status.PAID,
            subtotal=Decimal("40.00"),
            total=Decimal("40.00"),
        )
        OrderItem.objects.create(
            order=order,
            description="Dobok KWON Clubline · 140 cm",
            price_snapshot=Decimal("20.00"),
            quantity=2,
        )
        invoice = Invoice.objects.create(
            order=order,
            club=club,
            member=member,
            status=Invoice.Status.PAID,
            subtotal=Decimal("40.00"),
            total=Decimal("40.00"),
            issued_at=timezone.now(),
            paid_at=timezone.now(),
        )
        context = build_invoice_context(invoice)
        self.assertTrue(context["club_invoice"])
        self.assertFalse(context["license_invoice"])
        self.assertEqual(context["recipient_name"], "DA COSTA RIBEIRO Jose Carlos")
        self.assertEqual(context["recipient_lines"][0], "352d, Rue des sute")
        self.assertEqual(context["recipient_lines"][-2], "L-3287 Mondorf-les-Bains")
        self.assertEqual(context["recipient_lines"][-1], "Luxembourg")
        self.assertEqual(context["issuer"]["lines"][-1], "LUXEMBOURG")
        self.assertEqual(context["issuer"]["email"], "club@vichten.lu")
        self.assertEqual(context["issuer"]["website"], "")
        club.website = "https://www.vichten.lu"
        club.save(update_fields=["website"])
        self.assertEqual(build_invoice_context(invoice)["issuer"]["website"], "https://www.vichten.lu")
        self.assertEqual(context["club_rows"][0]["size"], "140 cm")
        self.assertEqual(context["club_rows"][0]["label"], "Dobok KWON Clubline")
        self.assertEqual(context["total_qty"], 2)
        pdf = render_invoice_pdf(invoice, base_url="http://localhost")
        self.assertIsNotNone(pdf)
        text = "\n".join((page.extract_text() or "") for page in PdfReader(BytesIO(pdf)).pages)
        self.assertIn("Item / service", text)
        self.assertIn("Size", text)
        self.assertNotIn("SEPA", text)
        self.assertNotIn("WERO", text)
        self.assertIn("otal Qty", text)
        self.assertIn("40,00", text)
        self.assertIn("DA COSTA RIBEIRO Jose Carlos", text)
        self.assertIn("Subject:", text)
        self.assertNotIn("LTF License Manager", text)

    def test_club_invoice_omits_a_zero_family_rebate(self):
        admin = User.objects.create_user(username="club-rebate-admin", password="pass12345", role=User.Roles.LTF_ADMIN)
        club = Club.objects.create(name="Rebate Club", created_by=admin)
        member = Member.objects.create(club=club, first_name="Ana", last_name="Costa")
        order = Order.objects.create(
            club=club,
            member=member,
            ledger=Order.Ledger.CLUB,
            status=Order.Status.PENDING,
            subtotal=Decimal("100.00"),
            total=Decimal("100.00"),
        )
        OrderItem.objects.create(
            order=order,
            description="Annual 2026 — Ana Costa (0.00% family rebate)",
            price_snapshot=Decimal("100.00"),
            quantity=1,
        )
        OrderItem.objects.create(
            order=order,
            description="Annual 2026 — Bea Costa (10.00% family rebate)",
            price_snapshot=Decimal("90.00"),
            quantity=1,
        )
        invoice = Invoice.objects.create(
            order=order,
            club=club,
            member=member,
            status=Invoice.Status.ISSUED,
            subtotal=Decimal("190.00"),
            total=Decimal("190.00"),
            issued_at=timezone.now(),
        )
        labels = [row["label"] for row in build_invoice_context(invoice)["club_rows"]]
        self.assertCountEqual(
            labels,
            [
                "Annual 2026 — Ana Costa",
                "Annual 2026 — Bea Costa (10.00% family rebate)",
            ],
        )


