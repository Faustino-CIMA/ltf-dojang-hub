"""Contacts, empty families, and enrolment files follow a member delete."""

import io
import tempfile

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.test import TestCase, override_settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from PIL import Image

from accounts.models import User
from clubmgmt.models import (
    Family,
    FamilyMember,
    MemberContact,
    MemberRecord,
    MembershipYearConfirmation,
    Person,
    PersonEmail,
    PersonPhone,
)
from clubmgmt.onboarding_models import OnboardingApplicant, OnboardingSubmission
from clubs.models import Club
from members.deletion import delete_member_if_allowed
from members.models import Member
from members.ssn_identity import ssn_hmac, submission_ssn_taken

SSN = "1893120105732"


def _png(name: str) -> ContentFile:
    buffer = io.BytesIO()
    Image.new("RGB", (2, 2), "white").save(buffer, format="PNG")
    return ContentFile(buffer.getvalue(), name=name)


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class MemberDeleteCleanupTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="cleanup-owner", password="pass12345", role=User.Roles.LTF_ADMIN
        )
        self.club = Club.objects.create(name="Example Dojang", created_by=self.owner)
        self.max = Member.objects.create(
            club=self.club, first_name="Max", last_name="Keller", date_of_birth="2016-03-02"
        )

    def _person(self, first_name="Lea"):
        return Person.objects.create(club=self.club, first_name=first_name, last_name="Keller", sex=Person.Sex.FEMALE)

    def test_a_shared_contact_stays_and_the_last_family_member_removes_the_household(self):
        sibling = Member.objects.create(club=self.club, first_name="Mia", last_name="Keller")
        lea = self._person()
        PersonEmail.objects.create(person=lea, email="lea@example.test")
        PersonPhone.objects.create(person=lea, number="+352621000000")
        MemberContact.objects.create(member=self.max, person=lea, relation=MemberContact.Relation.MOTHER)
        MemberContact.objects.create(member=sibling, person=lea, relation=MemberContact.Relation.MOTHER)
        family = Family.objects.create(club=self.club, name="KELLER", bill_to_person=lea)
        FamilyMember.objects.create(family=family, member=self.max)
        FamilyMember.objects.create(family=family, member=sibling)
        MembershipYearConfirmation.objects.create(club=self.club, year=2026, household_key=f"family-{family.id}")

        max_id = self.max.pk
        family_key = f"family-{family.id}"
        delete_member_if_allowed(self.max)

        self.assertTrue(Person.objects.filter(pk=lea.pk).exists())
        self.assertTrue(PersonEmail.objects.filter(person=lea).exists())
        self.assertTrue(PersonPhone.objects.filter(person=lea).exists())
        self.assertFalse(MemberContact.objects.filter(member_id=max_id).exists())
        self.assertTrue(MemberContact.objects.filter(member=sibling, person=lea).exists())
        self.assertTrue(Family.objects.filter(pk=family.pk).exists())
        self.assertTrue(MembershipYearConfirmation.objects.filter(household_key=family_key).exists())

        delete_member_if_allowed(sibling)
        self.assertFalse(Person.objects.filter(pk=lea.pk).exists())
        self.assertFalse(PersonEmail.objects.filter(email="lea@example.test").exists())
        self.assertFalse(PersonPhone.objects.filter(number="+352621000000").exists())
        self.assertFalse(Family.objects.filter(pk=family.pk).exists())
        self.assertFalse(
            MembershipYearConfirmation.objects.filter(household_key=f"family-{family.id}").exists()
        )

    def test_another_household_confirmation_stays_when_the_empty_family_goes(self):
        lea = self._person()
        PersonEmail.objects.create(person=lea, email="only-lea@example.test")
        MemberContact.objects.create(member=self.max, person=lea, relation=MemberContact.Relation.GUARDIAN)
        family = Family.objects.create(club=self.club, name="KELLER", bill_to_person=lea)
        FamilyMember.objects.create(family=family, member=self.max)
        MembershipYearConfirmation.objects.create(club=self.club, year=2026, household_key=f"family-{family.id}")
        MembershipYearConfirmation.objects.create(club=self.club, year=2026, household_key="family-99999")
        member_key = f"member-{self.max.pk}"
        family_key = f"family-{family.id}"
        MembershipYearConfirmation.objects.create(club=self.club, year=2026, household_key=member_key)

        delete_member_if_allowed(self.max)

        self.assertFalse(Family.objects.filter(pk=family.pk).exists())
        self.assertFalse(MembershipYearConfirmation.objects.filter(household_key=family_key).exists())
        self.assertTrue(MembershipYearConfirmation.objects.filter(household_key="family-99999").exists())
        # Max was in a family, so the member-key confirmation is not this household.
        self.assertTrue(MembershipYearConfirmation.objects.filter(household_key=member_key).exists())

    def test_a_member_with_no_family_drops_that_household_confirmation(self):
        member_key = f"member-{self.max.pk}"
        MembershipYearConfirmation.objects.create(club=self.club, year=2026, household_key=member_key)
        kept = MembershipYearConfirmation.objects.create(club=self.club, year=2026, household_key="member-0")
        delete_member_if_allowed(self.max)
        self.assertFalse(MembershipYearConfirmation.objects.filter(household_key=member_key).exists())
        self.assertTrue(MembershipYearConfirmation.objects.filter(pk=kept.pk).exists())

    def test_a_person_with_a_login_is_kept_and_the_member_login_stays(self):
        login = User.objects.create_user(username="lea-login", password="pass12345", role=User.Roles.MEMBER)
        member_login = User.objects.create_user(username="max-login", password="pass12345", role=User.Roles.MEMBER)
        self.max.user = member_login
        self.max.save(update_fields=["user"])
        lea = self._person()
        lea.user = login
        lea.save(update_fields=["user"])
        MemberContact.objects.create(member=self.max, person=lea, relation=MemberContact.Relation.MOTHER)
        delete_member_if_allowed(self.max)
        self.assertTrue(Person.objects.filter(pk=lea.pk).exists())
        self.assertTrue(User.objects.filter(pk=login.pk).exists())
        self.assertTrue(User.objects.filter(pk=member_login.pk).exists())
        self.assertFalse(Member.objects.filter(user=member_login).exists())

    def test_files_go_on_commit_and_stay_when_the_delete_rolls_back(self):
        key = ssn_hmac("LU", SSN)
        MemberRecord.objects.create(
            member=self.max, social_security_country="LU", social_security_number=SSN
        )
        submission = OnboardingSubmission.objects.create(
            club=self.club,
            status=OnboardingSubmission.Status.APPROVED,
            ssn_country="LU",
            ssn_key=key,
        )
        applicant = OnboardingApplicant.objects.create(
            submission=submission,
            role=OnboardingApplicant.Role.CHILD,
            member=self.max,
            ssn_country="LU",
            ssn_key=key,
        )
        self.max.profile_picture_original.save("max-face.png", _png("max-face.png"), save=True)
        applicant.medico_file.save("medico.bin", ContentFile(b"medico"), save=True)
        applicant.pdf_file.save("enrolment.pdf", ContentFile(b"signed-pdf"), save=True)
        submission.photo_file.save("join.jpg", ContentFile(b"join-photo"), save=True)
        submission.pdf_file.save("form.pdf", ContentFile(b"signed-form"), save=True)
        picture = self.max.profile_picture_original.name
        medico = applicant.medico_file.name
        photo = submission.photo_file.name
        applicant_pdf = applicant.pdf_file.name
        submission_pdf = submission.pdf_file.name
        member_id = self.max.pk

        try:
            with transaction.atomic():
                delete_member_if_allowed(self.max)
                raise RuntimeError("rollback")
        except RuntimeError:
            pass
        self.assertTrue(Member.objects.filter(pk=member_id).exists())
        self.assertTrue(default_storage.exists(picture))
        self.assertTrue(default_storage.exists(medico))
        self.assertTrue(default_storage.exists(photo))
        applicant.refresh_from_db()
        self.assertEqual(applicant.ssn_key, key)

        self.max = Member.objects.get(pk=member_id)
        with self.captureOnCommitCallbacks(execute=True):
            delete_member_if_allowed(self.max)
        self.assertFalse(default_storage.exists(picture))
        self.assertFalse(default_storage.exists(medico))
        self.assertFalse(default_storage.exists(photo))
        self.assertTrue(default_storage.exists(applicant_pdf))
        self.assertTrue(default_storage.exists(submission_pdf))
        applicant.refresh_from_db()
        submission.refresh_from_db()
        self.assertEqual(applicant.ssn_key, "")
        self.assertEqual(applicant.social_security_number, "")
        self.assertEqual(submission.ssn_key, "")
        self.assertEqual(submission.social_security_number, "")
        self.assertEqual(submission.status, OnboardingSubmission.Status.APPROVED)
        self.assertEqual(applicant.pdf_sha256, "")
        self.assertFalse(applicant.medico_file)
        self.assertTrue(applicant.pdf_file)
        self.assertIsNone(applicant.member_id)

    def test_a_child_can_enrol_again_with_the_same_number_after_deletion(self):
        key = ssn_hmac("LU", SSN)
        MemberRecord.objects.create(
            member=self.max, social_security_country="LU", social_security_number=SSN
        )
        decided = timezone.now()
        form = OnboardingSubmission.objects.create(
            club=self.club,
            status=OnboardingSubmission.Status.APPROVED,
            decided_at=decided,
            audit_payload="kept",
        )
        form.pdf_file.save("child.pdf", ContentFile(b"signed-child"), save=True)
        child = OnboardingApplicant.objects.create(
            submission=form,
            role=OnboardingApplicant.Role.CHILD,
            member=self.max,
            ssn_country="LU",
            social_security_number=SSN,
            ssn_key=key,
        )
        sibling = Member.objects.create(club=self.club, first_name="Mia", last_name="Keller")
        sibling_key = ssn_hmac("LU", "1971100213046")
        OnboardingApplicant.objects.create(
            submission=form,
            role=OnboardingApplicant.Role.CHILD,
            position=1,
            member=sibling,
            ssn_country="LU",
            ssn_key=sibling_key,
        )

        delete_member_if_allowed(self.max)

        child.refresh_from_db()
        form.refresh_from_db()
        self.assertEqual(child.ssn_key, "")
        self.assertEqual(child.social_security_number, "")
        self.assertEqual(form.status, OnboardingSubmission.Status.APPROVED)
        self.assertEqual(form.decided_at, decided)
        self.assertEqual(form.audit_payload, "kept")
        self.assertTrue(form.pdf_file)
        self.assertFalse(submission_ssn_taken("LU", SSN))
        again = OnboardingApplicant.objects.create(
            submission=form,
            role=OnboardingApplicant.Role.CHILD,
            position=2,
            ssn_country="LU",
            social_security_number=SSN,
            ssn_key=key,
        )
        self.assertEqual(again.ssn_key, key)
        self.assertEqual(OnboardingApplicant.objects.get(member=sibling).ssn_key, sibling_key)

    def test_an_adult_can_enrol_again_with_the_same_number_after_deletion(self):
        key = ssn_hmac("LU", SSN)
        MemberRecord.objects.create(
            member=self.max, social_security_country="LU", social_security_number=SSN
        )
        decided = timezone.now()
        form = OnboardingSubmission.objects.create(
            club=self.club,
            status=OnboardingSubmission.Status.APPROVED,
            decided_at=decided,
            audit_payload="kept",
            ssn_country="LU",
            social_security_number=SSN,
            ssn_key=key,
        )
        form.pdf_file.save("adult.pdf", ContentFile(b"signed-adult"), save=True)
        pdf_name = form.pdf_file.name

        delete_member_if_allowed(self.max)

        form.refresh_from_db()
        self.assertEqual(form.ssn_key, "")
        self.assertEqual(form.social_security_number, "")
        self.assertEqual(form.status, OnboardingSubmission.Status.APPROVED)
        self.assertEqual(form.decided_at, decided)
        self.assertEqual(form.audit_payload, "kept")
        self.assertEqual(form.pdf_file.name, pdf_name)
        self.assertTrue(default_storage.exists(pdf_name))
        self.assertFalse(submission_ssn_taken("LU", SSN))
        again = OnboardingSubmission.objects.create(
            club=self.club,
            status=OnboardingSubmission.Status.APPROVED,
            ssn_country="LU",
            social_security_number=SSN,
            ssn_key=key,
        )
        self.assertEqual(again.ssn_key, key)

    def test_an_approved_applicant_without_a_member_does_not_block_the_check(self):
        key = ssn_hmac("LU", SSN)
        form = OnboardingSubmission.objects.create(
            club=self.club, status=OnboardingSubmission.Status.APPROVED
        )
        OnboardingApplicant.objects.create(
            submission=form,
            role=OnboardingApplicant.Role.CHILD,
            ssn_country="LU",
            ssn_key=key,
        )
        self.assertFalse(submission_ssn_taken("LU", SSN))
        pending = OnboardingSubmission.objects.create(club=self.club)
        OnboardingApplicant.objects.create(
            submission=pending,
            role=OnboardingApplicant.Role.CHILD,
            ssn_country="LU",
            ssn_key=ssn_hmac("LU", "1971100213046"),
        )
        self.assertTrue(submission_ssn_taken("LU", "1971100213046"))

    def test_deleting_in_one_club_lets_the_same_number_be_filed_in_another(self):
        key = ssn_hmac("LU", SSN)
        MemberRecord.objects.create(
            member=self.max, social_security_country="LU", social_security_number=SSN
        )
        decided = timezone.now()
        home = OnboardingSubmission.objects.create(
            club=self.club, status=OnboardingSubmission.Status.APPROVED, decided_at=decided
        )
        applicant = OnboardingApplicant.objects.create(
            submission=home,
            role=OnboardingApplicant.Role.CHILD,
            member=self.max,
            ssn_country="LU",
            social_security_number=SSN,
            ssn_key=key,
        )
        other = Club.objects.create(name="Other Dojang", created_by=self.owner)
        elsewhere = OnboardingSubmission.objects.create(
            club=other,
            status=OnboardingSubmission.Status.APPROVED,
            decided_at=decided,
            audit_payload="kept",
            ssn_country="LU",
            social_security_number=SSN,
            ssn_key=key,
        )
        elsewhere.pdf_file.save("other.pdf", ContentFile(b"signed-other"), save=True)
        pdf_name = elsewhere.pdf_file.name

        delete_member_if_allowed(self.max)

        applicant.refresh_from_db()
        elsewhere.refresh_from_db()
        self.assertEqual(applicant.ssn_key, "")
        self.assertEqual(applicant.social_security_number, "")
        self.assertEqual(elsewhere.ssn_key, "")
        self.assertEqual(elsewhere.social_security_number, "")
        self.assertEqual(elsewhere.status, OnboardingSubmission.Status.APPROVED)
        self.assertEqual(elsewhere.decided_at, decided)
        self.assertEqual(elsewhere.audit_payload, "kept")
        self.assertEqual(elsewhere.pdf_file.name, pdf_name)
        self.assertTrue(default_storage.exists(pdf_name))
        self.assertFalse(submission_ssn_taken("LU", SSN))
        filed = OnboardingSubmission.objects.create(
            club=other,
            status=OnboardingSubmission.Status.APPROVED,
            ssn_country="LU",
            social_security_number=SSN,
            ssn_key=key,
        )
        self.assertEqual(filed.club_id, other.pk)
        self.assertEqual(filed.ssn_key, key)

    def test_a_pending_application_keeps_the_number_when_the_member_is_deleted(self):
        key = ssn_hmac("LU", SSN)
        MemberRecord.objects.create(
            member=self.max, social_security_country="LU", social_security_number=SSN
        )
        other = Club.objects.create(name="Other Dojang", created_by=self.owner)
        pending = OnboardingSubmission.objects.create(
            club=other, ssn_country="LU", social_security_number=SSN, ssn_key=key
        )

        delete_member_if_allowed(self.max)

        pending.refresh_from_db()
        self.assertEqual(pending.ssn_key, key)
        self.assertTrue(submission_ssn_taken("LU", SSN))
        with self.assertRaises(IntegrityError):
            OnboardingSubmission.objects.create(
                club=other,
                status=OnboardingSubmission.Status.APPROVED,
                ssn_country="LU",
                ssn_key=key,
            )
