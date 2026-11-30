from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient
from unittest.mock import patch

from accounts.models import User
from clubs.models import Club

from .onboarding_models import ClubOnboardingSettings

PAYLOAD = {"postal_code": "1234", "localities": ["Exampleville"], "streets": ["Rue des Exemples"], "street_rows": [], "houses": []}


class PublicJoinAddressTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        owner = User.objects.create_user(username="address-owner", password="pass12345", role=User.Roles.LTF_ADMIN)
        self.club = Club.objects.create(name="Example Dojang", created_by=owner)
        self.settings = ClubOnboardingSettings.objects.create(club=self.club, public_link_enabled=True)

    def test_a_valid_join_token_answers_and_a_bad_token_is_refused(self):
        with patch("clubmgmt.onboarding_views.lookup_luxembourg", return_value=PAYLOAD) as lookup:
            opened = self.client.get(
                f"/api/club-management/onboarding/public/{self.settings.link_token}/address/?postal_code=1234&street=Rue"
            )
        self.assertEqual(opened.status_code, 200, opened.data)
        self.assertEqual(opened.data["localities"], ["Exampleville"])
        lookup.assert_called_once_with("1234", "Rue")
        missing = self.client.get("/api/club-management/onboarding/public/not-a-token/address/?postal_code=1234")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.data["detail"], "not_found")
        self.settings.public_link_enabled = False
        self.settings.save(update_fields=["public_link_enabled"])
        closed = self.client.get(
            f"/api/club-management/onboarding/public/{self.settings.link_token}/address/?postal_code=1234"
        )
        self.assertEqual(closed.status_code, 404)
        self.assertEqual(closed.data["detail"], "not_found")

    def test_the_address_lookup_is_rate_limited(self):
        cache.clear()
        url = f"/api/club-management/onboarding/public/{self.settings.link_token}/address/?postal_code=1234"
        caller = {"HTTP_X_FORWARDED_FOR": "203.0.113.50"}
        with (
            patch("clubmgmt.onboarding_code.ADDRESS_IP_LIMIT", 2),
            patch("clubmgmt.onboarding_code.ADDRESS_TOKEN_LIMIT", 2),
            patch("clubmgmt.onboarding_views.lookup_luxembourg", return_value=PAYLOAD),
        ):
            self.assertEqual(self.client.get(url, **caller).status_code, 200)
            self.assertEqual(self.client.get(url, **caller).status_code, 200)
            blocked = self.client.get(url, **caller)
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(blocked.data["detail"], "rate_address")

    def test_the_logged_in_lookup_still_requires_auth(self):
        anonymous = self.client.get("/api/addresses/lu/?postal_code=1234")
        self.assertIn(anonymous.status_code, {401, 403})
