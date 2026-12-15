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
from members.models import Member

from .enrolment_pdf import EnrolmentPdfError, approve_adult_enrolment
from .models import Family, MemberContact, MemberRecord as ClubMemberRecord, Person
from .onboarding_models import (
    ClubOnboardingSettings,
    ClubRulesVersion,
    JoinEmailProof,
    JoinInvite,
    OnboardingSubmission,
)

SSN = "1971100213046"
SUMMARY = "Inhaler in the kit bag."
SIGNER = "KELLER Lea"
EMAIL = "lea.keller@example.test"


def _png(ink: bool) -> bytes:
    image = Image.new("RGBA", (12, 12), (0, 0, 0, 0))
    if ink:
        image.putpixel((4, 4), (0, 0, 0, 255))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class AdultJoinTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        owner = User.objects.create_user(username="adult-owner", password="pass12345", role=User.Roles.LTF_ADMIN)
        self.club = Club.objects.create(name="Example Dojang", created_by=owner)
        self.settings = ClubOnboardingSettings.objects.create(club=self.club, public_link_enabled=True)
        self.rules = ClubRulesVersion.objects.create(
            club=self.club,
            version=1,
            effective_on=timezone.localdate(),
            url="https://example.test/rules",
            sha256="ab" * 32,
            is_current=True,
            created_by=owner,
        )
        self.proof = "proof-token-example"
        JoinEmailProof.objects.create(
            club=self.club,
            email=EMAIL,
            token_hash=_digest(self.proof),
            expires_at=timezone.now() + timedelta(hours=2),
        )

    def _payload(self, **overrides):
        fields = {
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
            "publication": json.dumps({"publish_social": False, "publish_webpage": True, "publish_print": False}),
            "health_none": "false",
            "health_codes": '["other"]',
            "medical_summary": SUMMARY,
            "health_consent": "true",
            "rules_accepted": "true",
        }
        fields.update(overrides)
        return fields

    def _post(self, token=None, signature=True, **overrides):
        data = self._payload(**overrides)
        if signature:
            data["signature"] = SimpleUploadedFile("signature.png", _png(True), content_type="image/png")
        return self.client.post(
            f"/api/club-management/onboarding/public/{token or self.settings.link_token}/adult/",
            data,
            format="multipart",
        )

    def _raw(self, pk: int) -> str:
        table = OnboardingSubmission._meta.db_table
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT social_security_number, health_answers, medical_summary, audit_payload, application FROM {table} WHERE id = %s",
                [pk],
            )
            row = cursor.fetchone()
        return " ".join("" if part is None else str(part) for part in row)

    def test_adult_submission_stores_secrets_encrypted_and_creates_no_member(self):
        members = Member.objects.count()
        people = Person.objects.count()
        families = Family.objects.count()
        users = User.objects.count()
        response = self._post()
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(Member.objects.count(), members)
        self.assertEqual(Person.objects.count(), people)
        self.assertEqual(Family.objects.count(), families)
        self.assertEqual(User.objects.count(), users)
        row = OnboardingSubmission.objects.get(pk=response.data["id"])
        blob = self._raw(row.pk)
        self.assertNotIn(SSN, blob)
        self.assertNotIn("Inhaler", blob)
        self.assertNotIn("Asthma", blob)
        self.assertNotIn(SIGNER, blob)
        self.assertNotIn("signer_name", json.dumps(row.application))
        self.assertNotIn("Inhaler", json.dumps(row.application))
        self.assertNotIn("Asthma", json.dumps(row.application))
        row.refresh_from_db()
        self.assertEqual(row.social_security_number, SSN)
        self.assertEqual(row.medical_summary, "")
        self.assertEqual(row.health_answers, "")
        self.assertFalse(row.medico_file)
        self.assertNotIn("health_consent", row.audit_payload)
        self.assertNotIn("health_codes", json.dumps(row.application))
        self.assertNotEqual(response.data.get("detail"), "signer_mismatch")
        self.assertEqual(json.loads(row.audit_payload)["signer_name"], SIGNER)
        self.assertIn(SIGNER, row.audit_payload)
        self.assertEqual(row.application["last_name"], "KELLER")
        self.assertEqual(row.application["first_name"], "Lea")
        self.assertEqual(row.application["sex"], "F")
        self.assertEqual(row.application["email"], EMAIL)
        self.assertTrue(row.read_signature())
        self.assertEqual(row.pdf_sha256, "")
        self.assertFalse(row.pdf_file)
        self.assertIsNotNone(JoinEmailProof.objects.get(club=self.club).used_at)
        again = self._post()
        self.assertEqual(again.status_code, 403)
        self.assertEqual(again.data["detail"], "email_unverified")

    def test_a_photo_is_neither_required_nor_stored(self):
        self.settings.photo_requirement = ClubOnboardingSettings.Requirement.REQUIRED
        self.settings.save(update_fields=["photo_requirement"])
        missing = self._post()
        self.assertEqual(missing.status_code, 201, missing.data)
        stored = OnboardingSubmission.objects.get()
        self.assertFalse(stored.photo_file)
        self.assertEqual(stored.application["first_name"], "Lea")
        stored.status = OnboardingSubmission.Status.WITHDRAWN
        stored.save(update_fields=["status"])
        JoinEmailProof.objects.filter(club=self.club).update(used_at=None)
        data = self._payload()
        data["signature"] = SimpleUploadedFile("signature.png", _png(True), content_type="image/png")
        data["photo"] = SimpleUploadedFile("face.png", _png(True), content_type="image/png")
        sent = self.client.post(
            f"/api/club-management/onboarding/public/{self.settings.link_token}/adult/",
            data,
            format="multipart",
        )
        self.assertEqual(sent.status_code, 201, sent.data)
        self.assertFalse(OnboardingSubmission.objects.exclude(pk=stored.pk).get().photo_file)

    def test_a_number_already_stored_for_a_member_is_refused(self):
        person = Member.objects.create(club=self.club, first_name="Ada", last_name="EXAMPLE", sex=Member.Sex.FEMALE)
        ClubMemberRecord.objects.create(
            member=person,
            social_security_number="1971 1002 130 46",
            social_security_country="lu",
        )
        stored = person.club_record
        self.assertEqual(stored.social_security_number, SSN)
        self.assertEqual(stored.social_security_country, "LU")
        response = self._post(social_security_number="1971.1002.130-46")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["detail"], "ssn_unaccepted")
        self.assertNotIn("ssn_taken", response.content.decode())
        self.assertNotIn(SSN, response.content.decode())
        self.assertFalse(OnboardingSubmission.objects.exists())

    def test_a_number_on_a_pending_application_is_refused(self):
        first = self._post()
        self.assertEqual(first.status_code, 201, first.data)
        JoinEmailProof.objects.filter(club=self.club).update(used_at=None)
        second = self._post()
        self.assertEqual(second.status_code, 400)
        self.assertEqual(second.data["detail"], "ssn_unaccepted")
        self.assertNotIn("ssn_taken", second.content.decode())
        self.assertNotIn(SSN, second.content.decode())
        self.assertEqual(OnboardingSubmission.objects.count(), 1)

    def test_under_18_is_refused(self):
        response = self._post(date_of_birth="2010-01-01")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["detail"], "age_child")
        self.assertFalse(OnboardingSubmission.objects.exists())

    def test_sex_other_than_male_or_female_is_refused(self):
        response = self._post(sex="X")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["detail"], "sex_invalid")
        self.assertFalse(OnboardingSubmission.objects.exists())

    def test_social_media_writes_all_four_and_rules_are_not_required(self):
        self.rules.is_current = False
        self.rules.save(update_fields=["is_current"])
        response = self._post(
            rules_accepted="false",
            publication=json.dumps({"publish_social": True, "publish_webpage": False, "publish_print": True}),
        )
        self.assertEqual(response.status_code, 201, response.data)
        stored = OnboardingSubmission.objects.get().application["publication"]
        self.assertTrue(stored["publish_social"])
        self.assertFalse(stored["publish_webpage"])
        self.assertTrue(stored["publish_print"])
        self.assertTrue(stored["photo_consent_at"])
        self.assertEqual(stored["photo_consent_version"], "photo-consent-layered-v1")
        application = OnboardingSubmission.objects.get().application
        self.assertEqual(application["photo_consent_version"], "photo-consent-layered-v1")
        audit = json.loads(OnboardingSubmission.objects.get().audit_payload)
        self.assertEqual(audit["photo_consent_version"], "photo-consent-layered-v1")
        self.assertNotIn("rules_version_id", application)

    def test_a_missing_photo_channel_stores_nothing(self):
        cases = [
            ({"publish_webpage": True, "publish_print": False}, "publish_social"),
            ({"publish_social": True, "publish_print": False}, "publish_webpage"),
            ({"publish_social": False, "publish_webpage": True}, "publish_print"),
            ({"publish_social": None, "publish_webpage": False, "publish_print": True}, "publish_social"),
        ]
        for payload, field in cases:
            response = self._post(publication=json.dumps(payload))
            self.assertEqual(response.status_code, 400, response.data)
            self.assertEqual(response.data["detail"], "publication_required")
            self.assertEqual(response.data["field"], field)
            self.assertFalse(OnboardingSubmission.objects.exists())

    def test_unverified_email_cannot_submit(self):
        missing = self._post(proof="")
        self.assertEqual(missing.status_code, 403)
        self.assertEqual(missing.data["detail"], "email_unverified")
        wrong = self._post(proof="not-the-proof")
        self.assertEqual(wrong.status_code, 403)
        self.assertFalse(OnboardingSubmission.objects.exists())

    def test_a_bad_luxembourg_check_digit_is_refused(self):
        response = self._post(social_security_number="1971100213047")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["detail"], "ssn_invalid")
        self.assertFalse(OnboardingSubmission.objects.exists())

    def test_a_number_that_disagrees_with_the_birth_date_is_refused(self):
        response = self._post(date_of_birth="1971-10-03")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["detail"], "ssn_invalid")
        self.assertNotIn("birth", response.data["detail"])
        self.assertFalse(OnboardingSubmission.objects.exists())

    def test_a_blank_number_is_an_invalid_number(self):
        response = self._post(social_security_number="   ")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["detail"], "ssn_invalid")
        self.assertFalse(OnboardingSubmission.objects.exists())

    def test_german_health_insurance_number_is_refused(self):
        response = self._post(
            date_of_birth="1990-01-01",
            ssn_country="DE",
            social_security_number="A123456789",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["detail"], "ssn_invalid")
        self.assertNotIn("health", response.content.decode())
        self.assertNotIn(SSN, response.content.decode())
        self.assertFalse(OnboardingSubmission.objects.exists())

    def test_blank_signature_is_refused(self):
        data = self._payload()
        data["signature"] = SimpleUploadedFile("signature.png", _png(False), content_type="image/png")
        response = self.client.post(
            f"/api/club-management/onboarding/public/{self.settings.link_token}/adult/",
            data,
            format="multipart",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["detail"], "signature_missing")
        self.assertFalse(OnboardingSubmission.objects.exists())

    def test_a_used_invite_can_still_file_with_its_proof(self):
        token = "invite-token-example"
        JoinInvite.objects.create(
            club=self.club,
            token_hash=_digest(token),
            email=EMAIL,
            expires_at=timezone.now() + timedelta(days=7),
            used_at=timezone.now(),
        )
        response = self._post(token=token)
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(OnboardingSubmission.objects.get().club, self.club)

    @override_settings(FERNET_KEYS=[])
    def test_missing_key_refuses_the_application(self):
        response = self._post()
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.data["detail"], "fernet_missing")
        self.assertNotIn(SSN, response.content.decode())
        self.assertNotIn("Inhaler", response.content.decode())
        self.assertFalse(OnboardingSubmission.objects.exists())

    def test_old_health_fields_are_ignored_and_a_medico_file_is_not_stored(self):
        data = self._payload(
            health_codes='["not_a_condition"]',
            health_none="true",
            medical_summary=SUMMARY,
            health_consent="false",
            emergency=json.dumps(
                [{"last_name": "Costa", "first_name": "Bea", "relation": "father", "phone": "621000001"}]
            ),
        )
        data["signature"] = SimpleUploadedFile("signature.png", _png(True), content_type="image/png")
        data["medico"] = SimpleUploadedFile("note.pdf", b"%PDF-1.4 not-stored", content_type="application/pdf")
        response = self.client.post(
            f"/api/club-management/onboarding/public/{self.settings.link_token}/adult/",
            data,
            format="multipart",
        )
        self.assertEqual(response.status_code, 201, response.data)
        row = OnboardingSubmission.objects.get()
        self.assertEqual(row.health_answers, "")
        self.assertEqual(row.medical_summary, "")
        self.assertFalse(row.medico_file)
        self.assertNotIn(SUMMARY, self._raw(row.pk))
        self.assertEqual(row.application["emergency_contacts"][0]["last_name"], "COSTA")

    def test_approval_creates_the_member_on_the_approval_day(self):
        response = self._post(
            communication_language="fr",
            emergency=json.dumps(
                [{"last_name": "Costa", "first_name": "Bea", "relation": "father", "phone": "621000001"}]
            ),
        )
        self.assertEqual(response.status_code, 201, response.data)
        row = OnboardingSubmission.objects.get(pk=response.data["id"])
        with patch("licenses.weasyprint_adapter.write_pdf", return_value=b"%PDF-adult"):
            approve_adult_enrolment(row)
        row.refresh_from_db()
        self.assertEqual(row.status, OnboardingSubmission.Status.APPROVED)
        member = Member.objects.get(email=EMAIL)
        self.assertEqual(member.club_id, self.club.id)
        self.assertEqual(member.first_name, "Lea")
        self.assertEqual(member.last_name, "KELLER")
        self.assertEqual(member.communication_language, "fr")
        self.assertEqual(member.club_record.joined_at, timezone.localdate())
        self.assertEqual(member.club_record.social_security_number, SSN)
        self.assertEqual(member.club_record.nationality_1, "LU")
        address = member.club_addresses.get()
        self.assertEqual(address.street, "Rue des Exemples")
        self.assertEqual(address.house_number, "12")
        self.assertTrue(member.club_phones.filter(number="621000000", label="mobile").exists())
        contact = member.club_contacts.get()
        self.assertEqual(contact.person.last_name, "COSTA")
        self.assertEqual(contact.person.first_name, "Bea")
        self.assertEqual(contact.relation, MemberContact.Relation.FATHER)
        self.assertTrue(contact.is_emergency)
        applicant = row.applicants.get()
        self.assertEqual(applicant.role, "adult")
        self.assertEqual(applicant.member_id, member.id)
        self.assertEqual(applicant.social_security_number, SSN)
        self.assertEqual(Family.objects.count(), 0)
        self.assertEqual(Person.objects.count(), 1)

    def test_approval_refuses_a_number_taken_after_the_form_was_filed(self):
        response = self._post()
        self.assertEqual(response.status_code, 201, response.data)
        other = Member.objects.create(club=self.club, first_name="Ada", last_name="EXAMPLE", sex=Member.Sex.FEMALE)
        ClubMemberRecord.objects.create(
            member=other,
            social_security_number=SSN,
            social_security_country="LU",
        )
        row = OnboardingSubmission.objects.get(pk=response.data["id"])
        with patch("licenses.weasyprint_adapter.write_pdf", return_value=b"%PDF-adult"):
            with self.assertRaises(EnrolmentPdfError) as caught:
                approve_adult_enrolment(row)
        self.assertEqual(caught.exception.code, "ssn_taken")
        row.refresh_from_db()
        self.assertEqual(row.status, OnboardingSubmission.Status.PENDING)
        self.assertFalse(row.applicants.exists())
        self.assertFalse(Member.objects.filter(email=EMAIL).exists())
