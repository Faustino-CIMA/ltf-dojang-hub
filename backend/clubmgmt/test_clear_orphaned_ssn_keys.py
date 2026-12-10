"""The one-off command lists, then clears, numbers left behind after a member is gone."""

from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from accounts.models import User
from clubmgmt.models import MemberRecord
from clubmgmt.onboarding_models import OnboardingApplicant, OnboardingSubmission
from clubs.models import Club
from members.models import Member
from members.ssn_identity import ssn_hmac

SSN = "1893120105732"
OTHER = "1971100213046"


class ClearOrphanedSsnKeysTests(TestCase):
    def setUp(self):
        owner = User.objects.create_user(username="orphan-owner", password="pass12345", role=User.Roles.LTF_ADMIN)
        self.club = Club.objects.create(name="Example Dojang", created_by=owner)
        self.key = ssn_hmac("LU", SSN)
        self.other_key = ssn_hmac("LU", OTHER)

    def _orphan_child(self):
        form = OnboardingSubmission.objects.create(
            club=self.club, status=OnboardingSubmission.Status.APPROVED
        )
        applicant = OnboardingApplicant.objects.create(
            submission=form,
            role=OnboardingApplicant.Role.CHILD,
            ssn_country="LU",
            social_security_number=SSN,
            ssn_key=self.key,
        )
        return form, applicant

    def test_dry_run_prints_ids_and_writes_nothing(self):
        _form, applicant = self._orphan_child()
        adult = OnboardingSubmission.objects.create(
            club=self.club,
            status=OnboardingSubmission.Status.APPROVED,
            ssn_country="LU",
            social_security_number=SSN,
            ssn_key=self.key,
        )
        out = StringIO()
        call_command("clear_orphaned_ssn_keys", stdout=out)
        text = out.getvalue()
        self.assertIn("dry run", text)
        self.assertIn("applicants: 1", text)
        self.assertIn(str(applicant.pk), text)
        self.assertIn("submissions: 1", text)
        self.assertIn(str(adult.pk), text)
        self.assertNotIn(SSN, text)
        self.assertNotIn("Keller", text)
        applicant.refresh_from_db()
        adult.refresh_from_db()
        self.assertEqual(applicant.ssn_key, self.key)
        self.assertEqual(applicant.social_security_number, SSN)
        self.assertEqual(adult.ssn_key, self.key)

    def test_apply_clears_orphans_and_a_second_run_clears_nothing(self):
        _form, applicant = self._orphan_child()
        adult = OnboardingSubmission.objects.create(
            club=self.club,
            status=OnboardingSubmission.Status.APPROVED,
            ssn_country="LU",
            social_security_number=SSN,
            ssn_key=self.key,
        )
        living = Member.objects.create(
            club=self.club, first_name="Ada", last_name="Keller", date_of_birth="1971-10-02"
        )
        MemberRecord.objects.create(
            member=living, social_security_country="LU", social_security_number=OTHER
        )
        kept = OnboardingSubmission.objects.create(
            club=self.club,
            status=OnboardingSubmission.Status.APPROVED,
            ssn_country="LU",
            ssn_key=self.other_key,
        )
        pending = OnboardingSubmission.objects.create(
            club=self.club,
            ssn_country="LU",
            ssn_key=ssn_hmac("LU", "2000010112345"),
        )
        pending_child = OnboardingApplicant.objects.create(
            submission=pending,
            role=OnboardingApplicant.Role.CHILD,
            ssn_country="LU",
            ssn_key=ssn_hmac("LU", "2000010112345"),
        )

        out = StringIO()
        call_command("clear_orphaned_ssn_keys", "--apply", stdout=out)
        text = out.getvalue()
        self.assertIn("cleared applicants: 1", text)
        self.assertIn("cleared submissions: 1", text)
        self.assertNotIn(SSN, text)
        applicant.refresh_from_db()
        adult.refresh_from_db()
        kept.refresh_from_db()
        pending.refresh_from_db()
        pending_child.refresh_from_db()
        self.assertEqual(applicant.ssn_key, "")
        self.assertEqual(applicant.social_security_number, "")
        self.assertEqual(adult.ssn_key, "")
        self.assertEqual(adult.social_security_number, "")
        self.assertEqual(kept.ssn_key, self.other_key)
        self.assertEqual(pending.ssn_key, ssn_hmac("LU", "2000010112345"))
        self.assertEqual(pending_child.ssn_key, ssn_hmac("LU", "2000010112345"))

        again = StringIO()
        call_command("clear_orphaned_ssn_keys", "--apply", stdout=again)
        second = again.getvalue()
        self.assertIn("cleared applicants: 0", second)
        self.assertIn("applicants: 0", second)
        self.assertIn("cleared submissions: 0", second)
