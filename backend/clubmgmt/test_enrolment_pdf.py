import hashlib
import io
import json
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import DeskGrant, User
from clubs.models import Club
from modules.codes import build_payload, sign_payload
from modules.entitlements import install_id_str, redeem_product_code, set_club_assignment
from modules.registry import CLUB_MANAGEMENT_MODULE_ID

from .enrolment_pdf import enrolment_pdf_html
from .onboarding_models import ClubOnboardingSettings, ClubRulesVersion, HealthQuestion, OnboardingSubmission
from .publication import LEGACY_SOCIAL_KEYS, publication_social_allowed

SSN = "1893120105732"


def _png() -> bytes:
    image = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    image.putpixel((2, 2), (0, 0, 0, 255))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


@override_settings(DEBUG=True, MODULE_CODE_PUBLIC_KEY="", MODULE_CODE_PRIVATE_KEY="", EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class EnrolmentPdfTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.ltf = User.objects.create_user(username="ltf-pdf", password="pass12345", role=User.Roles.LTF_ADMIN)
        self.admin = User.objects.create_user(username="club-pdf", password="pass12345", role=User.Roles.CLUB_ADMIN)
        self.coach = User.objects.create_user(username="coach-pdf", password="pass12345", role=User.Roles.COACH)
        self.other = User.objects.create_user(username="other-pdf", password="pass12345", role=User.Roles.CLUB_ADMIN)
        self.club = Club.objects.create(
            name="Example Dojang",
            locality="Exampleville",
            communication_language="en",
            created_by=self.ltf,
        )
        self.elsewhere = Club.objects.create(name="Other Dojang", created_by=self.ltf)
        self.club.admins.add(self.admin)
        self.elsewhere.admins.add(self.other)
        self.club.trainers.add(self.coach)
        DeskGrant.objects.create(
            user=self.ltf,
            desk=DeskGrant.Desk.CLUB_ADMIN,
            level=DeskGrant.Level.FULL,
            club=self.club,
            source=DeskGrant.Source.LEGACY,
            valid_from=timezone.localdate(),
        )
        HealthQuestion.objects.get_or_create(
            code="asthma",
            defaults={
                "label_en": "Asthma",
                "label_fr": "Asthme",
                "label_de": "Asthma",
                "label_lb": "Asthma",
                "position": 1,
            },
        )
        self._unlock()
        self.row = self._submission()

    def _unlock(self):
        token = sign_payload(build_payload(module_ids=[CLUB_MANAGEMENT_MODULE_ID], install_id=install_id_str()))
        redeem_product_code(token)
        set_club_assignment(club=self.club, module_id=CLUB_MANAGEMENT_MODULE_ID, enabled=True, user=self.ltf)
        set_club_assignment(club=self.elsewhere, module_id=CLUB_MANAGEMENT_MODULE_ID, enabled=True, user=self.ltf)

    def _submission(self, **extra) -> OnboardingSubmission:
        application = {
            "last_name": "Keller",
            "first_name": "Lea",
            "date_of_birth": "1893-12-01",
            "sex": "F",
            "nationality": "LU",
            "email": "lea.keller@example.test",
            "address": {
                "house_number": "12",
                "street": "Rue des Exemples",
                "postal_code": "1234",
                "locality": "Exampleville",
            },
            "phones": [{"label": "mobile", "number": "621000000"}],
            "emergency_contacts": [
                {
                    "last_name": "Weber",
                    "first_name": "Anna",
                    "relation": "aunt",
                    "phone": "621222222",
                    "email": "anna.weber@example.test",
                    "is_primary": True,
                },
                {
                    "last_name": "Schmit",
                    "first_name": "Marc",
                    "relation": "uncle",
                    "phone": "621333333",
                    "email": "",
                    "is_primary": False,
                },
            ],
            "publication": {
                **{key: True for key in LEGACY_SOCIAL_KEYS},
                "publish_webpage": False,
                "publish_print": True,
            },
        }
        application.update(extra)
        row = OnboardingSubmission(
            club=self.club,
            ssn_country="LU",
            social_security_number=SSN,
            health_answers=json.dumps({"none": False, "codes": ["asthma"]}, separators=(",", ":")),
            medical_summary="Inhaler in the kit bag.",
            audit_payload=json.dumps(
                {"signer_name": "KELLER Lea", "signed_at": "2026-12-03T13:05:00+00:00", "email": "lea.keller@example.test"},
                separators=(",", ":"),
            ),
            application=application,
        )
        row.save()
        row.store_signature(_png(), "signature.png")
        row.save()
        return row

    def _auth(self, user, desk=""):
        self.client.force_authenticate(user=user)
        if desk:
            self.client.credentials(HTTP_X_DESK=desk)
        else:
            self.client.credentials()

    def _approve(self, user=None, club=None, row=None):
        self._auth(user or self.admin)
        target = row or self.row
        return self.client.post(f"/api/club-management/onboarding/submissions/{target.id}/approve/?club={club or self.club.id}")

    def test_an_adult_approval_does_not_create_a_family(self):
        from clubmgmt.models import Family

        from members.test_verification import _open_grace

        adult = self._submission()
        before = Family.objects.count()
        _open_grace(self.admin)
        self._auth(self.admin)
        with patch("clubmgmt.enrolment_pdf.write_pdf", return_value=b"%PDF-1.4 adult"):
            response = self.client.post(
                f"/api/club-management/onboarding/submissions/{adult.id}/approve/?club={self.club.id}",
                {"family_name": "Should not exist", "family_id": 999},
                format="json",
            )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertNotIn("family_name", response.data)
        self.assertEqual(Family.objects.count(), before)
        self.assertEqual(self.club.orders.count(), 0)
        adult.refresh_from_db()
        self.assertEqual(adult.status, OnboardingSubmission.Status.APPROVED)
        self.row.refresh_from_db()
        self.assertEqual(self.row.status, OnboardingSubmission.Status.PENDING)

    def test_the_choice_date_is_shown_only_when_a_consent_was_recorded(self):
        from clubs.document_copy import enrolment_labels

        from .enrolment_pdf import _publication_rows

        labels = enrolment_labels("en")
        dated = _publication_rows(
            {
                "publish_social": True,
                "publish_webpage": False,
                "publish_print": True,
                "photo_consent_at": "2026-12-11T09:00:00+00:00",
            },
            labels,
        )
        self.assertEqual(dated[-1], {"label": "Choice date", "value": "11.12.2026"})
        plain = _publication_rows(
            {"publish_social": False, "publish_webpage": True, "publish_print": False},
            labels,
        )
        self.assertEqual([row["label"] for row in plain], ["Social media", "Web page", "Print media"])

    def test_approval_writes_one_pdf_and_masks_the_number(self):
        from django.core import mail

        from licenses.weasyprint_adapter import write_pdf as real_write

        seen = {}

        def capture(html, **kwargs):
            seen["html"] = html
            rendered = real_write(html, **kwargs)
            self.assertTrue(rendered and rendered.startswith(b"%PDF"))
            return rendered

        application = self.row.application
        application["publication"]["photo_consent_at"] = "2026-12-11T09:00:00+00:00"
        self.row.application = application
        self.row.save(update_fields=["application"])
        with patch("clubmgmt.enrolment_pdf.write_pdf", side_effect=capture):
            response = self._approve()
        self.assertEqual(response.status_code, 200, response.data)
        self.row.refresh_from_db()
        self.assertEqual(self.row.status, OnboardingSubmission.Status.APPROVED)
        pdf = self.row.read_pdf()
        self.assertEqual(self.row.pdf_sha256, hashlib.sha256(pdf).hexdigest())
        self.assertEqual(response.data["pdf_sha256"], self.row.pdf_sha256)
        self.assertTrue(pdf.startswith(b"%PDF"))
        html = seen["html"]
        self.assertNotIn(SSN, html)
        self.assertIn("•" * 13, html)
        self.assertIn("KELLER Lea", html)
        self.assertLess(html.index("KELLER"), html.index("Lea"))
        self.assertIn("01.12.1893", html)
        self.assertIn("03.12.2026 14:05", html)
        self.assertNotIn("handed over in person", html)
        self.assertNotIn("Club rules", html)
        self.assertNotIn(">Health<", html)
        self.assertNotIn("Asthma", html)
        self.assertNotIn("Inhaler in the kit bag.", html)
        self.assertNotIn("Health data processing", html)
        self.assertNotIn("Medical certificate", html)
        self.assertIn("Social media", html)
        self.assertIn("Choice date", html)
        self.assertIn("11.12.2026", html)
        self.assertNotIn("may publish photos", html)
        self.assertNotIn("cnpd.public.lu", html)
        self.assertIn("Example Dojang", html)
        self.assertIn("WEBER Anna", html)
        self.assertIn("SCHMIT Marc", html)
        self.assertIn("Primary", html)
        self.assertIn("Membership application", html)
        self.assertEqual(mail.outbox, [])
        audit = json.loads(self.row.audit_payload)
        self.assertEqual(audit["pdf_sha256"], self.row.pdf_sha256)

    def test_a_child_form_lists_both_guardians_and_every_emergency_contact(self):
        child = {
            "last_name": "Keller",
            "first_name": "Max",
            "date_of_birth": "2016-03-02",
            "sex": "M",
            "nationality": "LU",
        }
        row = self._submission(
            kind="child",
            last_name="Keller",
            first_name="Max",
            date_of_birth="2016-03-02",
            guardian={
                "last_name": "Keller",
                "first_name": "Lea",
                "relation": "mother",
                "mobile": "621111111",
                "email": "lea.keller@example.test",
                "also_joining": True,
            },
            guardians=[
                {
                    "last_name": "Keller",
                    "first_name": "Lea",
                    "relation": "mother",
                    "mobile": "621111111",
                    "email": "lea.keller@example.test",
                    "also_joining": True,
                },
                {
                    "last_name": "Keller",
                    "first_name": "Paul",
                    "relation": "father",
                    "mobile": "621444444",
                    "email": "paul.keller@example.test",
                },
            ],
            children=[child],
        )
        html = enrolment_pdf_html(row, child)
        self.assertIn("KELLER Lea", html)
        self.assertIn("KELLER Paul", html)
        self.assertIn("WEBER Anna", html)
        self.assertIn("SCHMIT Marc", html)
        self.assertNotIn(">Health<", html)
        self.assertNotIn("Asthma", html)
        self.assertNotIn("Apte", html)
        self.assertNotIn(SSN, html)
        empty = enrolment_pdf_html(self._submission(emergency_contacts=[]))
        self.assertIn("None given", empty)

    def test_club_rules_stay_off_the_pdf_until_the_club_turns_them_on(self):
        rules_sha = "ab" * 32
        ClubRulesVersion.objects.create(
            club=self.club,
            version=4,
            effective_on=timezone.localdate(),
            sha256=rules_sha,
            is_current=True,
        )
        settings = ClubOnboardingSettings.objects.create(club=self.club)
        self.assertFalse(settings.club_rules_enabled)
        hidden = enrolment_pdf_html(self.row)
        self.assertNotIn("handed over in person", hidden)
        self.assertNotIn("Club rules", hidden)
        self.assertNotIn(rules_sha, hidden)
        self.assertNotIn("Rules check", hidden)
        kept = self._submission(rules_accepted=True)
        historical = enrolment_pdf_html(kept)
        self.assertIn("Accepted online", historical)
        self.assertNotIn(rules_sha, historical)
        settings.club_rules_enabled = True
        settings.save(update_fields=["club_rules_enabled"])
        shown = enrolment_pdf_html(self.row)
        self.assertIn("Club rules", shown)
        self.assertIn("handed over in person", shown)
        self.assertIn(rules_sha, shown)
        self.assertIn("Rules check", shown)

    def test_a_french_choice_on_a_german_club_uses_the_french_title(self):
        self.club.communication_language = "de"
        self.club.save(update_fields=["communication_language"])
        self.row.store_pdf(b"%PDF-stored")
        self.row.save()
        before = self.row.read_pdf()
        stored_name = self.row.pdf_file.name
        application = dict(self.row.application)
        application["communication_language"] = "fr"
        self.row.application = application
        self.row.save(update_fields=["application"])
        html = enrolment_pdf_html(self.row)
        self.assertIn("Fiche d&#x27;adhésion", html)
        self.assertIn('lang="fr"', html)
        self.assertNotIn("Mitgliedsantrag", html)
        self.row.refresh_from_db()
        self.assertEqual(self.row.pdf_file.name, stored_name)
        self.assertEqual(self.row.read_pdf(), before)

    def test_a_french_enrolment_writes_masculin(self):
        self.club.communication_language = "fr"
        self.club.save(update_fields=["communication_language"])
        html = enrolment_pdf_html(self._submission(sex="M"))
        self.assertIn("Masculin", html)
        self.assertNotIn("Homme", html)
        self.assertNotIn("Femme", html)

    def test_missing_key_refuses_approval(self):
        with override_settings(FERNET_KEYS=[]):
            response = self._approve()
        self.assertEqual(response.status_code, 503, response.data)
        self.assertEqual(response.data["detail"], "fernet_missing")
        self.row.refresh_from_db()
        self.assertEqual(self.row.status, OnboardingSubmission.Status.PENDING)
        self.assertEqual(self.row.pdf_sha256, "")
        self.assertFalse(self.row.pdf_file)

    def test_undo_keeps_the_pdf_and_marks_it_withdrawn(self):
        with patch("clubmgmt.enrolment_pdf.write_pdf", return_value=b"%PDF-1.4 enrolment"):
            self.assertEqual(self._approve().status_code, 200)
        self.row.refresh_from_db()
        digest = self.row.pdf_sha256
        name = self.row.pdf_file.name
        withdrawn = self.client.post(
            f"/api/club-management/onboarding/submissions/{self.row.id}/withdraw/?club={self.club.id}"
        )
        self.assertEqual(withdrawn.status_code, 200, withdrawn.data)
        self.row.refresh_from_db()
        self.assertEqual(self.row.status, OnboardingSubmission.Status.WITHDRAWN)
        self.assertEqual(self.row.pdf_sha256, digest)
        self.assertEqual(self.row.pdf_file.name, name)
        self.assertEqual(self.row.read_pdf(), b"%PDF-1.4 enrolment")
        download = self.client.get(f"/api/club-management/onboarding/submissions/{self.row.id}/pdf/?club={self.club.id}")
        self.assertEqual(download.status_code, 200)
        self.assertEqual(download.content, b"%PDF-1.4 enrolment")
        self.assertIn("enrolment.pdf", download["Content-Disposition"])

    def test_download_is_limited_to_this_club(self):
        with patch("clubmgmt.enrolment_pdf.write_pdf", return_value=b"%PDF-1.4 enrolment"):
            self.assertEqual(self._approve().status_code, 200)
        url = f"/api/club-management/onboarding/submissions/{self.row.id}/pdf/?club={self.club.id}"

        self._auth(self.coach)
        self.assertEqual(self.client.get(url).status_code, 200)

        self._auth(self.coach)
        refused = self.client.post(f"/api/club-management/onboarding/submissions/{self.row.id}/approve/?club={self.club.id}")
        self.assertEqual(refused.status_code, 403)

        self._auth(self.other)
        self.assertEqual(self.client.get(url).status_code, 403)
        missing = self.client.get(
            f"/api/club-management/onboarding/submissions/{self.row.id}/pdf/?club={self.elsewhere.id}"
        )
        self.assertEqual(missing.status_code, 404)

        self._auth(self.ltf)
        self.assertEqual(self.client.get(url).status_code, 403)
        self._auth(self.ltf, "ltf_admin")
        self.assertEqual(self.client.get(url).status_code, 403)
        self._auth(self.ltf, f"club_admin:{self.club.id}")
        allowed = self.client.get(url)
        self.assertEqual(allowed.status_code, 200, allowed.content[:80])

        self.client.force_authenticate(user=None)
        self.assertIn(self.client.get(url).status_code, {401, 403})

    def test_the_list_names_this_club_only(self):
        from licenses.fields import MissingFernetKey

        child = self._submission(last_name="Young", first_name="Ada", date_of_birth="2016-04-02")
        self._auth(self.admin)
        waiting = self.client.get(f"/api/club-management/onboarding/submissions/?club={self.club.id}")
        self.assertEqual(waiting.status_code, 200, waiting.data)
        self.assertTrue(waiting.data["can_approve"])
        self.assertEqual([row["id"] for row in waiting.data["pending"]], [self.row.id])
        self.assertEqual(waiting.data["pending"][0]["last_name"], "Keller")
        self.assertEqual(waiting.data["pending"][0]["first_name"], "Lea")
        self.assertNotIn(child.id, [row["id"] for row in waiting.data["pending"]])
        self.assertEqual(waiting.data["enrolments"], [])
        body = json.dumps(waiting.data)
        self.assertNotIn(SSN, body)
        self.assertNotIn("Inhaler", body)

        with patch("clubmgmt.enrolment_pdf.write_pdf", return_value=b"%PDF-1.4 enrolment"):
            self.assertEqual(self._approve().status_code, 200)
        listed = self.client.get(f"/api/club-management/onboarding/submissions/?club={self.club.id}")
        self.assertEqual(listed.status_code, 200, listed.data)
        self.assertEqual(listed.data["pending"], [])
        self.assertEqual(len(listed.data["enrolments"]), 1)
        document = listed.data["enrolments"][0]
        self.assertEqual(document["status"], "approved")
        self.assertEqual(document["last_name"], "Keller")
        self.assertEqual(document["enrolled"], timezone.localdate().isoformat())
        self.assertEqual(document["approved"], timezone.localdate().isoformat())
        self.assertNotIn("pdf_sha256", document)
        self.assertNotIn(SSN, json.dumps(listed.data))

        self._auth(self.coach)
        coach = self.client.get(f"/api/club-management/onboarding/submissions/?club={self.club.id}")
        self.assertEqual(coach.status_code, 200, coach.data)
        self.assertFalse(coach.data["can_approve"])
        self.assertEqual(coach.data["pending"], [])
        self.assertEqual(coach.data["enrolments"][0]["id"], self.row.id)

        self._auth(self.other)
        self.assertEqual(
            self.client.get(f"/api/club-management/onboarding/submissions/?club={self.club.id}").status_code,
            403,
        )
        elsewhere = self.client.get(f"/api/club-management/onboarding/submissions/?club={self.elsewhere.id}")
        self.assertEqual(elsewhere.status_code, 200, elsewhere.data)
        self.assertEqual(elsewhere.data["enrolments"], [])
        self.assertEqual(elsewhere.data["pending"], [])

        self._auth(self.ltf)
        self.assertEqual(
            self.client.get(f"/api/club-management/onboarding/submissions/?club={self.club.id}").status_code,
            403,
        )
        self._auth(self.ltf, f"club_admin:{self.club.id}")
        acting = self.client.get(f"/api/club-management/onboarding/submissions/?club={self.club.id}")
        self.assertEqual(acting.status_code, 200, acting.data)
        self.assertTrue(acting.data["can_approve"])
        self.assertEqual(acting.data["enrolments"][0]["status"], "approved")

        self._auth(self.admin)
        self.assertEqual(
            self.client.post(
                f"/api/club-management/onboarding/submissions/{self.row.id}/withdraw/?club={self.club.id}"
            ).status_code,
            200,
        )
        withdrawn = self.client.get(f"/api/club-management/onboarding/submissions/?club={self.club.id}")
        self.assertEqual(withdrawn.data["enrolments"][0]["status"], "withdrawn")

        self._auth(self.admin)
        with patch("clubmgmt.onboarding_views.list_enrolment_documents", side_effect=MissingFernetKey()):
            missing = self.client.get(f"/api/club-management/onboarding/submissions/?club={self.club.id}")
        self.assertEqual(missing.status_code, 503)
        self.assertEqual(missing.data["detail"], "fernet_missing")
