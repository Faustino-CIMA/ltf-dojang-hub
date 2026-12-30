from datetime import date
from decimal import Decimal

from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from accounts.models import User
from clubs.models import Club
from licenses.models import License, LicensePrice, LicenseType, LicenseTypePolicy
from licenses.services import apply_payment_and_activate
from members.models import Member


class LicenseExclusivityTests(APITestCase):
    def setUp(self):
        self.client = APIClient()
        self.ltf_admin = User.objects.create_user(
            username="excl-admin", password="pass12345", role=User.Roles.LTF_ADMIN
        )
        self.ltf_finance = User.objects.create_user(
            username="excl-finance", password="pass12345", role=User.Roles.LTF_FINANCE
        )
        self.club_admin = User.objects.create_user(
            username="excl-club", password="pass12345", role=User.Roles.CLUB_ADMIN
        )
        self.club = Club.objects.create(name="Exclusivity Club", created_by=self.ltf_admin)
        self.club.admins.add(self.club_admin)
        self.member = Member.objects.create(
            club=self.club, first_name="Lea", last_name="Keller", sex=Member.Sex.FEMALE
        )
        self.year = timezone.localdate().year
        self.annual = self._type("Annual", "annual")
        self.semi = self._type("Semi", "semi")
        self.semi.archived_at = timezone.now()
        self.semi.save(update_fields=["archived_at", "updated_at"])

    def _type(self, name, code, group="primary"):
        license_type = LicenseType.objects.create(name=name, code=code, exclusivity_group=group)
        LicenseTypePolicy.objects.create(license_type=license_type)
        LicensePrice.objects.create(
            license_type=license_type,
            amount=Decimal("30.00"),
            currency="EUR",
            effective_from=timezone.localdate(),
            created_by=self.ltf_finance,
        )
        return license_type

    def _license(self, license_type, status_value, year=None, start=None, end=None):
        year = year or self.year
        return License.objects.create(
            member=self.member,
            club=self.club,
            license_type=license_type,
            year=year,
            start_date=start or date(year, 1, 1),
            end_date=end or date(year, 12, 31),
            status=status_value,
        )

    def test_active_archived_semi_blocks_annual_order_paths(self):
        self._license(self.semi, License.Status.ACTIVE)
        self.client.force_authenticate(user=self.club_admin)
        eligibility = self.client.post(
            "/api/club-orders/eligibility/",
            {"club": self.club.id, "member_ids": [self.member.id], "year": self.year},
            format="json",
        )
        self.assertEqual(eligibility.status_code, status.HTTP_200_OK, eligibility.data)
        blocked = next(
            item
            for item in eligibility.data["ineligible_license_types"]
            if item["id"] == self.annual.id
        )
        self.assertEqual(blocked["ineligible_members"][0]["conflicting_license_name"], "Semi")
        self.assertEqual(blocked["ineligible_members"][0]["license_status"], License.Status.ACTIVE)
        batch = self.client.post(
            "/api/club-orders/batch/",
            {
                "club": self.club.id,
                "license_type": self.annual.id,
                "member_ids": [self.member.id],
                "year": self.year,
                "quantity": 1,
                "tax_total": "0.00",
            },
            format="json",
        )
        self.assertEqual(batch.status_code, status.HTTP_400_BAD_REQUEST, batch.data)
        self.assertIn("Semi", str(batch.data))

        self.client.force_authenticate(user=self.ltf_finance)
        created = self.client.post(
            "/api/orders/",
            {
                "club": self.club.id,
                "member": self.member.id,
                "currency": "EUR",
                "tax_total": "0.00",
                "items": [
                    {
                        "license_type": self.annual.id,
                        "year": self.year,
                        "price_snapshot": "30.00",
                        "quantity": 1,
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_400_BAD_REQUEST, created.data)
        self.client.force_authenticate(user=self.ltf_admin)
        manual = self.client.post(
            "/api/licenses/",
            {
                "member": self.member.id,
                "club": self.club.id,
                "license_type": self.annual.id,
                "year": self.year,
                "status": License.Status.PENDING,
            },
            format="json",
        )
        self.assertEqual(manual.status_code, status.HTTP_400_BAD_REQUEST, manual.data)

    def _annual_conflict(self):
        self.client.force_authenticate(user=self.club_admin)
        eligibility = self.client.post(
            "/api/club-orders/eligibility/",
            {"club": self.club.id, "member_ids": [self.member.id], "year": self.year},
            format="json",
        )
        self.assertEqual(eligibility.status_code, status.HTTP_200_OK, eligibility.data)
        blocked = next(
            item
            for item in eligibility.data["ineligible_license_types"]
            if item["id"] == self.annual.id
        )
        return blocked["ineligible_members"][0]

    def test_active_semi_and_pending_annual_report_the_active_semi(self):
        self._license(self.semi, License.Status.ACTIVE)
        self._license(self.annual, License.Status.PENDING)
        conflict = self._annual_conflict()
        self.assertEqual(conflict["conflicting_license_name"], "Semi")
        self.assertEqual(conflict["license_status"], License.Status.ACTIVE)
        self.assertEqual(conflict["conflicting_license_year"], self.year)

    def test_pending_annual_created_before_active_semi_still_reports_active_semi(self):
        self._license(self.annual, License.Status.PENDING)
        self._license(self.semi, License.Status.ACTIVE)
        conflict = self._annual_conflict()
        self.assertEqual(conflict["conflicting_license_name"], "Semi")
        self.assertEqual(conflict["license_status"], License.Status.ACTIVE)

    def test_single_pending_semi_reports_pending(self):
        self._license(self.semi, License.Status.PENDING)
        conflict = self._annual_conflict()
        self.assertEqual(conflict["conflicting_license_name"], "Semi")
        self.assertEqual(conflict["license_status"], License.Status.PENDING)

    def test_single_active_semi_reports_active(self):
        self._license(self.semi, License.Status.ACTIVE)
        conflict = self._annual_conflict()
        self.assertEqual(conflict["conflicting_license_name"], "Semi")
        self.assertEqual(conflict["license_status"], License.Status.ACTIVE)

    def test_pending_semi_blocks_annual(self):
        self._license(self.semi, License.Status.PENDING)
        self.client.force_authenticate(user=self.club_admin)
        batch = self.client.post(
            "/api/club-orders/batch/",
            {
                "club": self.club.id,
                "license_type": self.annual.id,
                "member_ids": [self.member.id],
                "year": self.year,
                "quantity": 1,
                "tax_total": "0.00",
            },
            format="json",
        )
        self.assertEqual(batch.status_code, status.HTTP_400_BAD_REQUEST, batch.data)

    def test_one_order_cannot_include_two_same_group_licenses(self):
        recreation = self._type("Recreation", "recreation")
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
                        "license_type": self.annual.id,
                        "year": self.year,
                        "price_snapshot": "30.00",
                        "quantity": 1,
                    },
                    {
                        "license_type": recreation.id,
                        "year": self.year,
                        "price_snapshot": "30.00",
                        "quantity": 1,
                    },
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST, response.data)

    def test_different_exclusivity_groups_can_both_activate(self):
        recreation = self._type("Club recreation", "club-recreation", "recreational")
        competition = self._type("Competition", "competition", "competition")
        first = self._license(recreation, License.Status.PENDING)
        second = self._license(competition, License.Status.PENDING)
        first.status = License.Status.ACTIVE
        first.save(update_fields=["status", "updated_at"])
        second.status = License.Status.ACTIVE
        second.save(update_fields=["status", "updated_at"])
        self.assertEqual(
            License.objects.filter(member=self.member, status=License.Status.ACTIVE).count(),
            2,
        )

    def test_duration_overlap_across_years_is_blocked(self):
        self.semi.archived_at = None
        self.semi.save(update_fields=["archived_at", "updated_at"])
        policy = self.semi.policy
        policy.validity_mode = LicenseTypePolicy.ValidityMode.DURATION
        policy.duration_years = 1
        policy.save(update_fields=["validity_mode", "duration_years", "updated_at"])
        self._license(
            self.semi,
            License.Status.ACTIVE,
            year=self.year - 1,
            start=date(self.year - 1, 6, 1),
            end=date(self.year, 5, 31),
        )
        self.client.force_authenticate(user=self.club_admin)
        batch = self.client.post(
            "/api/club-orders/batch/",
            {
                "club": self.club.id,
                "license_type": self.annual.id,
                "member_ids": [self.member.id],
                "year": self.year,
                "quantity": 1,
                "tax_total": "0.00",
            },
            format="json",
        )
        self.assertEqual(batch.status_code, status.HTTP_400_BAD_REQUEST, batch.data)
