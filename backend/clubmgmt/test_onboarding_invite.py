import hashlib
from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from clubs.models import Club
from modules.codes import build_payload, sign_payload
from modules.entitlements import install_id_str, redeem_product_code, set_club_assignment
from modules.registry import CLUB_MANAGEMENT_MODULE_ID

from .onboarding_models import ClubOnboardingSettings, JoinInvite


@override_settings(DEBUG=True, MODULE_CODE_PUBLIC_KEY="", MODULE_CODE_PRIVATE_KEY="", FRONTEND_BASE_URL="https://hub.example.test")
class JoinInviteTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(username="invite-owner", password="pass12345", role=User.Roles.LTF_ADMIN)
        self.admin = User.objects.create_user(username="invite-admin", password="pass12345", role=User.Roles.CLUB_ADMIN)
        self.club = Club.objects.create(name="Example Dojang", created_by=self.owner)
        self.club.admins.add(self.admin)
        self.settings = ClubOnboardingSettings.objects.create(club=self.club, invites_enabled=True)
        token = sign_payload(build_payload(module_ids=[CLUB_MANAGEMENT_MODULE_ID], install_id=install_id_str()))
        redeem_product_code(token)
        set_club_assignment(club=self.club, module_id=CLUB_MANAGEMENT_MODULE_ID, enabled=True, user=self.owner)
        self.client.force_authenticate(self.admin)

    def test_copy_returns_the_link_once_and_stores_only_the_hash(self):
        created = self.client.post(f"/api/club-management/onboarding/invites/?club={self.club.id}&locale=en", {}, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        url = created.data["url"]
        token = url.rstrip("/").split("/")[-1]
        self.assertIn("/en/join/", url)
        self.assertFalse(JoinInvite.objects.filter(token_hash=token).exists())
        self.assertEqual(JoinInvite.objects.get(club=self.club).email, "")
        opened = self.client.get(f"/api/club-management/onboarding/public/{token}/")
        self.assertEqual(opened.status_code, 200, opened.data)
        self.assertEqual(opened.data["access"], "invite")
        self.assertEqual(opened.data["bound_email"], "")
        self.assertEqual(opened.data["name"], "Example Dojang")

    def test_a_region_tag_keeps_the_join_language(self):
        created = self.client.post(
            f"/api/club-management/onboarding/invites/?club={self.club.id}&locale=fr-LU",
            {},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.data)
        self.assertIn("/fr/join/", created.data["url"])
        self.assertNotIn("/en/join/", created.data["url"])

    @patch("clubmgmt.onboarding_invite.send_resend_email", return_value=(True, ""))
    def test_email_invite_is_single_use_and_a_new_one_revokes_the_old(self, mail):
        first = self.client.post(
            f"/api/club-management/onboarding/invites/?club={self.club.id}&locale=en",
            {"email": "lea.keller@example.test"},
            format="json",
        )
        self.assertEqual(first.status_code, 201, first.data)
        self.assertNotIn("url", first.data)
        body = mail.call_args.args[3]
        self.assertIn("lea.keller@example.test", mail.call_args.args[0])
        token = body.split("/en/join/")[1].split()[0].strip()
        self.assertFalse(JoinInvite.objects.filter(token_hash=token).exists())

        second = self.client.post(
            f"/api/club-management/onboarding/invites/?club={self.club.id}&locale=en",
            {"email": "lea.keller@example.test"},
            format="json",
        )
        self.assertEqual(second.status_code, 201, second.data)
        self.client.force_authenticate(user=None)
        old = self.client.get(f"/api/club-management/onboarding/public/{token}/")
        self.assertEqual(old.status_code, 410)
        self.assertEqual(old.data["detail"], "invite_revoked")
        self.assertNotIn(b"Example Dojang", old.content)

        fresh = mail.call_args.args[3].split("/en/join/")[1].split()[0].strip()
        opened = self.client.get(f"/api/club-management/onboarding/public/{fresh}/")
        self.assertEqual(opened.status_code, 200, opened.data)
        self.assertEqual(opened.data["bound_email"], "lea.keller@example.test")
        confirmed = self.client.post(f"/api/club-management/onboarding/public/{fresh}/invite/confirm/")
        self.assertEqual(confirmed.status_code, 200, confirmed.data)
        self.assertTrue(confirmed.data["proof"])
        self.assertIsNone(JoinInvite.objects.get(token_hash=hashlib.sha256(fresh.encode()).hexdigest()).used_at)
        again = self.client.get(f"/api/club-management/onboarding/public/{fresh}/")
        self.assertEqual(again.status_code, 200, again.data)

    def test_expired_invite_has_its_own_sentence(self):
        created = self.client.post(f"/api/club-management/onboarding/invites/?club={self.club.id}&locale=en", {}, format="json")
        token = created.data["url"].rstrip("/").split("/")[-1]
        JoinInvite.objects.filter(club=self.club).update(expires_at=timezone.now() - timedelta(minutes=1))
        self.client.force_authenticate(user=None)
        opened = self.client.get(f"/api/club-management/onboarding/public/{token}/")
        self.assertEqual(opened.status_code, 410)
        self.assertEqual(opened.data["detail"], "invite_expired")

    def test_invites_stay_off_until_the_switch_is_saved(self):
        self.settings.invites_enabled = False
        self.settings.save(update_fields=["invites_enabled"])
        refused = self.client.post(
            f"/api/club-management/onboarding/invites/?club={self.club.id}&locale=en",
            {"email": "lea.keller@example.test"},
            format="json",
        )
        self.assertEqual(refused.status_code, 400)
        self.assertEqual(refused.data["detail"], "invite_off")
        self.assertFalse(JoinInvite.objects.filter(club=self.club).exists())
