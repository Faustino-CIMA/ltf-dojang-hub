from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from clubs.models import Club
from licenses.models import Invoice

from .models import ClubLicenseFee, MembershipBilling, MembershipFee
from .onboarding_models import ClubOnboardingSettings
from .onboarding_public import _installments


class OnboardingFeeDisplayTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(username="fee-owner", password="pass12345", role=User.Roles.LTF_ADMIN)
        self.club = Club.objects.create(name="Example Dojang", city="Exampleville", created_by=self.owner)
        self.settings = ClubOnboardingSettings.objects.create(club=self.club, public_link_enabled=True)
        self.year = timezone.localdate().year

    def _fee(self, amount, name="Adult"):
        return MembershipFee.objects.create(club=self.club, name=name, amount=Decimal(amount), year=self.year, is_active=True)

    def _billings(self, count):
        for sequence in range(1, count + 1):
            MembershipBilling.objects.create(club=self.club, year=self.year, sequence=sequence, label=f"Bill {sequence}")

    def _overview(self):
        response = self.client.get(f"/api/club-management/onboarding/public/{self.settings.link_token}/")
        self.assertEqual(response.status_code, 200, response.data)
        return response.json()

    def test_two_billings_split_three_hundred_into_equal_halves(self):
        self._fee("300.00")
        self._billings(2)
        fee = self._overview()["fees"][0]
        self.assertEqual(fee["amount"], "300.00")
        self.assertEqual(fee["invoices"], ["150.00", "150.00"])
        self.assertEqual(sum(Decimal(part) for part in fee["invoices"]), Decimal("300.00"))
        self.assertEqual(Invoice.objects.count(), 0)

    def test_three_billings_put_the_remainder_on_the_last_invoice(self):
        self._fee("100.00")
        self._billings(3)
        invoices = self._overview()["fees"][0]["invoices"]
        self.assertEqual(invoices, ["33.33", "33.33", "33.34"])
        self.assertEqual(sum(Decimal(part) for part in invoices), Decimal("100.00"))
        self.assertEqual(_installments(Decimal("10.00"), 3), ["3.33", "3.33", "3.34"])

    def test_hiding_membership_fees_returns_an_empty_list(self):
        self._fee("300.00")
        self._billings(2)
        self.settings.show_membership_fees = False
        self.settings.save(update_fields=["show_membership_fees"])
        body = self._overview()
        self.assertEqual(body["fees"], [])
        self.assertNotIn("300.00", str(body["fees"]))
        self.assertEqual(Invoice.objects.count(), 0)

    def test_hiding_the_license_fee_omits_it(self):
        ClubLicenseFee.objects.create(club=self.club, name="License fee", amount=Decimal("25.00"))
        self.settings.show_license_fee = False
        self.settings.save(update_fields=["show_license_fee"])
        self.assertIsNone(self._overview()["license_fee"])
        self.settings.show_license_fee = True
        self.settings.save(update_fields=["show_license_fee"])
        self.assertEqual(self._overview()["license_fee"]["amount"], "25.00")
        self.assertEqual(Invoice.objects.count(), 0)
