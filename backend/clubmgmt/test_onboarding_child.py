import hashlib
import io
import json
from datetime import date, timedelta
from decimal import Decimal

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
from members.ssn_countries import luxembourg_check_digits

from licenses.fields import MissingFernetKey

from .enrolment_pdf import EnrolmentPdfError, approve_adult_enrolment
from .models import (
    Family,
    FamilyMember,
    FamilyRebateRule,
    MemberContact,
    MemberHealthNote,
    MemberRecord,
    MembershipFee,
    Person,
)
from .onboarding_approve import approve_child_enrolment
from .onboarding_models import (
    ClubOnboardingSettings,
    ClubRulesVersion,
    JoinEmailProof,
    OnboardingApplicant,
    OnboardingSubmission,
)

GUARDIAN_SSN = "1971100213046"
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
            "signature": SimpleUploadedFile("signature.png", _png(), content_type="image/png"),
        }
        fields.update(overrides)
        if str(fields.get("also_joining")).lower() in {"1", "true", "yes", "on"} and "guardian_publication" not in overrides:
            fields["guardian_publication"] = json.dumps(
                {"publish_social": False, "publish_webpage": False, "publish_print": True}
            )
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
        self.assertNotIn("rules_accepted", row.application)
        self.assertNotIn("rules_accepted", json.loads(row.audit_payload))
        self.assertNotEqual(response.data.get("detail"), "signer_mismatch")
        self.assertEqual(json.loads(row.audit_payload)["signer_name"], "KELLER Lea")
        self.assertEqual(row.application["children"][0]["publication"]["photo_consent_version"], "photo-consent-layered-v1")
        self.assertTrue(row.application["children"][0]["publication"]["photo_consent_at"])
        self.assertFalse(row.application["children"][0]["publication"]["publish_social"])
        self.assertTrue(row.application["children"][0]["publication"]["publish_webpage"])
        self.assertEqual(row.application["photo_consent_version"], "photo-consent-layered-v1")
        self.assertEqual(json.loads(row.audit_payload)["photo_consent_version"], "photo-consent-layered-v1")
        self.assertFalse(row.pdf_file)
        with self.assertRaises(EnrolmentPdfError) as caught:
            approve_adult_enrolment(row)
        self.assertEqual(caught.exception.code, "not_adult")

    def test_a_missing_child_photo_channel_stores_nothing(self):
        incomplete = {"publish_social": True, "publish_webpage": False}
        response = self._post(children=json.dumps([self._child(publication=incomplete)]))
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(response.data["detail"], "publication_required")
        self.assertEqual(response.data["field"], "publish_print")
        self.assertFalse(OnboardingSubmission.objects.exists())
        guardian = self._post(
            also_joining="true",
            guardian_date_of_birth="1971-10-02",
            guardian_sex="F",
            guardian_nationality="LU",
            guardian_ssn_country="LU",
            guardian_social_security_number=GUARDIAN_SSN,
            guardian_publication=json.dumps({"publish_print": True}),
        )
        self.assertEqual(guardian.status_code, 400, guardian.data)
        self.assertEqual(guardian.data["detail"], "publication_required")
        self.assertEqual(guardian.data["field"], "publish_social")
        self.assertFalse(OnboardingSubmission.objects.exists())

    def test_a_joining_guardian_is_stored_and_an_adult_child_is_refused(self):
        second = _child_ssn("002")
        response = self._post(
            also_joining="true",
            guardian_date_of_birth="1971-10-02",
            guardian_sex="F",
            guardian_nationality="LU",
            guardian_ssn_country="LU",
            guardian_social_security_number=GUARDIAN_SSN,
            guardian_health_none="true",
            guardian_health_codes="[]",
            guardian_health_consent="true",
            guardian_publication=json.dumps({"publish_social": False, "publish_webpage": False, "publish_print": True}),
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
        adult_child = self._post(children=json.dumps([self._child(date_of_birth="1971-10-02", social_security_number=GUARDIAN_SSN)]))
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
        self.assertEqual(same.data["detail"], "ssn_unaccepted")
        self.assertNotIn("ssn_taken", same.content.decode())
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
        self.assertEqual(used.data["detail"], "ssn_unaccepted")
        self.assertNotIn("ssn_taken", used.content.decode())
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
                "signature": SimpleUploadedFile("signature.png", _png(), content_type="image/png"),
            },
            format="multipart",
        )
        self.assertEqual(adult.status_code, 400)
        self.assertEqual(adult.data["detail"], "age_child")

    def _fee(self):
        return MembershipFee.objects.create(club=self.club, name="Youth", amount="120.00", year=2026, is_active=True)

    def test_approval_creates_two_children_and_a_guardian_member(self):
        second = _child_ssn("002")
        response = self._post(
            also_joining="true",
            guardian_date_of_birth="1971-10-02",
            guardian_sex="F",
            guardian_nationality="LU",
            guardian_ssn_country="LU",
            guardian_social_security_number=GUARDIAN_SSN,
            guardian_health_none="true",
            guardian_health_codes="[]",
            guardian_health_consent="true",
            guardian_publication=json.dumps({"publish_social": False, "publish_webpage": False, "publish_print": True}),
            children=json.dumps(
                [
                    self._child(),
                    self._child(
                        first_name="Bea",
                        social_security_number=second,
                        publication={"publish_social": False, "publish_webpage": True, "publish_print": False},
                    ),
                ]
            ),
        )
        self.assertEqual(response.status_code, 201, response.data)
        row = OnboardingSubmission.objects.get(pk=response.data["id"])
        row.application = {**row.application, "communication_language": "fr"}
        row.save(update_fields=["application"])
        fee = self._fee()
        with patch("licenses.weasyprint_adapter.write_pdf", return_value=b"%PDF"):
            with patch("accounts.email_utils.send_resend_email"):
                approved = approve_child_enrolment(row, fee_id=fee.id)
        self.assertEqual(approved.status, OnboardingSubmission.Status.APPROVED)
        self.assertFalse(approved.pdf_file)
        ada = Member.objects.get(first_name="Ada")
        bea = Member.objects.get(first_name="Bea")
        guardian = Member.objects.get(first_name="Lea")
        self.assertEqual(ada.belt_rank, "10th Kup")
        self.assertEqual(ada.communication_language, "fr")
        self.assertEqual(bea.communication_language, "fr")
        self.assertEqual(guardian.communication_language, "fr")
        self.assertEqual(bea.belt_rank, "10th Kup")
        self.assertEqual(guardian.belt_rank, "10th Kup")
        self.assertEqual(ada.club_record.social_security_number, self.child_number)
        from members.ssn_identity import ssn_hmac

        self.assertEqual(ada.club_record.ssn_key, ssn_hmac("LU", self.child_number))
        self.assertEqual(bea.club_record.ssn_key, ssn_hmac("LU", second))
        self.assertEqual(guardian.club_record.ssn_key, ssn_hmac("LU", GUARDIAN_SSN))
        self.assertNotIn(self.child_number, ada.club_record.ssn_key)
        self.assertTrue(bea.club_record.publish_webpage)
        self.assertIsNotNone(bea.club_record.photo_consent_at)
        self.assertEqual(bea.club_record.photo_consent_version, "photo-consent-layered-v1")
        self.assertTrue(guardian.club_record.publish_print)
        self.assertEqual(guardian.club_record.photo_consent_version, "photo-consent-layered-v1")
        self.assertIsNotNone(guardian.club_record.photo_consent_at)
        self.assertEqual(ada.club_record.medical_notes, "")
        self.assertFalse(MemberHealthNote.objects.filter(member=ada).exists())
        family = Family.objects.get(club=self.club)
        self.assertEqual(
            set(FamilyMember.objects.filter(family=family).values_list("member_id", flat=True)),
            {ada.id, bea.id, guardian.id},
        )
        self.assertEqual(family.invoice_member_id, guardian.id)
        self.assertIsNone(family.bill_to_person_id)
        self.assertTrue(MemberContact.objects.filter(member=ada, person__converted_member=guardian, relation="mother").exists())
        self.assertTrue(MemberContact.objects.filter(member=ada, is_emergency=True, is_primary=True).exists())
        self.assertEqual(self.club.orders.count(), 1)
        applicant = row.applicants.get(role="child", position=0)
        self.assertNotIn(self.child_number, self._raw_applicant(applicant.pk))

    def test_a_guardian_who_does_not_join_is_billed_as_a_person(self):
        response = self._post()
        self.assertEqual(response.status_code, 201, response.data)
        row = OnboardingSubmission.objects.get(pk=response.data["id"])
        with patch("licenses.weasyprint_adapter.write_pdf", return_value=b"%PDF"):
            with patch("accounts.email_utils.send_resend_email"):
                approve_child_enrolment(row, fee_id=self._fee().id)
        self.assertFalse(Member.objects.filter(first_name="Lea").exists())
        person = Person.objects.get(first_name="Lea", last_name="KELLER")
        family = Family.objects.get()
        self.assertEqual(family.bill_to_person_id, person.id)
        self.assertEqual(family.memberships.count(), 1)
        self.assertEqual(family.club.orders.count(), 1)

    def test_a_duplicate_number_and_a_missing_key_refuse_approval(self):
        response = self._post()
        row = OnboardingSubmission.objects.get(pk=response.data["id"])
        other = Member.objects.create(club=self.club, first_name="Cal", last_name="Taken", sex=Member.Sex.MALE, date_of_birth=date(2015, 6, 1))
        MemberRecord.objects.create(member=other, social_security_number=self.child_number, social_security_country="LU")
        with self.assertRaises(EnrolmentPdfError) as caught:
            approve_child_enrolment(row, fee_id=self._fee().id)
        self.assertEqual(caught.exception.code, "ssn_taken")
        self.assertEqual(Member.objects.filter(first_name="Ada").count(), 0)
        self.assertEqual(row.status, OnboardingSubmission.Status.PENDING)
        JoinEmailProof.objects.filter(club=self.club).update(used_at=None)
        fresh = self._post(children=json.dumps([self._child(social_security_number=_child_ssn("009"), first_name="Noa")]))
        stored = OnboardingSubmission.objects.get(pk=fresh.data["id"])
        with override_settings(FERNET_KEYS=[]):
            with self.assertRaises(MissingFernetKey):
                approve_child_enrolment(stored, fee_id=self._fee().id)
        self.assertFalse(Member.objects.filter(first_name="Noa").exists())

    def test_two_children_get_two_pdfs_and_the_email_waits_for_approval(self):
        from accounts.models import User
        from modules.codes import build_payload, sign_payload
        from modules.entitlements import install_id_str, redeem_product_code, set_club_assignment
        from modules.registry import CLUB_MANAGEMENT_MODULE_ID

        from .enrolment_pdf import list_enrolment_documents

        htmls = []

        def fake_pdf(html, base_url=None):
            htmls.append(html)
            return f"%PDF-{len(htmls)}".encode()

        with patch("accounts.email_utils.send_resend_email") as mailed:
            response = self._post(
                children=json.dumps(
                    [
                        self._child(),
                        self._child(first_name="Bea", social_security_number=_child_ssn("002")),
                    ]
                )
            )
            self.assertEqual(response.status_code, 201, response.data)
            self.assertEqual(mailed.call_count, 0)
            row = OnboardingSubmission.objects.get(pk=response.data["id"])
            with patch("licenses.weasyprint_adapter.write_pdf", side_effect=fake_pdf):
                approve_child_enrolment(row, fee_id=self._fee().id)
            self.assertEqual(mailed.call_count, 1)
            attachments = mailed.call_args.kwargs["attachments"]
            self.assertEqual(len(attachments), 2)
            self.assertEqual(mailed.call_args.args[0], EMAIL)
        signed = [html for html in htmls if "data:image/png;base64" in html]
        self.assertTrue(all("KELLER Lea" in html for html in signed))
        self.assertTrue(any("KELLER Ada" in html for html in signed))
        self.assertTrue(any("KELLER Bea" in html for html in signed))
        self.assertTrue(any("PDF check" in html and "KELLER Ada" in html for html in signed))
        self.assertTrue(all(EMAIL in html and "Rules version" not in html for html in signed))
        self.assertRegex(" ".join(signed), r"\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}")
        self.assertNotIn(self.child_number, " ".join(htmls))
        self.assertIn("•" * 13, htmls[-1])
        files = list(row.applicants.exclude(pdf_file=""))
        self.assertEqual(len(files), 2)
        for applicant in files:
            self.assertEqual(applicant.pdf_sha256, hashlib.sha256(applicant.read_pdf()).hexdigest())
            self.assertIsNotNone(applicant.member_id)
        admin = User.objects.create_user(username="child-pdf-admin", password="pass12345", role=User.Roles.CLUB_ADMIN)
        self.club.admins.add(admin)
        token = sign_payload(build_payload(module_ids=[CLUB_MANAGEMENT_MODULE_ID], install_id=install_id_str()))
        redeem_product_code(token)
        set_club_assignment(club=self.club, module_id=CLUB_MANAGEMENT_MODULE_ID, enabled=True, user=admin)
        listed = list_enrolment_documents(admin, self.club)
        names = {(item["last_name"], item["first_name"]) for item in listed["enrolments"]}
        self.assertEqual(names, {("KELLER", "Ada"), ("KELLER", "Bea")})
        self.assertTrue(all(item.get("applicant") for item in listed["enrolments"]))
        self.assertEqual(listed["pending"], [])

    def test_a_joining_guardian_gets_an_adult_pdf(self):
        htmls = []

        def fake_pdf(html, base_url=None):
            htmls.append(html)
            return b"%PDF-guardian"

        response = self._post(
            also_joining="true",
            guardian_date_of_birth="1971-10-02",
            guardian_sex="F",
            guardian_nationality="LU",
            guardian_ssn_country="LU",
            guardian_social_security_number=GUARDIAN_SSN,
            guardian_health_none="true",
            guardian_health_codes="[]",
            guardian_health_consent="true",
        )
        self.assertEqual(response.status_code, 201, response.data)
        row = OnboardingSubmission.objects.get(pk=response.data["id"])
        with patch("licenses.weasyprint_adapter.write_pdf", side_effect=fake_pdf):
            with patch("accounts.email_utils.send_resend_email") as mailed:
                approve_child_enrolment(row, fee_id=self._fee().id)
                self.assertEqual(len(mailed.call_args.kwargs["attachments"]), 1)
        self.assertEqual(row.applicants.exclude(pdf_file="").count(), 2)
        guardian_pdf = next(html for html in htmls if "KELLER Ada" not in html)
        self.assertIn("KELLER Lea", guardian_pdf)
        self.assertIn("data:image/png;base64", guardian_pdf)
        self.assertIn("Choice date", guardian_pdf)
        self.assertNotIn("may publish photos", guardian_pdf)
        self.assertNotIn("cnpd.public.lu", guardian_pdf)
        self.assertNotIn(GUARDIAN_SSN, guardian_pdf)

    def _approve(self, row, **kwargs):
        with patch("licenses.weasyprint_adapter.write_pdf", return_value=b"%PDF"):
            with patch("accounts.email_utils.send_resend_email"):
                return approve_child_enrolment(row, fee_id=self._fee().id, **kwargs)

    def test_approval_uses_the_guardian_name_when_no_family_is_chosen(self):
        response = self._post()
        row = OnboardingSubmission.objects.get(pk=response.data["id"])
        approved = self._approve(row)
        family = Family.objects.get(club=self.club)
        self.assertEqual(family.name, "KELLER")
        self.assertEqual(approved.approved_family_name, "KELLER")
        self.assertTrue(approved.approved_family_created)
        self.assertEqual(family.memberships.count(), 1)
        self.assertEqual(self.club.orders.count(), 1)

    def test_approval_uses_an_edited_family_name(self):
        response = self._post()
        row = OnboardingSubmission.objects.get(pk=response.data["id"])
        with self.assertRaises(EnrolmentPdfError) as blank:
            self._approve(row, family_name="   ")
        self.assertEqual(blank.exception.code, "family_name_required")
        with self.assertRaises(EnrolmentPdfError) as long:
            self._approve(row, family_name="K" * 151)
        self.assertEqual(long.exception.code, "family_name_invalid")
        self.assertFalse(Member.objects.filter(first_name="Ada").exists())
        Family.objects.create(club=self.club, name="Costa household")
        approved = self._approve(row, family_name="  Costa household  ")
        names = list(Family.objects.filter(club=self.club).order_by("id").values_list("name", flat=True))
        self.assertEqual(names, ["Costa household", "Costa household"])
        created = Family.objects.filter(club=self.club).order_by("-id").first()
        self.assertEqual(created.memberships.count(), 1)
        self.assertEqual(approved.approved_family_name, "Costa household")
        self.assertTrue(approved.approved_family_created)
        self.assertEqual(self.club.orders.count(), 1)

    def test_approval_adds_the_children_to_an_existing_family(self):
        response = self._post()
        row = OnboardingSubmission.objects.get(pk=response.data["id"])
        existing = Family.objects.create(club=self.club, name="Costa")
        with self.assertRaises(EnrolmentPdfError) as both:
            self._approve(row, family_id=existing.id, family_name="Keller")
        self.assertEqual(both.exception.code, "family_invalid")
        self.assertFalse(Member.objects.filter(first_name="Ada").exists())
        approved = self._approve(row, family_id=existing.id)
        self.assertEqual(Family.objects.filter(club=self.club).count(), 1)
        existing.refresh_from_db()
        self.assertEqual(list(existing.memberships.values_list("member__first_name", flat=True)), ["Ada"])
        self.assertEqual(existing.bill_to_person.first_name, "Lea")
        self.assertEqual(approved.approved_family_name, "Costa")
        self.assertFalse(approved.approved_family_created)
        self.assertEqual(self.club.orders.count(), 1)

    def test_approval_refuses_a_family_from_another_club(self):
        from accounts.models import User
        from modules.codes import build_payload, sign_payload
        from modules.entitlements import install_id_str, redeem_product_code, set_club_assignment
        from modules.registry import CLUB_MANAGEMENT_MODULE_ID

        response = self._post()
        row = OnboardingSubmission.objects.get(pk=response.data["id"])
        owner = User.objects.create_user(username="other-family-owner", password="pass12345", role=User.Roles.LTF_ADMIN)
        elsewhere = Club.objects.create(name="Other Dojang", created_by=owner)
        foreign = Family.objects.create(club=elsewhere, name="Elsewhere")
        with self.assertRaises(EnrolmentPdfError) as caught:
            self._approve(row, family_id=foreign.id)
        self.assertEqual(caught.exception.code, "family_invalid")
        self.assertEqual(caught.exception.status, 400)
        row.refresh_from_db()
        self.assertEqual(row.status, OnboardingSubmission.Status.PENDING)
        self.assertFalse(Member.objects.filter(first_name="Ada").exists())
        self.assertFalse(foreign.memberships.exists())

        admin = User.objects.create_user(username="child-family-admin", password="pass12345", role=User.Roles.CLUB_ADMIN)
        self.club.admins.add(admin)
        token = sign_payload(build_payload(module_ids=[CLUB_MANAGEMENT_MODULE_ID], install_id=install_id_str()))
        redeem_product_code(token)
        set_club_assignment(club=self.club, module_id=CLUB_MANAGEMENT_MODULE_ID, enabled=True, user=admin)
        from members.test_verification import _open_grace

        _open_grace(admin)
        self.client.force_authenticate(user=admin)
        refused = self.client.post(
            f"/api/club-management/onboarding/submissions/{row.id}/approve/?club={self.club.id}",
            {"fee_id": self._fee().id, "family_id": foreign.id},
            format="json",
        )
        self.assertEqual(refused.status_code, 400, refused.data)
        self.assertEqual(refused.data["detail"], "family_invalid")
        self.assertFalse(Member.objects.filter(first_name="Ada").exists())

    def _lines(self):
        order = self.club.orders.get()
        return list(order.items.order_by("id").values_list("description", "price_snapshot"))

    def test_a_non_joining_guardian_is_invoiced_for_each_child(self):
        second = _child_ssn("004")
        response = self._post(
            children=json.dumps(
                [
                    self._child(),
                    self._child(first_name="Bea", social_security_number=second),
                ]
            )
        )
        row = OnboardingSubmission.objects.get(pk=response.data["id"])
        self._approve(row)
        self.assertFalse(Member.objects.filter(first_name="Lea").exists())
        self.assertFalse(MemberRecord.objects.filter(member__first_name="Lea").exists())
        self.assertEqual(self.club.orders.count(), 1)
        invoice = self.club.orders.get().invoice
        self.assertEqual(invoice.bill_to_name, "KELLER Lea")
        self.assertIn(invoice.member.first_name, {"Ada", "Bea"})
        descriptions = [text for text, _price in self._lines()]
        self.assertEqual(len(descriptions), 2)
        self.assertIn("KELLER Ada", descriptions[0])
        self.assertIn("KELLER Bea", descriptions[1])
        self.assertNotIn("Lea", " ".join(descriptions))
        self.assertEqual([price for _text, price in self._lines()], [Decimal("120.00"), Decimal("120.00")])

    def test_a_joining_guardian_gets_a_third_membership_line(self):
        second = _child_ssn("005")
        response = self._post(
            also_joining="true",
            guardian_date_of_birth="1971-10-02",
            guardian_sex="F",
            guardian_nationality="LU",
            guardian_ssn_country="LU",
            guardian_social_security_number=GUARDIAN_SSN,
            guardian_health_none="true",
            guardian_health_codes="[]",
            guardian_health_consent="true",
            children=json.dumps(
                [
                    self._child(),
                    self._child(first_name="Bea", social_security_number=second),
                ]
            ),
        )
        row = OnboardingSubmission.objects.get(pk=response.data["id"])
        self._approve(row)
        self.assertTrue(Member.objects.filter(first_name="Lea").exists())
        descriptions = [text for text, _price in self._lines()]
        self.assertEqual(len(descriptions), 3)
        self.assertIn("KELLER Ada", descriptions[0])
        self.assertIn("KELLER Bea", descriptions[1])
        self.assertIn("KELLER Lea", descriptions[2])

    def test_a_sibling_rebate_and_an_assigned_fee_set_the_amount(self):
        from .onboarding_approve import _invoice

        FamilyRebateRule.objects.create(club=self.club, member_rank=2, percent_off="50.00")
        second = _child_ssn("006")
        response = self._post(
            children=json.dumps(
                [
                    self._child(),
                    self._child(first_name="Bea", social_security_number=second),
                ]
            )
        )
        row = OnboardingSubmission.objects.get(pk=response.data["id"])
        self._approve(row)
        self.assertEqual([price for _text, price in self._lines()], [Decimal("120.00"), Decimal("60.00")])

        youth = MembershipFee.objects.get(club=self.club, name="Youth")
        adult = MembershipFee.objects.create(club=self.club, name="Adult", amount="200.00", year=2026, is_active=True)
        adult.refresh_from_db()
        ada = Member.objects.get(first_name="Ada")
        ada.club_record.membership_fee = adult
        ada.club_record.save(update_fields=["membership_fee"])
        family = Family.objects.get(club=self.club)
        _invoice(self.club, youth, family, None, [ada])
        item = self.club.orders.order_by("-id").first().items.get()
        self.assertIn("KELLER Ada", item.description)
        self.assertEqual(item.price_snapshot, Decimal("200.00"))

    def test_approval_without_a_fee_creates_no_invoice(self):
        response = self._post()
        row = OnboardingSubmission.objects.get(pk=response.data["id"])
        with patch("licenses.weasyprint_adapter.write_pdf", return_value=b"%PDF"):
            with patch("accounts.email_utils.send_resend_email"):
                approve_child_enrolment(row, fee_id=None)
        self.assertEqual(self.club.orders.count(), 0)
        self.assertTrue(Member.objects.filter(first_name="Ada").exists())
        from .models import BillingReminder

        self.assertFalse(BillingReminder.objects.filter(club=self.club).exists())
