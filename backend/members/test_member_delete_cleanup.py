"""Contacts, empty families, and enrolment files follow a member delete."""

import io
import tempfile

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.test import TestCase, override_settings
from django.db import transaction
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
from members.ssn_identity import ssn_hmac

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
        submission = OnboardingSubmission.objects.create(club=self.club, ssn_country="LU", ssn_key=key)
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
        self.assertEqual(applicant.ssn_key, key)
        self.assertEqual(submission.ssn_key, key)
        self.assertEqual(applicant.pdf_sha256, "")
        self.assertFalse(applicant.medico_file)
        self.assertTrue(applicant.pdf_file)
        self.assertIsNone(applicant.member_id)

    def test_a_closed_application_and_its_files_go_with_the_member(self):
        key = ssn_hmac("LU", SSN)
        MemberRecord.objects.create(
            member=self.max, social_security_country="LU", social_security_number=SSN
        )
        form = OnboardingSubmission.objects.create(
            club=self.club,
            status=OnboardingSubmission.Status.APPROVED,
            audit_payload="kept-until-delete",
            ssn_country="LU",
            ssn_key=key,
        )
        form.pdf_file.save("form.pdf", ContentFile(b"shared-pdf"), save=True)
        form.signature_file.save("sign.bin", ContentFile(b"ink"), save=True)
        form.photo_file.save("face.jpg", ContentFile(b"photo"), save=True)
        form.medico_file.save("note.bin", ContentFile(b"medico"), save=True)
        child = OnboardingApplicant.objects.create(
            submission=form,
            role=OnboardingApplicant.Role.CHILD,
            member=self.max,
            ssn_country="LU",
            ssn_key=key,
        )
        child.pdf_file.save("child.pdf", ContentFile(b"child-pdf"), save=True)
        child.medico_file.save("child-medico.bin", ContentFile(b"child-medico"), save=True)
        names = [
            form.pdf_file.name,
            form.signature_file.name,
            form.photo_file.name,
            form.medico_file.name,
            child.pdf_file.name,
            child.medico_file.name,
        ]
        form_id = form.pk
        child_id = child.pk

        with self.captureOnCommitCallbacks(execute=True):
            delete_member_if_allowed(self.max)

        self.assertFalse(OnboardingSubmission.objects.filter(pk=form_id).exists())
        self.assertFalse(OnboardingApplicant.objects.filter(pk=child_id).exists())
        for name in names:
            self.assertFalse(default_storage.exists(name))

    def test_a_sibling_keeps_the_shared_pdf_when_one_child_is_deleted(self):
        sibling = Member.objects.create(club=self.club, first_name="Mia", last_name="Keller")
        form = OnboardingSubmission.objects.create(
            club=self.club, status=OnboardingSubmission.Status.APPROVED, audit_payload="household"
        )
        form.pdf_file.save("shared.pdf", ContentFile(b"shared"), save=True)
        form.signature_file.save("sign.bin", ContentFile(b"ink"), save=True)
        shared = form.pdf_file.name
        signature = form.signature_file.name
        child = OnboardingApplicant.objects.create(
            submission=form, role=OnboardingApplicant.Role.CHILD, member=self.max
        )
        child.pdf_file.save("max.pdf", ContentFile(b"max-pdf"), save=True)
        child_pdf = child.pdf_file.name
        other = OnboardingApplicant.objects.create(
            submission=form,
            role=OnboardingApplicant.Role.CHILD,
            position=1,
            member=sibling,
        )
        other.pdf_file.save("mia.pdf", ContentFile(b"mia-pdf"), save=True)
        other_pdf = other.pdf_file.name

        with self.captureOnCommitCallbacks(execute=True):
            delete_member_if_allowed(self.max)

        self.assertFalse(OnboardingApplicant.objects.filter(pk=child.pk).exists())
        self.assertFalse(default_storage.exists(child_pdf))
        self.assertTrue(OnboardingSubmission.objects.filter(pk=form.pk).exists())
        self.assertTrue(OnboardingApplicant.objects.filter(pk=other.pk).exists())
        self.assertTrue(default_storage.exists(shared))
        self.assertTrue(default_storage.exists(signature))
        self.assertTrue(default_storage.exists(other_pdf))
        form.refresh_from_db()
        self.assertEqual(form.audit_payload, "household")

    def test_the_same_number_in_another_club_is_removed_with_the_member(self):
        key = ssn_hmac("LU", SSN)
        MemberRecord.objects.create(
            member=self.max, social_security_country="LU", social_security_number=SSN
        )
        other = Club.objects.create(name="Other Dojang", created_by=self.owner)
        elsewhere = OnboardingSubmission.objects.create(
            club=other,
            status=OnboardingSubmission.Status.WITHDRAWN,
            audit_payload="other-club",
            ssn_country="LU",
            ssn_key=key,
        )
        elsewhere.pdf_file.save("other.pdf", ContentFile(b"other-pdf"), save=True)
        pdf_name = elsewhere.pdf_file.name
        form_id = elsewhere.pk

        with self.captureOnCommitCallbacks(execute=True):
            delete_member_if_allowed(self.max)

        self.assertFalse(OnboardingSubmission.objects.filter(pk=form_id).exists())
        self.assertFalse(default_storage.exists(pdf_name))
        again = OnboardingSubmission.objects.create(
            club=other,
            status=OnboardingSubmission.Status.APPROVED,
            ssn_country="LU",
            ssn_key=key,
        )
        self.assertEqual(again.club_id, other.pk)
