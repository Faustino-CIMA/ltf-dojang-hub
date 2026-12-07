import hashlib
import io
import json
from datetime import date, timedelta

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import User
from clubs.models import Club
from members.models import Member
from members.ssn_countries import luxembourg_check_digits

from .enrolment_pdf import EnrolmentPdfError, approve_adult_enrolment
from .models import Family, Person
from .onboarding_models import (
    ClubOnboardingSettings,
    ClubRulesVersion,
    JoinEmailProof,
    OnboardingApplicant,
    OnboardingSubmission,
)

GUARDIAN_SSN = "1893120105732"
EMAIL = "ada.guardian@example.test"


def _child_ssn(serial: str = "001") -> str:
    body = f"20150601{serial}"
    return body + luxembourg_check_digits(body)


def _png() -> bytes:
    image = Image.new("RGBA", (12, 12), (0, 0, 0, 0))
    image.putpixel((4, 4), (0, 0, 0, 255))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class ChildJoinTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        owner = User.objects.create_user(username="child-owner", password="pass12345", role=User.Roles.LTF_ADMIN)
        self.club = Club.objects.create(name="Example Dojang", created_by=owner)
        self.settings = ClubOnboardingSettings.objects.create(club=self.club, public_link_enabled=True)
        ClubRulesVersion.objects.create(
            club=self.club,
            version=1,
            effective_on=timezone.localdate(),
            url="https://example.test/rules",
            sha256="ab" * 32,
            is_current=True,
            created_by=owner,
        )
        self.proof = "child-proof-token"
        JoinEmailProof.objects.create(
            club=self.club,
            email=EMAIL,
            token_hash=_digest(self.proof),
            expires_at=timezone.now() + timedelta(hours=2),
        )
        self.child_number = _child_ssn()

    def _child(self, **overrides):
        row = {
            "last_name": "Keller",
            "first_name": "Ada",
            "date_of_birth": "2015-06-01",
            "sex": "F",
            "nationality": "LU",
            "ssn_country": "LU",
            "social_security_number": self.child_number,
            "health_none": True,
            "health_codes": [],
            "medical_summary": "",
            "health_consent": True,
            "publication": {"publish_social": False, "publish_webpage": True, "publish_print": False},
        }
        row.update(overrides)
        return row

    def _post(self, **overrides):
        fields = {
            "proof": self.proof,
            "guardian_last_name": "Keller",
            "guardian_first_name": "Lea",
            "guardian_mobile": "621000000",
            "guardian_relation": "mother",
            "also_joining": "false",
            "children": json.dumps([self._child()]),
            "address": json.dumps(
                {
                    "postal_code": "1234",
                    "locality": "Exampleville",
                    "street": "Rue des Exemples",
                    "house_number": "12",
                    "country": "LU",
                }
            ),
            "emergency": json.dumps(
                [{"last_name": "Costa", "first_name": "Bea", "relation": "father", "phone": "621000001"}]
            ),
            "rules_accepted": "true",
            "signer_name": "Keller Lea",
            "signature": SimpleUploadedFile("signature.png", _png(), content_type="image/png"),
        }
        fields.update(overrides)
        return self.client.post(
            f"/api/club-management/onboarding/public/{self.settings.link_token}/child/",
            fields,
            format="multipart",
        )

    def _raw_applicant(self, pk: int) -> str:
        table = OnboardingApplicant._meta.db_table
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT social_security_number, health_answers, medical_summary FROM {table} WHERE id = %s",
                [pk],
            )
            row = cursor.fetchone()
        return " ".join("" if part is None else str(part) for part in row)

    def test_a_child_submission_is_stored_without_creating_people(self):
        members = Member.objects.count()
        people = Person.objects.count()
        families = Family.objects.count()
        response = self._post()
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(Member.objects.count(), members)
        self.assertEqual(Person.objects.count(), people)
        self.assertEqual(Family.objects.count(), families)
        row = OnboardingSubmission.objects.get(pk=response.data["id"])
        self.assertEqual(row.application["kind"], "child")
        self.assertEqual(row.application["guardian"]["last_name"], "KELLER")
        self.assertEqual(row.application["guardian"]["also_joining"], False)
        self.assertEqual(row.application["children"][0]["first_name"], "Ada")
        self.assertNotIn(self.child_number, json.dumps(row.application))
        self.assertEqual(row.social_security_number, "")
        applicant = row.applicants.get(role="child")
        self.assertEqual(applicant.social_security_number, self.child_number)
        self.assertNotIn(self.child_number, self._raw_applicant(applicant.pk))
        self.assertTrue(row.read_signature())
        self.assertFalse(row.pdf_file)
        with self.assertRaises(EnrolmentPdfError) as caught:
            approve_adult_enrolment(row)
        self.assertEqual(caught.exception.code, "not_adult")

    def test_a_joining_guardian_is_stored_and_an_adult_child_is_refused(self):
        second = _child_ssn("002")
        response = self._post(
            also_joining="true",
            guardian_date_of_birth="1893-12-01",
            guardian_sex="F",
            guardian_nationality="LU",
            guardian_ssn_country="LU",
            guardian_social_security_number=GUARDIAN_SSN,
            guardian_health_none="true",
            guardian_health_codes="[]",
            guardian_health_consent="true",
            guardian_publication=json.dumps({"publish_print": True}),
            children=json.dumps([self._child(), self._child(first_name="Bea", social_security_number=second)]),
        )
        self.assertEqual(response.status_code, 201, response.data)
        row = OnboardingSubmission.objects.get(pk=response.data["id"])
        self.assertEqual(row.applicants.filter(role="child").count(), 2)
        guardian = row.applicants.get(role="guardian")
        self.assertEqual(guardian.social_security_number, GUARDIAN_SSN)
        self.assertNotIn(GUARDIAN_SSN, json.dumps(row.application))
        self.assertEqual(Member.objects.count(), 0)
        JoinEmailProof.objects.filter(club=self.club).update(used_at=None)
        adult_child = self._post(children=json.dumps([self._child(date_of_birth="1893-12-01", social_security_number=GUARDIAN_SSN)]))
        self.assertEqual(adult_child.status_code, 400)
        self.assertEqual(adult_child.data["detail"], "age_adult")
        self.assertNotIn(GUARDIAN_SSN, adult_child.content.decode())

    def test_duplicate_numbers_and_a_child_on_the_adult_path_are_refused(self):
        same = self._post(
            children=json.dumps(
                [
                    self._child(),
                    self._child(first_name="Bea", social_security_number=self.child_number),
                ]
            )
        )
        self.assertEqual(same.status_code, 400)
        self.assertEqual(same.data["detail"], "ssn_taken")
        self.assertNotIn(self.child_number, same.content.decode())
        self.assertEqual(OnboardingSubmission.objects.count(), 0)
        taken = Member.objects.create(
            club=self.club,
            first_name="Cal",
            last_name="Example",
            sex=Member.Sex.MALE,
            date_of_birth=date(2015, 6, 1),
        )
        from .models import MemberRecord

        MemberRecord.objects.create(member=taken, social_security_number=self.child_number, social_security_country="LU")
        used = self._post()
        self.assertEqual(used.status_code, 400)
        self.assertEqual(used.data["detail"], "ssn_taken")
        adult = self.client.post(
            f"/api/club-management/onboarding/public/{self.settings.link_token}/adult/",
            {
                "proof": self.proof,
                "last_name": "Keller",
                "first_name": "Ada",
                "date_of_birth": "2015-06-01",
                "sex": "F",
                "nationality": "LU",
                "ssn_country": "LU",
                "social_security_number": _child_ssn("003"),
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
                "health_none": "true",
                "health_codes": "[]",
                "health_consent": "true",
                "signer_name": "Keller Ada",
                "signature": SimpleUploadedFile("signature.png", _png(), content_type="image/png"),
            },
            format="multipart",
        )
        self.assertEqual(adult.status_code, 400)
        self.assertEqual(adult.data["detail"], "age_child")
