from datetime import timedelta

from django.core.files.base import ContentFile
from django.db import connection
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.models import User
from clubs.models import Club
from licenses.fields import MissingFernetKey

from .onboarding_models import OnboardingRetention, OnboardingSubmission
from .onboarding_purge import purge_expired_onboarding_submissions

SSN = "1893120105732"
HEALTH = '{"inhaler": "in the kit bag"}'
SUMMARY = "Inhaler in the kit bag."
SIGNER = "KELLER Lea"


def _raw(pk: int) -> tuple:
    table = OnboardingSubmission._meta.db_table
    with connection.cursor() as cursor:
        cursor.execute(
            f"SELECT social_security_number, health_answers, medical_summary, audit_payload FROM {table} WHERE id = %s",
            [pk],
        )
        return cursor.fetchone()


class OnboardingSubmissionTests(TestCase):
    def setUp(self):
        owner = User.objects.create_user(username="stage-owner", password="pass12345", role=User.Roles.LTF_ADMIN)
        self.club = Club.objects.create(name="Example Dojang", created_by=owner)

    def _filed(self, **extra) -> OnboardingSubmission:
        row = OnboardingSubmission(
            club=self.club,
            ssn_country="LU",
            social_security_number=SSN,
            health_answers=HEALTH,
            medical_summary=SUMMARY,
            audit_payload='{"signer_name": "KELLER Lea"}',
            pdf_sha256="ab" * 32,
            **extra,
        )
        row.save()
        row.store_medico(b"fake-medico-bytes", "note.bin")
        row.store_signature(b"fake-signature-bytes", "sign.bin")
        row.pdf_file.save("fiche.pdf", ContentFile(b"%PDF-1.4 fake"), save=False)
        row.save()
        return row

    def test_database_row_does_not_hold_the_plain_secrets(self):
        row = self._filed()
        stored = _raw(row.pk)
        blob = " ".join(part or "" for part in stored)
        self.assertNotIn(SSN, blob)
        self.assertNotIn("inhaler", blob)
        self.assertNotIn(SIGNER, blob)
        row.refresh_from_db()
        self.assertEqual(row.social_security_number, SSN)
        self.assertEqual(row.health_answers, HEALTH)
        self.assertEqual(row.medical_summary, SUMMARY)
        self.assertIn(SIGNER, row.audit_payload)
        self.assertEqual(row.read_medico(), b"fake-medico-bytes")
        with row.medico_file.open("rb") as handle:
            self.assertNotIn(b"fake-medico-bytes", handle.read())
        self.assertNotIn(SSN, str(row.medico_file.name))

    @override_settings(FERNET_KEYS=[])
    def test_save_is_refused_when_the_key_is_missing(self):
        row = OnboardingSubmission(
            club=self.club,
            social_security_number=SSN,
            health_answers=HEALTH,
        )
        with self.assertRaises(MissingFernetKey) as caught:
            row.save()
        self.assertNotIn(SSN, str(caught.exception))
        self.assertNotIn("inhaler", str(caught.exception))
        self.assertFalse(OnboardingSubmission.objects.filter(club=self.club).exists())

    def test_purge_deletes_old_waiting_files_and_can_run_twice(self):
        OnboardingRetention.load()
        old = self._filed()
        fresh = self._filed()
        decided = self._filed()
        decided.status = OnboardingSubmission.Status.APPROVED
        decided.save()
        OnboardingSubmission.objects.filter(pk=old.pk).update(filed_at=timezone.now() - timedelta(days=31))
        OnboardingSubmission.objects.filter(pk=fresh.pk).update(filed_at=timezone.now() - timedelta(days=10))
        OnboardingSubmission.objects.filter(pk=decided.pk).update(filed_at=timezone.now() - timedelta(days=31))
        medico_name = old.medico_file.name
        self.assertTrue(old.medico_file.storage.exists(medico_name))
        self.assertEqual(purge_expired_onboarding_submissions(), 1)
        self.assertFalse(OnboardingSubmission.objects.filter(pk=old.pk).exists())
        self.assertTrue(OnboardingSubmission.objects.filter(pk=fresh.pk).exists())
        self.assertTrue(OnboardingSubmission.objects.filter(pk=decided.pk).exists())
        self.assertFalse(old.medico_file.storage.exists(medico_name))
        self.assertEqual(purge_expired_onboarding_submissions(), 0)
        self.assertTrue(OnboardingSubmission.objects.filter(pk=fresh.pk).exists())

    def test_rejection_clears_secrets_and_keeps_the_decision(self):
        row = self._filed()
        pdf_name = row.pdf_file.name
        row.wipe_sensitive("Not this club.")
        row.refresh_from_db()
        stored = _raw(row.pk)
        blob = " ".join(part or "" for part in stored)
        self.assertNotIn(SSN, blob)
        self.assertNotIn("inhaler", blob)
        self.assertEqual(row.social_security_number, "")
        self.assertEqual(row.health_answers, "")
        self.assertEqual(row.medical_summary, "")
        self.assertEqual(row.audit_payload, "")
        self.assertFalse(row.medico_file)
        self.assertFalse(row.signature_file)
        self.assertEqual(row.status, OnboardingSubmission.Status.REJECTED)
        self.assertEqual(row.decision_reason, "Not this club.")
        self.assertEqual(row.club_id, self.club.id)
        self.assertIsNotNone(row.decided_at)
        self.assertEqual(row.pdf_sha256, "ab" * 32)
        self.assertTrue(row.pdf_file.storage.exists(pdf_name))

    def test_purge_uses_the_retention_setting_and_runs_nightly(self):
        from django.conf import settings

        retention = OnboardingRetention.load()
        self.assertEqual(retention.purge_after_days, 30)
        retention.purge_after_days = 1
        retention.save()
        row = self._filed()
        OnboardingSubmission.objects.filter(pk=row.pk).update(filed_at=timezone.now() - timedelta(days=2))
        self.assertEqual(purge_expired_onboarding_submissions(), 1)
        entry = settings.CELERY_BEAT_SCHEDULE["purge-onboarding-submissions-daily"]
        self.assertEqual(entry["task"], "clubmgmt.tasks.purge_onboarding_submissions")
