import hashlib
import io
import json
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import User
from clubs.models import Club

from .onboarding_models import ClubOnboardingSettings, ClubRulesVersion, JoinDeviceSession, JoinEmailCode, JoinInvite
from .onboarding_resume import COOKIE


def _png() -> bytes:
    image = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    image.putpixel((3, 3), (0, 0, 0, 255))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


@override_settings(DEBUG=True, FRONTEND_BASE_URL="https://hub.example.test")
class JoinResumeTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        owner = User.objects.create_user(username="resume-owner", password="pass12345", role=User.Roles.LTF_ADMIN)
        self.club = Club.objects.create(name="Example Dojang", city="Exampleville", created_by=owner)
        self.settings = ClubOnboardingSettings.objects.create(club=self.club, public_link_enabled=True, invites_enabled=True)
        ClubRulesVersion.objects.create(
            club=self.club,
            version=1,
            effective_on=timezone.localdate(),
            url="https://example.test/rules",
            sha256="ab" * 32,
            is_current=True,
            created_by=owner,
        )
        self.token = self.settings.link_token
        JoinEmailCode.objects.create(
            club=self.club,
            email="lea.keller@example.test",
            code_hash=_digest("482913"),
            expires_at=timezone.now() + timedelta(hours=1),
        )

    def _confirm(self, client=None, token=None):
        chosen = client or self.client
        return chosen.post(
            f"/api/club-management/onboarding/public/{token or self.token}/code/check/",
            {"email": "lea.keller@example.test", "code": "482913"},
            format="json",
        )

    def _application(self, proof="cookie"):
        return {
            "proof": proof,
            "last_name": "Keller",
            "first_name": "Lea",
            "date_of_birth": "1971-10-02",
            "sex": "F",
            "nationality": "LU",
            "ssn_country": "LU",
            "social_security_number": "1971100213046",
            "address": json.dumps(
                {"postal_code": "1234", "locality": "Exampleville", "street": "Rue des Exemples", "house_number": "12", "country": "LU"}
            ),
            "phone_mobile": "621000000",
            "emergency": "[]",
            "publication": json.dumps({"publish_social": False, "publish_webpage": False, "publish_print": False}),
            "health_none": "true",
            "health_codes": "[]",
            "medical_summary": "",
            "health_consent": "true",
            "rules_accepted": "true",
            "signature": SimpleUploadedFile("signature.png", _png(), content_type="image/png"),
        }

    def test_code_sets_a_hashed_cookie_and_a_refresh_skips_the_proof(self):
        confirmed = self._confirm()
        self.assertEqual(confirmed.status_code, 200, confirmed.data)
        cookie = confirmed.cookies[COOKIE]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")
        self.assertEqual(bool(cookie["secure"]), not settings.DEBUG)
        self.assertIn(self.token, cookie["path"])
        table = JoinDeviceSession._meta.db_table
        with connection.cursor() as cursor:
            cursor.execute(f"SELECT token_hash, link_hash FROM {table}")
            stored = " ".join(" ".join(row) for row in cursor.fetchall())
        self.assertNotIn(cookie.value, stored)
        self.assertEqual(JoinDeviceSession.objects.get().link_hash, _digest(self.token))

        other = APIClient()
        stranger = other.get(f"/api/club-management/onboarding/public/{self.token}/")
        self.assertEqual(stranger.status_code, 200, stranger.data)
        self.assertFalse(stranger.data["resumed"])

        kept = self.client.get(f"/api/club-management/onboarding/public/{self.token}/")
        self.assertEqual(kept.status_code, 200, kept.data)
        self.assertTrue(kept.data["resumed"])
        self.assertEqual(kept.data["bound_email"], "lea.keller@example.test")
        self.assertNotIn(cookie.value, kept.content.decode())

        blocked = self.client.get(
            f"/api/club-management/onboarding/public/{self.token}/",
            HTTP_ORIGIN="https://evil.example",
        )
        self.assertNotEqual(blocked.get("Access-Control-Allow-Origin"), "https://evil.example")

    def test_the_cookie_dies_after_submit_expiry_or_another_link(self):
        self._confirm()
        filed = self.client.post(
            f"/api/club-management/onboarding/public/{self.token}/adult/",
            self._application(),
            format="multipart",
        )
        self.assertEqual(filed.status_code, 201, filed.data)
        self.assertEqual(filed.cookies[COOKIE]["max-age"], 0)
        again = self.client.get(f"/api/club-management/onboarding/public/{self.token}/")
        self.assertFalse(again.data["resumed"])
        refused = self.client.post(
            f"/api/club-management/onboarding/public/{self.token}/signature-handoff/",
            {"proof": "cookie", "first_name": "Lea"},
            format="json",
        )
        self.assertEqual(refused.status_code, 403)
        self.assertEqual(refused.data["detail"], "email_unverified")

        JoinEmailCode.objects.create(
            club=self.club,
            email="lea.keller@example.test",
            code_hash=_digest("482913"),
            expires_at=timezone.now() + timedelta(hours=1),
        )
        self._confirm()
        JoinDeviceSession.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
        stale = self.client.get(f"/api/club-management/onboarding/public/{self.token}/")
        self.assertFalse(stale.data["resumed"])

        JoinEmailCode.objects.create(
            club=self.club,
            email="lea.keller@example.test",
            code_hash=_digest("482913"),
            expires_at=timezone.now() + timedelta(hours=1),
        )
        self._confirm()
        other_club_owner = User.objects.create_user(username="resume-other", password="pass12345", role=User.Roles.LTF_ADMIN)
        other = Club.objects.create(name="Other Dojang", created_by=other_club_owner)
        other_settings = ClubOnboardingSettings.objects.create(club=other, public_link_enabled=True)
        crossed = self.client.get(f"/api/club-management/onboarding/public/{other_settings.link_token}/")
        self.assertEqual(crossed.status_code, 200, crossed.data)
        self.assertFalse(crossed.data["resumed"])

    def test_a_restored_session_can_start_the_phone_code(self):
        self._confirm()
        created = self.client.post(
            f"/api/club-management/onboarding/public/{self.token}/signature-handoff/",
            {"proof": "cookie", "first_name": "Lea"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.data)
        polled = self.client.get(
            f"/api/club-management/onboarding/public/{self.token}/signature-handoff/{created.data['token']}/?proof=cookie"
        )
        self.assertEqual(polled.status_code, 200, polled.data)
        self.assertEqual(polled.data["status"], "waiting")

    def test_an_emailed_invite_stays_open_until_the_form_is_sent(self):
        raw = "invite-token-example"
        JoinInvite.objects.create(
            club=self.club,
            token_hash=_digest(raw),
            email="lea.keller@example.test",
            expires_at=timezone.now() + timedelta(days=7),
        )
        confirmed = self.client.post(f"/api/club-management/onboarding/public/{raw}/invite/confirm/")
        self.assertEqual(confirmed.status_code, 200, confirmed.data)
        self.assertIn(COOKIE, confirmed.cookies)
        self.assertIsNone(JoinInvite.objects.get(club=self.club, email="lea.keller@example.test").used_at)
        opened = self.client.get(f"/api/club-management/onboarding/public/{raw}/")
        self.assertEqual(opened.status_code, 200, opened.data)
        self.assertTrue(opened.data["resumed"])
        filed = self.client.post(
            f"/api/club-management/onboarding/public/{raw}/adult/",
            self._application(),
            format="multipart",
        )
        self.assertEqual(filed.status_code, 201, filed.data)
        self.assertIsNotNone(JoinInvite.objects.get(club=self.club, email="lea.keller@example.test").used_at)
        locked = self.client.get(f"/api/club-management/onboarding/public/{raw}/")
        self.assertEqual(locked.status_code, 410)
        self.assertEqual(locked.data["detail"], "invite_used")
