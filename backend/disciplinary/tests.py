"""Disciplinary models, desk access, conflict exclusion, and encrypted files. Fake names only."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from allauth.account.models import EmailAddress
from allauth.mfa.recovery_codes.internal.auth import RecoveryCodes
from allauth.mfa.totp.internal.auth import TOTP, format_hotp_value, hotp_value, yield_hotp_counters_from_time
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient, APITestCase

from accounts.models import DeskGrant, User
from clubmgmt.models import Committee, CommitteeMandate
from clubs.models import Club
from licenses.fields import decrypt_bytes
from members.models import Member

from .models import (
    DisciplinaryCase,
    DisciplinaryDocument,
    DisciplinaryParty,
    DisciplinaryRegulationVersion,
    DisciplinarySettings,
)

PDF = b"%PDF-1.4\n% disciplinary regulation fixture\n"
_MFA_SECRET = "JBSWY3DPEHPK3PXP"


def _totp_code(secret: str) -> str:
    counter = next(yield_hotp_counters_from_time())
    return format_hotp_value(hotp_value(secret, counter))


class DisciplinaryTestCase(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="ltf-owner",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
            email="owner@example.test",
        )
        self.finance = User.objects.create_user(
            username="ltf-finance",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
            email="finance@example.test",
        )
        self.club_admin = User.objects.create_user(
            username="club-admin",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
            email="club-admin@example.test",
        )
        self.committee_admin = User.objects.create_user(
            username="committee-admin",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
            email="committee-admin@example.test",
        )
        self.other_admin = User.objects.create_user(
            username="other-admin",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
            email="other-admin@example.test",
        )
        self.coach = User.objects.create_user(
            username="club-coach",
            password="pass12345",
            role=User.Roles.COACH,
            email="coach@example.test",
        )
        self.member_user = User.objects.create_user(
            username="club-member",
            password="pass12345",
            role=User.Roles.MEMBER,
            email="member@example.test",
        )
        self.club = Club.objects.create(name="Example Dojang", created_by=self.owner)
        self.other_club = Club.objects.create(name="Other Dojang", created_by=self.owner)
        self.club.admins.add(self.club_admin, self.committee_admin)
        self.other_club.admins.add(self.other_admin)
        self.club.trainers.add(self.coach)
        self.subject = Member.objects.create(
            club=self.club,
            first_name="Lea",
            last_name="Keller",
            date_of_birth=date(1996, 3, 2),
            user=self.member_user,
        )
        self.other_member = Member.objects.create(
            club=self.other_club,
            first_name="Marc",
            last_name="Weber",
            date_of_birth=date(1994, 5, 8),
        )
        self.committee_member = Member.objects.create(
            club=self.club,
            first_name="Nora",
            last_name="Hoffmann",
            date_of_birth=date(1988, 1, 12),
            user=self.committee_admin,
        )
        committee = Committee.objects.create(
            scope=Committee.Scope.CLUB,
            club=self.club,
            name="Example committee",
        )
        CommitteeMandate.objects.create(
            committee=committee,
            role=CommitteeMandate.Role.COMMITTEE_MEMBER,
            member=self.committee_member,
            started_on=date(2026, 1, 1),
        )
        self.case = DisciplinaryCase.objects.create(
            subject_member=self.subject,
            subject_club=self.club,
            opened_by=self.owner,
            summary="Missed the bow at the Example Open.",
            proposed_sanction=DisciplinaryCase.ProposedSanction.SUSPENSION,
            status=DisciplinaryCase.Status.DEFENSE_OPEN,
        )
        DisciplinaryParty.objects.create(
            case=self.case,
            role=DisciplinaryParty.Role.SUBJECT,
            member=self.subject,
            user=self.member_user,
        )
        self.other_case = DisciplinaryCase.objects.create(
            subject_member=self.other_member,
            subject_club=self.other_club,
            opened_by=self.owner,
            summary="Late arrival at the Other Open.",
            status=DisciplinaryCase.Status.DEFENSE_OPEN,
        )

    def _auth(self, user, desk: str) -> None:
        token, _created = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}", HTTP_X_DESK=desk)

    def _ids(self, response) -> list[int]:
        return [row["id"] for row in response.data]


class DisciplinarySettingsTests(DisciplinaryTestCase):
    def test_settings_load_creates_the_singleton_with_defaults(self):
        first = DisciplinarySettings.load()
        second = DisciplinarySettings.load()
        self.assertEqual(first.pk, 1)
        self.assertEqual(second.pk, 1)
        self.assertEqual(DisciplinarySettings.objects.count(), 1)
        self.assertEqual(first.defense_days, 14)
        self.assertEqual(first.revocation_ban_days, 90)
        self.assertEqual(first.appeal_days, 14)
        self.assertIsNone(first.current_regulation_id)

    def test_ltf_admin_can_read_and_save_settings(self):
        self._auth(self.owner, "ltf_admin")
        listed = self.client.get("/api/disciplinary/settings/")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.data["defense_days"], 14)
        self.assertEqual(listed.data["revocation_ban_days"], 90)
        saved = self.client.patch(
            "/api/disciplinary/settings/",
            {"defense_days": 21, "revocation_ban_days": 60, "appeal_days": 10},
            format="json",
        )
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved.data["defense_days"], 21)
        self.assertEqual(DisciplinarySettings.load().revocation_ban_days, 60)


class DisciplinaryPermissionTests(DisciplinaryTestCase):
    def test_ltf_admin_sees_cases_except_their_own(self):
        own_member = Member.objects.create(
            club=self.club,
            first_name="Admin",
            last_name="Subject",
            date_of_birth=date(1980, 2, 2),
            user=self.owner,
        )
        own_case = DisciplinaryCase.objects.create(
            subject_member=own_member,
            subject_club=self.club,
            opened_by=self.finance,
            status=DisciplinaryCase.Status.DEFENSE_OPEN,
        )
        self._auth(self.owner, "ltf_admin")
        listed = self.client.get("/api/disciplinary/cases/")
        self.assertEqual(listed.status_code, 200)
        ids = self._ids(listed)
        self.assertIn(self.case.id, ids)
        self.assertIn(self.other_case.id, ids)
        self.assertNotIn(own_case.id, ids)
        hidden = self.client.get(f"/api/disciplinary/cases/{own_case.id}/")
        self.assertEqual(hidden.status_code, 404)
        visible = self.client.get(f"/api/disciplinary/cases/{self.case.id}/")
        self.assertEqual(visible.status_code, 200)
        self.assertEqual(visible.data["subject_name"], "KELLER Lea")

    def test_disciplinary_desk_grant_can_list_cases(self):
        reviewer = User.objects.create_user(
            username="disc-reviewer",
            password="pass12345",
            role=User.Roles.MEMBER,
            email="reviewer@example.test",
        )
        EmailAddress.objects.create(user=reviewer, email=reviewer.email, verified=True, primary=True)
        TOTP.activate(reviewer, _MFA_SECRET)
        RecoveryCodes.activate(reviewer)
        DeskGrant.objects.create(
            user=reviewer,
            desk=DeskGrant.Desk.DISCIPLINARY,
            level=DeskGrant.Level.FULL,
            source=DeskGrant.Source.MANUAL,
            valid_from=timezone.localdate(),
            valid_until=None,
            reason="Disciplinary committee",
        )
        client = APIClient()
        started = client.post(
            "/api/auth/login/",
            {"username": reviewer.username, "password": "pass12345"},
            format="json",
        )
        self.assertEqual(started.status_code, 200)
        confirmed = client.post(
            "/api/auth/mfa/confirm/",
            {"token": started.data["token"], "code": _totp_code(_MFA_SECRET)},
            format="json",
        )
        self.assertEqual(confirmed.status_code, 200, confirmed.data)
        client.cookies.clear()
        client.credentials(
            HTTP_AUTHORIZATION=f"Token {confirmed.data['token']}",
            HTTP_X_DESK="disciplinary",
        )
        listed = client.get("/api/disciplinary/cases/")
        self.assertEqual(listed.status_code, 200, listed.data)
        self.assertIn(self.case.id, self._ids(listed))

    def test_subject_is_excluded_from_their_own_case(self):
        own_case = DisciplinaryCase.objects.create(
            subject_member=self.committee_member,
            subject_club=self.club,
            opened_by=self.owner,
            status=DisciplinaryCase.Status.DEFENSE_OPEN,
        )
        DisciplinaryParty.objects.create(
            case=own_case,
            role=DisciplinaryParty.Role.SUBJECT,
            member=self.committee_member,
            user=self.committee_admin,
        )
        self._auth(self.committee_admin, f"club_admin:{self.club.id}")
        listed = self.client.get("/api/disciplinary/cases/")
        self.assertEqual(listed.status_code, 200)
        ids = self._ids(listed)
        self.assertIn(self.case.id, ids)
        self.assertNotIn(own_case.id, ids)
        hidden = self.client.get(f"/api/disciplinary/cases/{own_case.id}/")
        self.assertEqual(hidden.status_code, 404)

    def test_regular_club_admin_cannot_list_cases(self):
        self._auth(self.club_admin, f"club_admin:{self.club.id}")
        listed = self.client.get("/api/disciplinary/cases/")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.data, [])
        detail = self.client.get(f"/api/disciplinary/cases/{self.case.id}/")
        self.assertEqual(detail.status_code, 404)

    def test_club_committee_admin_sees_own_club_cases_only(self):
        self._auth(self.committee_admin, f"club_admin:{self.club.id}")
        listed = self.client.get("/api/disciplinary/cases/")
        self.assertEqual(listed.status_code, 200)
        ids = self._ids(listed)
        self.assertIn(self.case.id, ids)
        self.assertNotIn(self.other_case.id, ids)
        detail = self.client.get(f"/api/disciplinary/cases/{self.case.id}/")
        self.assertEqual(detail.status_code, 200)
        other = self.client.get(f"/api/disciplinary/cases/{self.other_case.id}/")
        self.assertEqual(other.status_code, 404)

    def test_club_committee_admin_does_not_see_a_draft(self):
        draft = DisciplinaryCase.objects.create(
            subject_member=self.subject,
            subject_club=self.club,
            opened_by=self.owner,
            summary="Draft facts stay with LTF.",
            status=DisciplinaryCase.Status.DRAFT,
        )
        self._auth(self.committee_admin, f"club_admin:{self.club.id}")
        listed = self.client.get("/api/disciplinary/cases/")
        self.assertEqual(listed.status_code, 200)
        self.assertNotIn(draft.id, self._ids(listed))
        hidden = self.client.get(f"/api/disciplinary/cases/{draft.id}/")
        self.assertEqual(hidden.status_code, 404)

    def test_club_access_is_true_only_for_a_committee_club_admin(self):
        self._auth(self.committee_admin, f"club_admin:{self.club.id}")
        allowed = self.client.get("/api/disciplinary/club-access/")
        self.assertEqual(allowed.status_code, 200)
        self.assertTrue(allowed.data["can_read_cases"])
        self._auth(self.club_admin, f"club_admin:{self.club.id}")
        refused = self.client.get("/api/disciplinary/club-access/")
        self.assertEqual(refused.status_code, 200)
        self.assertFalse(refused.data["can_read_cases"])
        self._auth(self.other_admin, f"club_admin:{self.other_club.id}")
        other = self.client.get("/api/disciplinary/club-access/")
        self.assertEqual(other.status_code, 200)
        self.assertFalse(other.data["can_read_cases"])

    def test_other_desks_cannot_open_settings_or_cases(self):
        for user, desk in (
            (self.finance, "ltf_finance"),
            (self.coach, f"coach:{self.club.id}"),
            (self.member_user, "member"),
        ):
            self._auth(user, desk)
            settings = self.client.get("/api/disciplinary/settings/")
            self.assertEqual(settings.status_code, 403, desk)
            listed = self.client.get("/api/disciplinary/cases/")
            self.assertEqual(listed.status_code, 200, desk)
            self.assertEqual(listed.data, [], desk)


class DisciplinaryStorageTests(DisciplinaryTestCase):
    def test_case_document_bytes_are_encrypted_at_rest(self):
        document = DisciplinaryDocument(
            case=self.case,
            kind=DisciplinaryDocument.Kind.EVIDENCE,
            uploaded_by=self.owner,
        )
        plain = b"%PDF-1.4 evidence"
        document.store_bytes(plain, "evidence.pdf")
        document.save()
        document.file.open("rb")
        stored = document.file.read()
        document.file.close()
        self.assertNotEqual(stored, plain)
        self.assertEqual(decrypt_bytes(stored), plain)
        self.assertEqual(document.read_bytes(), plain)
        self.assertFalse(str(document.file.url).startswith("http") and "evidence" in document.file.name)

    def test_regulation_upload_switches_the_current_version(self):
        self._auth(self.owner, "ltf_admin")
        first = self.client.post(
            "/api/disciplinary/regulation-versions/",
            {
                "effective_on": "2026-01-01",
                "file": SimpleUploadedFile("rules-v1.pdf", PDF, content_type="application/pdf"),
            },
            format="multipart",
        )
        self.assertEqual(first.status_code, 201, first.data)
        second = self.client.post(
            "/api/disciplinary/regulation-versions/",
            {
                "effective_on": "2026-06-01",
                "file": SimpleUploadedFile("rules-v2.pdf", PDF + b"v2", content_type="application/pdf"),
            },
            format="multipart",
        )
        self.assertEqual(second.status_code, 201, second.data)
        v1 = DisciplinaryRegulationVersion.objects.get(pk=first.data["id"])
        v2 = DisciplinaryRegulationVersion.objects.get(pk=second.data["id"])
        self.assertFalse(v1.is_current)
        self.assertTrue(v2.is_current)
        self.assertEqual(DisciplinarySettings.load().current_regulation_id, v2.id)
        v1.file.open("rb")
        stored = v1.file.read()
        v1.file.close()
        self.assertNotEqual(stored, PDF)
        self.assertEqual(v1.read_pdf(), PDF)
        marked = self.client.post(f"/api/disciplinary/regulation-versions/{v1.id}/current/")
        self.assertEqual(marked.status_code, 200)
        v1.refresh_from_db()
        v2.refresh_from_db()
        self.assertTrue(v1.is_current)
        self.assertFalse(v2.is_current)
        download = self.client.get(f"/api/disciplinary/regulation-versions/{v1.id}/file/")
        self.assertEqual(download.status_code, 200)
        self.assertEqual(download.content, PDF)
        self.assertNotIn("/media/", download.get("Content-Disposition", ""))


class DisciplinaryI18nTests(DisciplinaryTestCase):
    KEYS = (
        "ltfSettingsDisciplinaryTab",
        "disciplinaryDefenseDaysLabel",
        "disciplinaryBanDaysLabel",
        "disciplinaryAppealDaysLabel",
        "disciplinaryRegulationTitle",
        "disciplinaryChooseFile",
        "disciplinaryReplaceFile",
        "disciplinaryRemoveFile",
    )

    def test_disciplinary_settings_keys_exist_in_four_languages(self):
        here = Path(__file__).resolve()
        roots = [
            here.parents[2] / "frontend" / "src" / "messages",
            here.parents[1] / "i18n_frontend",
            Path("/app/i18n_frontend"),
        ]
        root = next((path for path in roots if (path / "en.json").exists()), None)
        self.assertIsNotNone(root, "Frontend message catalogs are missing.")
        for locale in ("en", "fr", "de", "lb"):
            catalog = json.loads((root / f"{locale}.json").read_text())
            for key in self.KEYS:
                self.assertIn(key, catalog["LtfAdmin"], f"{locale} {key}")
                self.assertTrue(str(catalog["LtfAdmin"][key]).strip(), f"{locale} {key}")
        english = json.loads((root / "en.json").read_text())["LtfAdmin"]
        self.assertIn("license", english["ltfFeatureClubPrint"].lower())
        self.assertNotIn("licence", english["disciplinaryDefenseDaysHint"].lower())
