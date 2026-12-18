"""Feature switches hide a screen and block its API. Records stay."""

from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import User
from clubs.features import CLUB_FEATURES, FEDERATION_FEATURES, club_features, federation_features
from clubs.models import Club, load_federation_profile


class FeatureFlagTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.ltf = User.objects.create_user(username="feat-ltf", password="pass12345", role=User.Roles.LTF_ADMIN)
        self.finance = User.objects.create_user(username="feat-fin", password="pass12345", role=User.Roles.LTF_FINANCE)
        self.club_admin = User.objects.create_user(username="feat-club", password="pass12345", role=User.Roles.CLUB_ADMIN)
        self.club = Club.objects.create(name="Feature Dojang", created_by=self.ltf)
        self.club.admins.add(self.club_admin)
        self.profile = load_federation_profile()

    def test_reading_features_does_not_insert_a_federation_profile(self):
        from clubs.models import FederationProfile

        FederationProfile.objects.all().delete()
        self.assertFalse(FederationProfile.objects.filter(pk=1).exists())
        flags = federation_features()
        self.assertFalse(flags["allow_clubs_print_license_cards"])
        self.assertFalse(FederationProfile.objects.filter(pk=1).exists())

    def test_defaults_keep_today_and_keep_club_printing_off(self):
        flags = federation_features(self.profile)
        self.assertTrue(flags["national_team"])
        self.assertTrue(flags["ltf_data_import"])
        self.assertFalse(flags["allow_clubs_print_license_cards"])
        self.assertEqual(set(club_features(self.club)), set(CLUB_FEATURES))
        self.assertTrue(all(club_features(self.club).values()))
        self.assertEqual(set(FEDERATION_FEATURES), {"national_team", "ltf_data_import", "allow_clubs_print_license_cards"})

    def test_only_an_ltf_admin_changes_federation_features(self):
        self.client.force_authenticate(self.club_admin)
        refused = self.client.patch("/api/federation-profile/", {"features": {"national_team": False}}, format="json")
        self.assertEqual(refused.status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(self.ltf)
        saved = self.client.patch("/api/federation-profile/", {"features": {"national_team": False}}, format="json")
        self.assertEqual(saved.status_code, status.HTTP_200_OK, saved.data)
        self.assertFalse(saved.data["features"]["national_team"])
        self.assertFalse(saved.data["features"]["allow_clubs_print_license_cards"])
        self.profile.refresh_from_db()
        self.assertFalse(federation_features(self.profile)["national_team"])

    def test_a_club_admin_changes_only_their_club(self):
        self.client.force_authenticate(self.club_admin)
        saved = self.client.patch(f"/api/clubs/{self.club.id}/", {"features": {"shop": False}}, format="json")
        self.assertEqual(saved.status_code, status.HTTP_200_OK, saved.data)
        self.assertFalse(saved.data["features"]["shop"])
        self.assertTrue(saved.data["features"]["training"])
        other = User.objects.create_user(username="feat-other", password="pass12345", role=User.Roles.CLUB_ADMIN)
        self.client.force_authenticate(other)
        refused = self.client.patch(f"/api/clubs/{self.club.id}/", {"features": {"shop": True}}, format="json")
        self.assertIn(refused.status_code, {status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND})

    def test_turning_a_feature_off_blocks_the_api_and_keeps_the_record(self):
        self.client.force_authenticate(self.ltf)
        open_team = self.client.get("/api/national-team/seasons/")
        self.assertEqual(open_team.status_code, status.HTTP_200_OK)
        self.client.patch("/api/federation-profile/", {"features": {"national_team": False, "ltf_data_import": False}}, format="json")
        blocked = self.client.get("/api/national-team/seasons/")
        self.assertEqual(blocked.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(blocked.data["detail"], "This feature is turned off.")
        imported = self.client.post("/api/imports/members/preview/", {}, format="multipart")
        self.assertEqual(imported.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Club.objects.filter(pk=self.club.pk).exists())
        self.client.patch("/api/federation-profile/", {"features": {"national_team": True, "ltf_data_import": True}}, format="json")
        restored = self.client.get("/api/national-team/seasons/")
        self.assertEqual(restored.status_code, status.HTTP_200_OK)

    def test_club_printing_is_off_until_ltf_allows_it_and_ltf_can_still_print(self):
        self.client.force_authenticate(self.club_admin)
        blocked = self.client.get("/api/print-jobs/")
        self.assertEqual(blocked.status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(self.ltf)
        allowed = self.client.get("/api/print-jobs/")
        self.assertEqual(allowed.status_code, status.HTTP_200_OK)
        self.client.patch(
            "/api/federation-profile/",
            {"features": {"allow_clubs_print_license_cards": True}},
            format="json",
        )
        self.client.force_authenticate(self.club_admin)
        opened = self.client.get("/api/print-jobs/")
        self.assertEqual(opened.status_code, status.HTTP_200_OK)

    def test_a_club_feature_blocks_its_endpoint_without_deleting_the_club(self):
        self.client.force_authenticate(self.ltf)
        self.client.patch(f"/api/clubs/{self.club.id}/", {"features": {"families": False}}, format="json")
        header = {"HTTP_X_DESK": f"club_admin:{self.club.id}"}
        self.client.force_authenticate(self.club_admin)
        blocked = self.client.get(f"/api/club-management/families/?club={self.club.id}", **header)
        self.assertEqual(blocked.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Club.objects.filter(pk=self.club.id).exists())
        self.client.force_authenticate(self.ltf)
        self.client.patch(f"/api/clubs/{self.club.id}/", {"features": {"families": True}}, format="json")
        self.client.force_authenticate(self.club_admin)
        restored = self.client.get(f"/api/club-management/families/?club={self.club.id}", **header)
        self.assertNotEqual(restored.data.get("detail"), "This feature is turned off.")
