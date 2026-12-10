"""purge_health_data prints counts, refuses a bare run, and clears only health data."""

import hashlib
import io
import json
from datetime import date
from io import StringIO
from unittest.mock import patch

from django.core.files.storage import default_storage
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image

from accounts.models import User
from clubs.display_dates import format_display_date
from clubs.models import Club
from members.models import Member

from .models import MedicalCheckup, MemberHealthNote, MemberRecord
from .onboarding_models import OnboardingApplicant, OnboardingSubmission


def _png() -> bytes:
    image = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    image.putpixel((2, 2), (0, 0, 0, 255))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


@override_settings(DEBUG=True)
class PurgeHealthDataTests(TestCase):
    def setUp(self):
        owner = User.objects.create_user(username="purge-owner", password="pass12345", role=User.Roles.LTF_ADMIN)
        self.club = Club.objects.create(name="Example Dojang", communication_language="en", created_by=owner)
        self.member = Member.objects.create(club=self.club, first_name="Lea", last_name="Keller")
        MemberRecord.objects.create(member=self.member, medical_notes="clinic secret")
        MemberHealthNote.objects.create(member=self.member, health_answers='{"codes":["asthma"]}', medical_summary="Inhaler")
        MedicalCheckup.objects.create(member=self.member, checked_on=date(2026, 3, 2), notes="old note")
        self.submission = OnboardingSubmission.objects.create(
            club=self.club,
            health_answers='{"none": false}',
            medical_summary="Inhaler in the kit bag.",
            audit_payload=json.dumps(
                {
                    "signer_name": "KELLER Lea",
                    "signed_at": "2026-12-03T13:05:00+00:00",
                    "email": "lea.keller@example.test",
                    "health_consent": True,
                },
                separators=(",", ":"),
            ),
            application={
                "last_name": "Keller",
                "first_name": "Lea",
                "health_consent": True,
                "health_codes": ["asthma"],
                "emergency_contacts": [
                    {"last_name": "Costa", "first_name": "Bea", "relation": "father", "phone": "621000001"}
                ],
            },
        )
        self.submission.store_medico(b"not-a-real-certificate", "note.pdf")
        self.submission.store_signature(_png(), "signature.png")
        self.submission.store_pdf(b"%PDF-1.4 old", "enrolment.pdf")
        self.submission.pdf_sha256 = "old"
        self.submission.save()
        self.applicant = OnboardingApplicant.objects.create(
            submission=self.submission,
            role=OnboardingApplicant.Role.CHILD,
            health_answers='{"none": true}',
            medical_summary="child note",
        )
        self.applicant.store_medico(b"child-file", "child.pdf")
        self.applicant.save()

    def test_a_dry_run_prints_counts_and_changes_nothing(self):
        before_notes = self.member.club_record.medical_notes
        medico = self.submission.medico_file.name
        out = StringIO()
        call_command("purge_health_data", "--dry-run", "--confirm", stdout=out)
        text = out.getvalue()
        self.assertIn("health notes: 1", text)
        self.assertIn("medical notes: 1", text)
        self.assertIn("check-ups: 1", text)
        self.assertIn("submissions: 1", text)
        self.assertIn("applicants: 1", text)
        self.assertIn("storage files deleted: 0", text)
        self.assertIn("dry run", text)
        self.member.club_record.refresh_from_db()
        self.assertEqual(self.member.club_record.medical_notes, before_notes)
        self.assertTrue(MemberHealthNote.objects.filter(member=self.member).exists())
        self.assertTrue(MedicalCheckup.objects.filter(member=self.member).exists())
        self.assertTrue(default_storage.exists(medico))

    def test_a_run_with_no_flag_writes_nothing(self):
        with self.assertRaises(CommandError):
            call_command("purge_health_data")
        self.assertTrue(MemberHealthNote.objects.filter(member=self.member).exists())
        self.assertEqual(self.member.club_record.medical_notes, "clinic secret")

    def test_confirm_clears_health_and_a_second_run_prints_zeros(self):
        medico = self.submission.medico_file.name
        applicant_medico = self.applicant.medico_file.name
        out = StringIO()
        call_command("purge_health_data", "--confirm", stdout=out)
        self.assertFalse(MemberHealthNote.objects.exists())
        self.assertFalse(MedicalCheckup.objects.exists())
        self.member.club_record.refresh_from_db()
        self.assertEqual(self.member.club_record.medical_notes, "")
        self.submission.refresh_from_db()
        self.applicant.refresh_from_db()
        self.assertEqual(self.submission.health_answers, "")
        self.assertEqual(self.submission.medical_summary, "")
        self.assertFalse(self.submission.medico_file)
        self.assertFalse(default_storage.exists(medico))
        self.assertEqual(self.applicant.health_answers, "")
        self.assertEqual(self.applicant.medical_summary, "")
        self.assertFalse(self.applicant.medico_file)
        self.assertFalse(default_storage.exists(applicant_medico))
        self.assertNotIn("health_consent", self.submission.application)
        self.assertNotIn("health_codes", self.submission.application)
        self.assertEqual(self.submission.application["emergency_contacts"][0]["last_name"], "Costa")
        self.assertNotIn("health_consent", self.submission.audit_payload)
        self.assertIn("KELLER Lea", self.submission.audit_payload)
        self.assertIn("storage files deleted: 2", out.getvalue())
        again = StringIO()
        call_command("purge_health_data", "--confirm", stdout=again)
        text = again.getvalue()
        self.assertIn("health notes: 0", text)
        self.assertIn("medical notes: 0", text)
        self.assertIn("check-ups: 0", text)
        self.assertIn("submissions: 0", text)
        self.assertIn("applicants: 0", text)
        self.assertIn("application forms: 0", text)
        self.assertIn("audit payloads: 0", text)
        self.assertIn("storage files deleted: 0", text)

    def test_regenerate_rewrites_the_stored_pdf_once(self):
        seen = {}

        def capture(html, **kwargs):
            seen["html"] = html
            return b"%PDF-1.4 regenerated"

        with patch("licenses.weasyprint_adapter.write_pdf", side_effect=capture):
            out = StringIO()
            call_command("purge_health_data", "--regenerate-pdfs", "--dry-run", stdout=out)
            self.assertIn(f"submission ids: {self.submission.pk}", out.getvalue())
            self.assertIsNone(self.submission.regenerated_at)
            call_command("purge_health_data", "--regenerate-pdfs", "--confirm")
        self.submission.refresh_from_db()
        html = seen["html"]
        self.assertNotIn(">Health<", html)
        self.assertNotIn("Asthma", html)
        self.assertNotIn("Inhaler", html)
        self.assertNotIn("Apte", html)
        self.assertIn("KELLER Lea", html)
        self.assertIn("data:image/png;base64,", html)
        shown = format_display_date(timezone.localdate())
        self.assertIn(f"Regenerated on {shown} without health data (committee decision 9 Dec 2026)", html)
        pdf = self.submission.read_pdf()
        self.assertEqual(pdf, b"%PDF-1.4 regenerated")
        self.assertEqual(self.submission.pdf_sha256, hashlib.sha256(pdf).hexdigest())
        stamped = self.submission.regenerated_at
        self.assertIsNotNone(stamped)
        with patch("licenses.weasyprint_adapter.write_pdf", side_effect=capture):
            call_command("purge_health_data", "--regenerate-pdfs", "--confirm")
        self.submission.refresh_from_db()
        self.assertEqual(self.submission.regenerated_at, stamped)
