import base64
import hashlib
import io
import json
from datetime import timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import User
from clubs.models import Club
from licenses.fields import decrypt_bytes
from members.models import Member

from .onboarding_models import (
    ClubOnboardingSettings,
    ClubRulesVersion,
    JoinEmailProof,
    JoinInvite,
    JoinSignatureHandoff,
    OnboardingSubmission,
)
from .onboarding_purge import purge_expired_onboarding_submissions

EMAIL = "lea.keller@example.test"
SSN = "1971100213046"


def _png(ink: bool) -> bytes:
    image = Image.new("RGBA", (12, 12), (0, 0, 0, 0))
    if ink:
        image.putpixel((4, 4), (0, 0, 0, 255))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class SignatureHandoffTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        owner = User.objects.create_user(username="handoff-owner", password="pass12345", role=User.Roles.LTF_ADMIN)
        self.club = Club.objects.create(name="Example Dojang", created_by=owner)
        self.settings = ClubOnboardingSettings.objects.create(club=self.club, public_link_enabled=True)
        self.rules = ClubRulesVersion.objects.create(
            club=self.club,
            version=2,
            effective_on=timezone.localdate(),
            url="https://example.test/rules",
            sha256="ab" * 32,
            is_current=True,
            created_by=owner,
        )
        self.proof = "proof-token-example"
        self.proof_row = JoinEmailProof.objects.create(
            club=self.club,
            email=EMAIL,
            token_hash=_digest(self.proof),
            expires_at=timezone.now() + timedelta(hours=2),
        )

    def _create(self, first_name="Lea", proof=None, token=None, **extra):
        return self.client.post(
            f"/api/club-management/onboarding/public/{token or self.settings.link_token}/signature-handoff/",
            {"proof": self.proof if proof is None else proof, "first_name": first_name},
            format="json",
            **extra,
        )

    def _phone(self, handoff, locale="en", **extra):
        return self.client.get(
            f"/api/club-management/onboarding/signature-handoff/{handoff}/?locale={locale}",
            **extra,
        )

    def _done(self, handoff, ink=True, payload=None):
        upload = payload if payload is not None else SimpleUploadedFile("signature.png", _png(ink), content_type="image/png")
        return self.client.post(
            f"/api/club-management/onboarding/signature-handoff/{handoff}/",
            {"signature": upload},
            format="multipart",
        )

    def _poll(self, handoff, proof=None, token=None):
        chosen = self.proof if proof is None else proof
        return self.client.get(
            f"/api/club-management/onboarding/public/{token or self.settings.link_token}/signature-handoff/{handoff}/",
            {"proof": chosen},
        )

    def _stored(self, pk: int):
        table = JoinSignatureHandoff._meta.db_table
        with connection.cursor() as cursor:
            cursor.execute(f"SELECT first_name, token_hash FROM {table} WHERE id = %s", [pk])
            return cursor.fetchone()

    def test_create_stores_only_the_hash_and_an_encrypted_first_name(self):
        response = self._create()
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(set(response.data), {"token", "expires_at"})
        raw = response.data["token"]
        self.assertNotIn(raw, response.data["expires_at"])
        row = JoinSignatureHandoff.objects.get()
        first_name, token_hash = self._stored(row.pk)
        self.assertEqual(token_hash, _digest(raw))
        self.assertNotEqual(token_hash, raw)
        self.assertNotIn(raw, first_name)
        self.assertNotIn("Lea", first_name)
        self.assertEqual(row.first_name, "Lea")
        self.assertIsNone(row.proof.used_at)
        self.assertFalse(OnboardingSubmission.objects.exists())
        self.assertFalse(Member.objects.filter(club=self.club).exists())

    def test_the_phone_sees_only_the_club_the_first_name_and_the_rules(self):
        raw = self._create().data["token"]
        opened = self._phone(raw, "fr")
        self.assertEqual(opened.status_code, 200, opened.data)
        self.assertEqual(
            set(opened.data),
            {"club_name", "first_name", "rules_sentence", "expires_at", "status"},
        )
        self.assertEqual(opened.data["club_name"], "Example Dojang")
        self.assertEqual(opened.data["first_name"], "Lea")
        self.assertEqual(opened.data["status"], "open")
        self.assertEqual(
            opened.data["rules_sentence"],
            "J'accepte le Règlement d'ordre intérieur du Example Dojang, version 2.",
        )
        body = json.dumps(opened.data)
        self.assertNotIn(EMAIL, body)
        self.assertNotIn(SSN, body)
        self.assertNotIn(self.proof, body)
        self.assertNotIn(raw, body)
        self.assertNotIn("signature", opened.data)

    def test_done_stores_an_encrypted_drawing_and_the_computer_collects_it_once(self):
        raw = self._create().data["token"]
        waiting = self._poll(raw)
        self.assertEqual(waiting.status_code, 200)
        self.assertEqual(waiting.data, {"status": "waiting"})
        blank = self._done(raw, ink=False)
        self.assertEqual(blank.status_code, 400)
        self.assertEqual(blank.data["detail"], "signature_missing")
        stored = self._done(raw, ink=True)
        self.assertEqual(stored.status_code, 200, stored.data)
        row = JoinSignatureHandoff.objects.get()
        self.assertEqual(row.status, JoinSignatureHandoff.Status.USED)
        with row.signature_file.open("rb") as handle:
            ciphertext = handle.read()
        self.assertFalse(ciphertext.startswith(b"\x89PNG"))
        self.assertEqual(decrypt_bytes(ciphertext), _png(True))
        self.assertIn("club-onboarding/private/handoff/", row.signature_file.name)
        again = self._done(raw, ink=True)
        self.assertEqual(again.status_code, 409)
        self.assertEqual(again.data["detail"], "handoff_used")
        wrong = self._poll(raw, proof="other-proof")
        self.assertEqual(wrong.status_code, 404)
        self.assertEqual(wrong.data["detail"], "handoff_invalid")
        file_name = row.signature_file.name
        ready = self._poll(raw)
        self.assertEqual(ready.status_code, 200, ready.data)
        self.assertEqual(ready.data["status"], "ready")
        self.assertEqual(base64.b64decode(ready.data["signature"]), _png(True))
        row.refresh_from_db()
        self.assertFalse(row.signature_file)
        self.assertIsNotNone(row.delivered_at)
        self.assertFalse(row.signature_file.storage.exists(file_name))
        second = self._poll(raw)
        self.assertEqual(second.data, {"status": "delivered"})
        self.assertNotIn("signature", second.data)

    def test_a_new_code_cancels_the_previous_one_and_cancel_is_idempotent(self):
        first = self._create().data["token"]
        second = self._create().data["token"]
        self.assertNotEqual(first, second)
        stale = self._phone(first)
        self.assertEqual(stale.status_code, 410)
        self.assertEqual(stale.data["detail"], "handoff_cancelled")
        self.assertNotIn("Lea", json.dumps(stale.data))
        cancelled = self.client.delete(
            f"/api/club-management/onboarding/public/{self.settings.link_token}/signature-handoff/{second}/",
            {"proof": self.proof},
        )
        self.assertEqual(cancelled.status_code, 200)
        self.assertEqual(cancelled.data, {"status": "cancelled"})
        again = self.client.delete(
            f"/api/club-management/onboarding/public/{self.settings.link_token}/signature-handoff/{second}/",
            {"proof": self.proof},
        )
        self.assertEqual(again.status_code, 200)
        self.assertEqual(again.data, {"status": "cancelled"})

    def test_an_expired_open_code_drops_its_file(self):
        raw = self._create().data["token"]
        row = JoinSignatureHandoff.objects.get()
        row.store_signature(_png(True))
        row.save(update_fields=["signature_file"])
        file_name = row.signature_file.name
        JoinSignatureHandoff.objects.filter(pk=row.pk).update(expires_at=timezone.now() - timedelta(minutes=1))
        response = self._poll(raw)
        self.assertEqual(response.status_code, 410)
        self.assertEqual(response.data["detail"], "handoff_expired")
        self.assertNotIn("Lea", json.dumps(response.data))
        row.refresh_from_db()
        self.assertEqual(row.status, JoinSignatureHandoff.Status.EXPIRED)
        self.assertFalse(row.signature_file)
        self.assertFalse(row.signature_file.storage.exists(file_name))

    def test_a_blank_fernet_setting_derives_a_key(self):
        from config.settings import derive_fernet_key, resolve_fernet_keys

        derived = derive_fernet_key("change-me")
        self.assertEqual(resolve_fernet_keys("", "change-me"), [derived])
        self.assertEqual(resolve_fernet_keys("   ", "change-me"), [derived])
        own = derive_fernet_key("other-secret")
        self.assertEqual(resolve_fernet_keys(own, "change-me"), [own])

    def test_a_missing_key_writes_nothing(self):
        with override_settings(FERNET_KEYS=[]):
            response = self._create()
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.data["detail"], "fernet_missing")
        self.assertNotIn("Lea", response.content.decode())
        self.assertFalse(JoinSignatureHandoff.objects.exists())

    def test_a_missing_rules_file_still_opens_a_code_and_an_unknown_token_is_refused(self):
        self.rules.is_current = False
        self.rules.save(update_fields=["is_current"])
        missing_rules = self._create()
        self.assertEqual(missing_rules.status_code, 201, missing_rules.data)
        self.assertIsNone(JoinSignatureHandoff.objects.get().rules_version_id)
        self.rules.is_current = True
        self.rules.save(update_fields=["is_current"])
        unknown = self._phone("not-a-real-token")
        self.assertEqual(unknown.status_code, 404)
        self.assertEqual(unknown.data["detail"], "handoff_invalid")

    def test_a_used_invite_can_still_open_a_handoff(self):
        token = "invite-token-example"
        JoinInvite.objects.create(
            club=self.club,
            token_hash=_digest(token),
            email=EMAIL,
            expires_at=timezone.now() + timedelta(days=7),
            used_at=timezone.now(),
        )
        response = self._create(token=token)
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(JoinSignatureHandoff.objects.get().club, self.club)

    def test_the_nightly_purge_deletes_an_expired_handoff_and_can_run_twice(self):
        raw = self._create().data["token"]
        self._done(raw)
        row = JoinSignatureHandoff.objects.get()
        file_name = row.signature_file.name
        JoinSignatureHandoff.objects.filter(pk=row.pk).update(expires_at=timezone.now() - timedelta(minutes=1))
        fresh = self._create()
        self.assertEqual(fresh.status_code, 201, fresh.data)
        self.assertEqual(purge_expired_onboarding_submissions(), 0)
        self.assertFalse(JoinSignatureHandoff.objects.filter(token_hash=_digest(raw)).exists())
        self.assertFalse(row.signature_file.storage.exists(file_name))
        self.assertTrue(JoinSignatureHandoff.objects.filter(token_hash=_digest(fresh.data["token"])).exists())
        self.assertEqual(purge_expired_onboarding_submissions(), 0)
        self.assertTrue(JoinSignatureHandoff.objects.filter(token_hash=_digest(fresh.data["token"])).exists())

    def test_filing_the_application_keeps_the_drawing_on_the_submission_only(self):
        raw = self._create().data["token"]
        self.assertEqual(self._done(raw).status_code, 200)
        ready = self._poll(raw)
        signature = base64.b64decode(ready.data["signature"])
        filed = self.client.post(
            f"/api/club-management/onboarding/public/{self.settings.link_token}/adult/",
            {
                "proof": self.proof,
                "last_name": "Keller",
                "first_name": "Lea",
                "date_of_birth": "1971-10-02",
                "sex": "F",
                "nationality": "LU",
                "ssn_country": "LU",
                "social_security_number": SSN,
                "address": json.dumps(
                    {
                        "postal_code": "1234",
                        "locality": "Exampleville",
                        "street": "Rue des Exemples",
                        "house_number": "12",
                        "country": "LU",
                    }
                ),
                "phone_mobile": "621000000",
                "emergency": "[]",
                "publication": json.dumps({"publish_social": False, "publish_webpage": False, "publish_print": False}),
                "health_none": "false",
                "health_codes": "[]",
                "medical_summary": "",
                "health_consent": "false",
                "rules_accepted": "true",
                "signature": SimpleUploadedFile("signature.png", signature, content_type="image/png"),
            },
            format="multipart",
        )
        self.assertEqual(filed.status_code, 201, filed.data)
        submission = OnboardingSubmission.objects.get()
        self.assertEqual(submission.read_signature(), signature)
        self.assertFalse(Member.objects.filter(club=self.club).exists())
        handoff = JoinSignatureHandoff.objects.get(token_hash=_digest(raw))
        self.assertFalse(handoff.signature_file)
        self.proof_row.refresh_from_db()
        self.assertIsNotNone(self.proof_row.used_at)

    def test_create_and_phone_reads_are_rate_limited(self):
        cache.clear()
        caller = {"HTTP_X_FORWARDED_FOR": "203.0.113.60"}
        with (
            patch("clubmgmt.onboarding_code.HANDOFF_CREATE_IP_LIMIT", 2),
            patch("clubmgmt.onboarding_code.HANDOFF_CREATE_PROOF_LIMIT", 2),
        ):
            self.assertEqual(self._create(**caller).status_code, 201)
            self.assertEqual(self._create(**caller).status_code, 201)
            blocked = self._create(**caller)
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(blocked.data["detail"], "rate_submit")
        known = self._create(**{"HTTP_X_FORWARDED_FOR": "203.0.113.61"}).data["token"]
        with (
            patch("clubmgmt.onboarding_code.HANDOFF_READ_IP_LIMIT", 2),
            patch("clubmgmt.onboarding_code.HANDOFF_READ_TOKEN_LIMIT", 2),
        ):
            reader = {"HTTP_X_FORWARDED_FOR": "203.0.113.62"}
            self.assertEqual(self._phone(known, **reader).status_code, 200)
            self.assertEqual(self._phone(known, **reader).status_code, 200)
            limited = self._phone(known, **reader)
        self.assertEqual(limited.status_code, 429)
        self.assertEqual(limited.data["detail"], "rate_link")
        self.assertNotIn(known, json.dumps(limited.data))
