"""Case workflow, guardian routing, defense, appeal, and permission checks. Fake names only."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework.authtoken.models import Token

from clubmgmt.models import MemberContact, Person, PersonEmail
from licenses.models import License, LicenseType
from members.models import AdminNotice, Member

from .models import DisciplinaryCase, DisciplinaryDocument, DisciplinarySettings
from .tests import DisciplinaryTestCase
from .workflow import close_due_defenses, hash_token

PDF = b"%PDF-1.4\n% disciplinary fixture\n"


class DisciplinaryWorkflowTests(DisciplinaryTestCase):
    def setUp(self):
        super().setUp()
        self.subject.email = "lea.keller@example.test"
        self.subject.save(update_fields=["email"])
        license_type = LicenseType.objects.create(name="Annual", code="annual")
        self.license = License.objects.create(
            member=self.subject,
            club=self.club,
            license_type=license_type,
            year=timezone.localdate().year,
            start_date=date(timezone.localdate().year, 1, 1),
            end_date=date(timezone.localdate().year, 12, 31),
            status=License.Status.ACTIVE,
        )
        self.case.license = self.license
        self.case.status = DisciplinaryCase.Status.DRAFT
        self.case.summary = "Missed the bow at the Example Open."
        self.case.save()

    def _create_draft(self, member=None, **extra):
        self._auth(self.owner, "ltf_admin")
        payload = {
            "subject_member": (member or self.subject).id,
            "summary": "Missed the bow at the Example Open.",
            "proposed_sanction": "suspension",
            "suspend_immediately": True,
            "auto_suspend_after_defense": False,
            "defense_days": 14,
            "revocation_ban_days": 90,
            "appeal_days": 14,
        }
        payload.update(extra)
        created = self.client.post("/api/disciplinary/cases/", payload, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        return created.data

    def test_draft_defaults_come_from_settings_and_license_stays_active(self):
        DisciplinarySettings.load()
        row = self._create_draft()
        self.assertEqual(row["status"], "draft")
        self.assertEqual(row["defense_days"], 14)
        self.assertEqual(row["revocation_ban_days"], 90)
        self.license.refresh_from_db()
        self.assertEqual(self.license.status, License.Status.ACTIVE)

    def test_notice_opens_defense_and_stores_encrypted_documents(self):
        row = self._create_draft()
        with patch("disciplinary.mail.send_resend_email", return_value=(True, "")) as mailed:
            sent = self.client.post(f"/api/disciplinary/cases/{row['id']}/notify/")
        self.assertEqual(sent.status_code, 200, sent.data)
        self.assertEqual(sent.data["status"], "defense_open")
        self.assertEqual(sent.data["defense_due_on"], (timezone.localdate() + timedelta(days=14)).isoformat())
        self.assertTrue(any(document["kind"] == "notice" for document in sent.data["documents"]))
        document = DisciplinaryDocument.objects.get(case_id=row["id"], kind="notice")
        document.file.open("rb")
        stored = document.file.read()
        document.file.close()
        self.assertNotEqual(stored, document.read_bytes())
        subject_mail = next(call for call in mailed.call_args_list if call.args[0] == "lea.keller@example.test")
        html = subject_mail.args[2]
        self.assertLess(html.index('id="lb"'), html.index('id="en"'))
        self.assertLess(html.index('id="en"'), html.index('id="de"'))
        self.assertLess(html.index('id="de"'), html.index('id="fr"'))
        due = (timezone.localdate() + timedelta(days=14)).strftime("%d.%m.%Y")
        self.assertIn(due, html)
        self.license.refresh_from_db()
        self.assertEqual(self.license.status, License.Status.SUSPENDED)
        self.assertTrue(
            AdminNotice.objects.filter(
                disciplinary_case_id=row["id"],
                kind=AdminNotice.Kind.DISCIPLINARY_CLUB,
            ).exists()
        )

    def test_minor_notice_goes_to_guardians_only(self):
        from accounts.models import User

        child_user = User.objects.create_user(
            username="minor-keller",
            password="pass12345",
            role=User.Roles.MEMBER,
            email="noa.login@example.test",
        )
        child_user.minor_account = True
        child_user.guardian_notice_email = "guardian.notice@example.test"
        child_user.save(update_fields=["minor_account", "guardian_notice_email"])
        child = Member.objects.create(
            club=self.club,
            first_name="Noa",
            last_name="Keller",
            email="noa.keller@example.test",
            date_of_birth=date(2016, 3, 2),
            user=child_user,
        )
        person = Person.objects.create(club=self.club, first_name="Lea", last_name="Keller")
        PersonEmail.objects.create(person=person, email="lea.keller@example.test")
        MemberContact.objects.create(member=child, person=person, relation="mother")
        row = self._create_draft(member=child)
        with patch("disciplinary.mail.send_resend_email", return_value=(True, "")) as mailed:
            sent = self.client.post(f"/api/disciplinary/cases/{row['id']}/notify/")
        self.assertEqual(sent.status_code, 200, sent.data)
        addresses = [call.args[0] for call in mailed.call_args_list]
        self.assertIn("lea.keller@example.test", addresses)
        self.assertIn("guardian.notice@example.test", addresses)
        self.assertNotIn("noa.keller@example.test", addresses)
        self._auth(child_user, "member")
        mine = self.client.get("/api/disciplinary/my-cases/")
        self.assertIn(mine.status_code, (200, 403))
        if mine.status_code == 200:
            self.assertEqual(mine.data, [])

    def test_no_guardian_email_keeps_the_case_notified(self):
        child = Member.objects.create(
            club=self.club,
            first_name="Bea",
            last_name="Keller",
            email="bea.keller@example.test",
            date_of_birth=date(2016, 5, 8),
        )
        row = self._create_draft(member=child)
        with patch("disciplinary.mail.send_resend_email", return_value=(True, "")) as mailed:
            sent = self.client.post(f"/api/disciplinary/cases/{row['id']}/notify/")
        self.assertEqual(sent.status_code, 200, sent.data)
        self.assertEqual(sent.data["status"], "notified")
        self.assertTrue(sent.data["guardian_email_missing"])
        child_mails = [call.args[0] for call in mailed.call_args_list if call.args[0] == "bea.keller@example.test"]
        self.assertEqual(child_mails, [])
        recorded = self.client.post(
            f"/api/disciplinary/cases/{row['id']}/defense/",
            {"text": "Paper defense handed in at the office."},
            format="json",
        )
        self.assertEqual(recorded.status_code, 200, recorded.data)
        self.assertTrue(recorded.data["defense"]["recorded_by_ltf"])

    def test_one_replacement_is_allowed_until_the_luxembourg_deadline(self):
        row = self._create_draft()
        with patch("disciplinary.mail.send_resend_email", return_value=(True, "")):
            self.client.post(f"/api/disciplinary/cases/{row['id']}/notify/")
        self._auth(self.member_user, "member")
        first = self.client.post(
            f"/api/disciplinary/my-cases/{row['id']}/defense/",
            {"text": "I was late because the hall was locked."},
            format="json",
        )
        self.assertEqual(first.status_code, 200, first.data)
        second = self.client.post(
            f"/api/disciplinary/my-cases/{row['id']}/defense/",
            {"text": "Updated defense: the hall opened late."},
            format="json",
        )
        self.assertEqual(second.status_code, 200, second.data)
        third = self.client.post(
            f"/api/disciplinary/my-cases/{row['id']}/defense/",
            {"text": "A third version is not allowed."},
            format="json",
        )
        self.assertEqual(third.status_code, 400)
        case = DisciplinaryCase.objects.get(pk=row["id"])
        case.defense_due_on = timezone.localdate() - timedelta(days=1)
        case.save(update_fields=["defense_due_on"])
        closed = close_due_defenses()
        self.assertGreaterEqual(closed, 1)
        case.refresh_from_db()
        self.assertEqual(case.status, DisciplinaryCase.Status.DEFENSE_CLOSED)
        late = self.client.post(
            f"/api/disciplinary/my-cases/{row['id']}/defense/",
            {"text": "Too late."},
            format="json",
        )
        self.assertEqual(late.status_code, 400)

    def test_deadline_day_still_accepts_a_defense(self):
        row = self._create_draft()
        with patch("disciplinary.mail.send_resend_email", return_value=(True, "")):
            self.client.post(f"/api/disciplinary/cases/{row['id']}/notify/")
        case = DisciplinaryCase.objects.get(pk=row["id"])
        case.defense_due_on = timezone.localdate()
        case.save(update_fields=["defense_due_on"])
        self.assertEqual(close_due_defenses(), 0)
        self._auth(self.member_user, "member")
        submitted = self.client.post(
            f"/api/disciplinary/my-cases/{row['id']}/defense/",
            {"text": "Submitted on the deadline day."},
            format="json",
        )
        self.assertEqual(submitted.status_code, 200, submitted.data)

    def test_decision_appeal_window_and_revocation_changes_the_license(self):
        row = self._create_draft()
        with patch("disciplinary.mail.send_resend_email", return_value=(True, "")):
            self.client.post(f"/api/disciplinary/cases/{row['id']}/notify/")
        case = DisciplinaryCase.objects.get(pk=row["id"])
        case.defense_due_on = timezone.localdate() - timedelta(days=1)
        case.save(update_fields=["defense_due_on"])
        close_due_defenses()
        decided = self.client.post(
            f"/api/disciplinary/cases/{row['id']}/decision/",
            {
                "decision": "revocation",
                "decision_reason": "Repeated refusal to follow the referee.",
            },
            format="json",
        )
        self.assertEqual(decided.status_code, 200, decided.data)
        self.assertEqual(decided.data["status"], "decided")
        self.assertEqual(
            decided.data["revocation_ban_until"],
            (timezone.localdate() + timedelta(days=90)).isoformat(),
        )
        self.license.refresh_from_db()
        self.assertEqual(self.license.status, License.Status.REVOKED)
        self._auth(self.member_user, "member")
        appeal = self.client.post(
            f"/api/disciplinary/my-cases/{row['id']}/appeal/",
            {"text": "I ask the committee to look at the video."},
            format="json",
        )
        self.assertEqual(appeal.status_code, 200, appeal.data)
        self.assertEqual(appeal.data["status"], "appeal_open")
        case.refresh_from_db()
        case.appeal_due_on = timezone.localdate() - timedelta(days=1)
        case.status = DisciplinaryCase.Status.DECIDED
        case.save(update_fields=["appeal_due_on", "status"])
        late = self.client.post(
            f"/api/disciplinary/my-cases/{row['id']}/appeal/",
            {"text": "Too late to appeal."},
            format="json",
        )
        self.assertEqual(late.status_code, 400)

    def test_subject_and_other_desks_cannot_use_reviewer_endpoints(self):
        row = self._create_draft()
        with patch("disciplinary.mail.send_resend_email", return_value=(True, "")):
            self.client.post(f"/api/disciplinary/cases/{row['id']}/notify/")
        document = DisciplinaryDocument.objects.filter(case_id=row["id"], kind="notice").first()
        self._auth(self.member_user, "member")
        hidden = self.client.get(f"/api/disciplinary/cases/{row['id']}/")
        self.assertEqual(hidden.status_code, 404)
        decide = self.client.post(
            f"/api/disciplinary/cases/{row['id']}/decision/",
            {"decision": "no_sanction", "decision_reason": "No."},
            format="json",
        )
        self.assertIn(decide.status_code, (403, 404))
        download = self.client.get(f"/api/disciplinary/cases/{row['id']}/documents/{document.id}/file/")
        self.assertEqual(download.status_code, 404)
        own = self.client.get(f"/api/disciplinary/my-cases/{row['id']}/")
        self.assertEqual(own.status_code, 200)
        own_file = self.client.get(f"/api/disciplinary/my-cases/{row['id']}/documents/{document.id}/file/")
        self.assertEqual(own_file.status_code, 200)
        self._auth(self.club_admin, f"club_admin:{self.club.id}")
        club_detail = self.client.get(f"/api/disciplinary/cases/{row['id']}/")
        self.assertEqual(club_detail.status_code, 404)
        club_file = self.client.get(f"/api/disciplinary/cases/{row['id']}/documents/{document.id}/file/")
        self.assertEqual(club_file.status_code, 404)
        self._auth(self.committee_admin, f"club_admin:{self.club.id}")
        committee = self.client.get(f"/api/disciplinary/cases/{row['id']}/")
        self.assertEqual(committee.status_code, 200)
        self.assertEqual(committee.data["summary"], "Missed the bow at the Example Open.")
        committee_file = self.client.get(f"/api/disciplinary/cases/{row['id']}/documents/{document.id}/file/")
        self.assertEqual(committee_file.status_code, 200)
        self.assertTrue(committee_file.content)
        committee_write = self.client.post(f"/api/disciplinary/cases/{row['id']}/notify/")
        self.assertEqual(committee_write.status_code, 403)
        committee_decide = self.client.post(
            f"/api/disciplinary/cases/{row['id']}/decision/",
            {"decision": "no_sanction", "decision_reason": "No."},
            format="json",
        )
        self.assertEqual(committee_decide.status_code, 403)
        committee_edit = self.client.patch(
            f"/api/disciplinary/cases/{row['id']}/",
            {"summary": "Changed."},
            format="json",
        )
        self.assertEqual(committee_edit.status_code, 403)
        self._auth(self.other_admin, f"club_admin:{self.other_club.id}")
        other_file = self.client.get(f"/api/disciplinary/cases/{row['id']}/documents/{document.id}/file/")
        self.assertEqual(other_file.status_code, 404)
        self._auth(self.finance, "ltf_finance")
        finance = self.client.get(f"/api/disciplinary/cases/{row['id']}/")
        self.assertEqual(finance.status_code, 404)

    def test_token_page_can_submit_a_guardian_defense(self):
        child = Member.objects.create(
            club=self.club,
            first_name="Noa",
            last_name="Keller",
            date_of_birth=date(2016, 3, 2),
        )
        person = Person.objects.create(club=self.club, first_name="Lea", last_name="Keller")
        PersonEmail.objects.create(person=person, email="lea.keller@example.test")
        MemberContact.objects.create(member=child, person=person, relation="guardian")
        row = self._create_draft(member=child)
        captured = {}

        def capture(address, subject, html, text, attachments=None):
            if "/disciplinary/respond/" in html:
                captured["html"] = html
            return True, ""

        with patch("disciplinary.mail.send_resend_email", side_effect=capture):
            self.client.post(f"/api/disciplinary/cases/{row['id']}/notify/")
        case = DisciplinaryCase.objects.get(pk=row["id"])
        token = None
        html = captured.get("html") or ""
        marker = "/disciplinary/respond/"
        if marker in html:
            token = html.split(marker, 1)[1].split('"', 1)[0].split("<", 1)[0].split("?", 1)[0]
        self.assertTrue(token)
        self.assertEqual(case.response_token_hash, hash_token(token))
        self.client.credentials()
        opened = self.client.get(f"/api/disciplinary/respond/{token}/")
        self.assertEqual(opened.status_code, 200, opened.data)
        submitted = self.client.post(
            f"/api/disciplinary/respond/{token}/defense/",
            {"text": "The guardian answers for the child."},
            format="json",
        )
        self.assertEqual(submitted.status_code, 200, submitted.data)
        self.assertTrue(submitted.data["defense"]["on_behalf_of_minor"])

    def test_early_lift_needs_a_reason_and_restores_the_license(self):
        row = self._create_draft()
        with patch("disciplinary.mail.send_resend_email", return_value=(True, "")):
            self.client.post(f"/api/disciplinary/cases/{row['id']}/notify/")
        case = DisciplinaryCase.objects.get(pk=row["id"])
        case.status = DisciplinaryCase.Status.DEFENSE_CLOSED
        case.save(update_fields=["status"])
        decided = self.client.post(
            f"/api/disciplinary/cases/{row['id']}/decision/",
            {
                "decision": "suspension",
                "decision_reason": "Unsafe kick.",
                "suspension_starts_on": f"{timezone.localdate().year}-01-01",
                "suspension_ends_on": f"{timezone.localdate().year}-12-31",
            },
            format="json",
        )
        self.assertEqual(decided.status_code, 200, decided.data)
        missing = self.client.post(f"/api/disciplinary/cases/{row['id']}/lift/", {}, format="json")
        self.assertEqual(missing.status_code, 400)
        lifted = self.client.post(
            f"/api/disciplinary/cases/{row['id']}/lift/",
            {"lift_reason": "Medical clearance received."},
            format="json",
        )
        self.assertEqual(lifted.status_code, 200, lifted.data)
        self.assertTrue(lifted.data["lifted_at"])
        self.license.refresh_from_db()
        self.assertEqual(self.license.status, License.Status.ACTIVE)

    def test_regulation_version_is_snapshotted_on_the_case(self):
        self._auth(self.owner, "ltf_admin")
        uploaded = self.client.post(
            "/api/disciplinary/regulation-versions/",
            {
                "effective_on": "2026-01-01",
                "file": SimpleUploadedFile("rules.pdf", PDF, content_type="application/pdf"),
            },
            format="multipart",
        )
        self.assertEqual(uploaded.status_code, 201, uploaded.data)
        row = self._create_draft()
        with patch("disciplinary.mail.send_resend_email", return_value=(True, "")) as mailed:
            sent = self.client.post(f"/api/disciplinary/cases/{row['id']}/notify/")
        self.assertEqual(sent.data["regulation_version"], uploaded.data["id"])
        self.assertTrue(any(document["kind"] == "regulation_snapshot" for document in sent.data["documents"]))
        subject_mail = next(call for call in mailed.call_args_list if call.args[0] == "lea.keller@example.test")
        self.assertIn("regulation", subject_mail.args[2].lower())

    def test_case_workflow_keys_exist_in_four_languages(self):
        here = Path(__file__).resolve()
        roots = [
            here.parents[2] / "frontend" / "src" / "messages",
            here.parents[1] / "i18n_frontend",
            Path("/app/i18n_frontend"),
        ]
        root = next((path for path in roots if (path / "en.json").exists()), None)
        self.assertIsNotNone(root, "Frontend message catalogs are missing.")
        keys = (
            "casesTitle",
            "openDraft",
            "sendNotice",
            "recordDecision",
            "submitDefense",
            "submitAppeal",
            "guardianEmailMissing",
        )
        for locale in ("en", "fr", "de", "lb"):
            catalog = json.loads((root / f"{locale}.json").read_text())
            for key in keys:
                self.assertIn(key, catalog["Disciplinary"], f"{locale} {key}")
                self.assertTrue(str(catalog["Disciplinary"][key]).strip(), f"{locale} {key}")
        english = json.loads((root / "en.json").read_text())["Disciplinary"]
        self.assertIn("license", english["licenseUnchanged"].lower())
        self.assertNotIn("licence", english["licenseUnchanged"].lower())
        for key in english:
            for locale in ("fr", "de", "lb"):
                other = json.loads((root / f"{locale}.json").read_text())["Disciplinary"]
                self.assertIn(key, other, f"{locale} {key}")
                self.assertTrue(str(other[key]).strip(), f"{locale} {key}")
        french = json.loads((root / "fr.json").read_text())["Disciplinary"]
        self.assertIn("licence", french["licenseUnchanged"].lower())
        self.assertNotIn("license", french["clubAccessDenied"].lower())
        catalogs = {locale: json.loads((root / f"{locale}.json").read_text()) for locale in ("en", "fr", "de", "lb")}
        for locale, catalog in catalogs.items():
            self.assertTrue(str(catalog["Common"]["investigationBadge"]).strip(), locale)
            self.assertTrue(str(catalog["Common"]["investigationNote"]).strip(), locale)
            self.assertTrue(str(catalog["VerifyLicense"]["status_not_valid"]).strip(), locale)
            self.assertTrue(str(catalog["Disciplinary"]["clubAccessDenied"]).strip(), locale)
            self.assertTrue(str(catalog["Disciplinary"]["appealDays"]).strip(), locale)
            self.assertTrue(str(catalog["ClubAdmin"]["statusSuspended"]).strip(), locale)
        self.assertEqual(catalogs["en"]["Common"]["investigationBadge"], "Investigation")
        self.assertEqual(catalogs["en"]["Common"]["investigationNote"], "Competing prohibited")
        self.assertIn("license", catalogs["en"]["VerifyLicense"]["title"].lower())
        self.assertIn("licence", catalogs["fr"]["VerifyLicense"]["title"].lower())
