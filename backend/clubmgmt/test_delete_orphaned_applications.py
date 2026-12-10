"""The one-off command removes enrolments whose members are already gone."""

from io import StringIO

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management import call_command
from django.test import TestCase, override_settings
import tempfile

from accounts.models import User
from clubmgmt.onboarding_models import OnboardingApplicant, OnboardingSubmission
from clubs.models import Club
from members.models import Member
from members.ssn_identity import ssn_hmac

SSN = "1893120105732"


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class DeleteOrphanedApplicationsTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="orphan-app-owner", password="pass12345", role=User.Roles.LTF_ADMIN
        )
        self.club = Club.objects.create(name="Example Dojang", created_by=self.owner)

    def test_dry_run_prints_ids_and_apply_deletes_files(self):
        form = OnboardingSubmission.objects.create(
            club=self.club, status=OnboardingSubmission.Status.APPROVED, audit_payload="old"
        )
        form.pdf_file.save("shared.pdf", ContentFile(b"shared"), save=True)
        form.signature_file.save("sign.bin", ContentFile(b"ink"), save=True)
        first = OnboardingApplicant.objects.create(
            submission=form, role=OnboardingApplicant.Role.CHILD, ssn_country="LU", ssn_key=ssn_hmac("LU", SSN)
        )
        first.pdf_file.save("one.pdf", ContentFile(b"one"), save=True)
        second = OnboardingApplicant.objects.create(
            submission=form,
            role=OnboardingApplicant.Role.CHILD,
            position=1,
            ssn_country="LU",
            ssn_key=ssn_hmac("LU", "1971100213046"),
        )
        pdf_name = form.pdf_file.name
        sign_name = form.signature_file.name
        first_pdf = first.pdf_file.name
        pending = OnboardingSubmission.objects.create(club=self.club)
        pending_child = OnboardingApplicant.objects.create(
            submission=pending, role=OnboardingApplicant.Role.CHILD
        )

        out = StringIO()
        call_command("delete_orphaned_applications", stdout=out)
        text = out.getvalue()
        self.assertIn("dry run", text)
        self.assertIn("applicants: 2", text)
        self.assertIn(str(first.pk), text)
        self.assertIn(str(second.pk), text)
        self.assertIn("submissions: 1", text)
        self.assertIn(str(form.pk), text)
        self.assertNotIn(SSN, text)
        self.assertNotIn("Keller", text)
        self.assertTrue(OnboardingSubmission.objects.filter(pk=form.pk).exists())
        self.assertTrue(default_storage.exists(pdf_name))

        applied = StringIO()
        call_command("delete_orphaned_applications", "--apply", stdout=applied)
        result = applied.getvalue()
        self.assertIn("deleted applicants: 2", result)
        self.assertIn("deleted submissions: 1", result)
        self.assertFalse(OnboardingSubmission.objects.filter(pk=form.pk).exists())
        self.assertFalse(OnboardingApplicant.objects.filter(pk__in=[first.pk, second.pk]).exists())
        self.assertFalse(default_storage.exists(pdf_name))
        self.assertFalse(default_storage.exists(sign_name))
        self.assertFalse(default_storage.exists(first_pdf))
        self.assertTrue(OnboardingSubmission.objects.filter(pk=pending.pk).exists())
        self.assertTrue(OnboardingApplicant.objects.filter(pk=pending_child.pk).exists())

        again = StringIO()
        call_command("delete_orphaned_applications", "--apply", stdout=again)
        self.assertIn("deleted applicants: 0", again.getvalue())
        self.assertIn("deleted submissions: 0", again.getvalue())

    def test_a_sibling_keeps_the_shared_pdf(self):
        living = Member.objects.create(club=self.club, first_name="Mia", last_name="Keller")
        form = OnboardingSubmission.objects.create(
            club=self.club, status=OnboardingSubmission.Status.APPROVED
        )
        form.pdf_file.save("shared.pdf", ContentFile(b"shared"), save=True)
        shared = form.pdf_file.name
        gone = OnboardingApplicant.objects.create(
            submission=form, role=OnboardingApplicant.Role.CHILD
        )
        gone.pdf_file.save("gone.pdf", ContentFile(b"gone"), save=True)
        gone_pdf = gone.pdf_file.name
        OnboardingApplicant.objects.create(
            submission=form, role=OnboardingApplicant.Role.CHILD, position=1, member=living
        )

        call_command("delete_orphaned_applications", "--apply", stdout=StringIO())

        self.assertFalse(OnboardingApplicant.objects.filter(pk=gone.pk).exists())
        self.assertFalse(default_storage.exists(gone_pdf))
        self.assertTrue(OnboardingSubmission.objects.filter(pk=form.pk).exists())
        self.assertTrue(default_storage.exists(shared))
