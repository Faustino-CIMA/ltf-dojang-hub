"""Commit-time member lookup for club data import.

A licence, a grade, or a household row names a member by LTF license ID,
WT license ID, or a reference created in the same file. The commit must
attach that row to this club's member, and must not attach it to another
club's member or to two conflicting IDs.
"""

import json

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import User
from clubmgmt.models import MemberEmail
from clubs.models import Club
from licenses.models import License, LicenseType
from members.club_data_import import parse_upload, review_upload
from members.club_data_import_commit import _find_member, apply_decisions
from members.club_data_import_household import _member
from members.models import ClubDataImportBatch, ClubDataImportUpload, GradePromotionHistory, Member
from members.test_verification import _open_grace
from modules.codes import build_payload, sign_payload
from modules.entitlements import install_id_str, redeem_product_code, set_club_assignment
from modules.registry import CLUB_MANAGEMENT_MODULE_ID


def _json_file(body: dict) -> SimpleUploadedFile:
    return SimpleUploadedFile("club.json", json.dumps(body).encode(), content_type="application/json")


def _csv_file(name: str, body: str) -> SimpleUploadedFile:
    return SimpleUploadedFile(name, body.encode(), content_type="text/csv")


@override_settings(CELERY_TASK_ALWAYS_EAGER=True, CELERY_TASK_EAGER_PROPAGATES=True)
class ClubDataImportCommitLookupTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(
            username="commit-lookup-admin", password="pass12345", role=User.Roles.CLUB_ADMIN
        )
        _open_grace(self.admin)
        self.club = Club.objects.create(name="Example Club", city="Luxembourg", created_by=self.admin)
        self.club.admins.add(self.admin)
        self.other = Club.objects.create(name="Other Club", city="Luxembourg", created_by=self.admin)
        self.member = Member.objects.create(
            club=self.club,
            first_name="Ada",
            last_name="EXAMPLE",
            sex=Member.Sex.FEMALE,
            ltf_licenseid="LTF-EX-0001",
            wt_licenseid="LUX-EX-2730",
        )
        self.peer = Member.objects.create(
            club=self.club,
            first_name="Lea",
            last_name="KELLER",
            sex=Member.Sex.FEMALE,
            ltf_licenseid="LTF-EX-0002",
            wt_licenseid="LUX-EX-2731",
        )
        self.foreign = Member.objects.create(
            club=self.other,
            first_name="Noor",
            last_name="SECRET",
            sex=Member.Sex.FEMALE,
            ltf_licenseid="LTF-OTHER",
            wt_licenseid="LUX-OTHER",
        )
        LicenseType.objects.create(name="Athlete", code="athlete-commit-lookup")
        self.header = {"HTTP_X_DESK": f"club_admin:{self.club.id}"}
        self.client.force_authenticate(user=self.admin)

    def _upload(self, uploaded, **extra):
        stored = self.client.post(
            "/api/club-data/import/",
            {"file": uploaded, **extra},
            format="multipart",
            **self.header,
        )
        self.assertEqual(stored.status_code, 201, stored.content[:400])
        return stored

    def _commit(self, stored, extra=None):
        payload = {"mapping": {}, "actions": {}}
        if extra:
            payload.update(extra)
        return self.client.post(
            f"/api/club-data/import/{stored.data['id']}/commit/",
            payload,
            format="json",
            **self.header,
        )

    def _apply(self, decisions):
        stored = ClubDataImportUpload.objects.create(
            club=self.club,
            requested_by=self.admin,
            stored=SimpleUploadedFile("commit.json", b"{}", content_type="application/json"),
            original_name="commit.json",
            file_format="json",
        )
        batch = ClubDataImportBatch.objects.create(
            club=self.club,
            upload=stored,
            requested_by=self.admin,
            rows_total=len(decisions),
        )
        apply_decisions(self.club.id, decisions, batch)
        batch.refresh_from_db()
        return batch

    def test_commit_saves_a_grade_named_by_an_ltf_license_id(self):
        stored = self._upload(
            _csv_file("grades.csv", "member_ref,to_grade,promotion_date\nLTF-EX-0001,9th Kup,2026-03-01\n"),
            csv_sheet="grades",
        )
        committed = self._commit(stored, extra={"csv_sheet": "grades"})
        self.assertEqual(committed.status_code, 202, committed.content[:500])
        self.assertEqual(committed.data["status"], "succeeded", committed.data)
        self.assertTrue(
            GradePromotionHistory.objects.filter(member=self.member, to_grade="9th Kup").exists()
        )
        self.assertFalse(GradePromotionHistory.objects.filter(member=self.foreign).exists())

    def test_commit_saves_a_grade_named_by_a_wt_license_id(self):
        stored = self._upload(
            _csv_file("grades.csv", "member_ref,to_grade,promotion_date\nLUX-EX-2730,8th Kup,2026-04-01\n"),
            csv_sheet="grades",
        )
        committed = self._commit(stored, extra={"csv_sheet": "grades"})
        self.assertEqual(committed.status_code, 202, committed.content[:500])
        self.assertEqual(committed.data["status"], "succeeded", committed.data)
        self.assertTrue(
            GradePromotionHistory.objects.filter(member=self.member, to_grade="8th Kup").exists()
        )

    def test_commit_saves_a_licence_named_by_ltf_and_by_wt_license_id(self):
        stored = self._upload(
            _csv_file(
                "licences.csv",
                "member_ref,license_type,year\nLTF-EX-0001,Athlete,2026\nLUX-EX-2731,Athlete,2026\n",
            ),
            csv_sheet="licences",
        )
        committed = self._commit(stored, extra={"csv_sheet": "licences"})
        self.assertEqual(committed.status_code, 202, committed.content[:500])
        self.assertEqual(committed.data["status"], "succeeded", committed.data)
        self.assertTrue(License.objects.filter(member=self.member, year=2026).exists())
        self.assertTrue(License.objects.filter(member=self.peer, year=2026).exists())
        self.assertFalse(License.objects.filter(member=self.foreign).exists())

    def test_commit_uses_a_member_created_in_the_same_file(self):
        stored = self._upload(
            _json_file(
                {
                    "members": [
                        {
                            "member_ref": "m-new",
                            "last_name": "NEW",
                            "first_name": "Mira",
                            "sex": "F",
                            "ltf_licenseid": "LTF-NEW-1",
                            "wt_licenseid": "LUX-NEW-1",
                            "grades": [{"to_grade": "9th Kup", "promotion_date": "2026-03-01"}],
                            "licences": [{"license_type": "Athlete", "year": "2026"}],
                        }
                    ]
                }
            )
        )
        committed = self._commit(stored)
        self.assertEqual(committed.status_code, 202, committed.content[:500])
        self.assertEqual(committed.data["status"], "succeeded", committed.data)
        created = Member.objects.get(ltf_licenseid="LTF-NEW-1")
        self.assertEqual(created.club_id, self.club.id)
        self.assertTrue(GradePromotionHistory.objects.filter(member=created, to_grade="9th Kup").exists())
        self.assertTrue(License.objects.filter(member=created, year=2026).exists())

    def test_commit_refuses_a_row_whose_ltf_and_wt_ids_name_two_members(self):
        stored = self._upload(
            _csv_file(
                "grades.csv",
                "ltf_licenseid,wt_licenseid,to_grade,promotion_date\n"
                "LTF-EX-0001,LUX-EX-2731,9th Kup,2026-03-01\n",
            ),
            csv_sheet="grades",
        )
        refused = self._commit(stored, extra={"csv_sheet": "grades"})
        self.assertEqual(refused.status_code, 400, refused.content[:400])
        self.assertFalse(GradePromotionHistory.objects.filter(to_grade="9th Kup").exists())

        batch = self._apply(
            [
                {
                    "sheet": "grades",
                    "line": 2,
                    "codes": [],
                    "action": "create",
                    "member_id": None,
                    "stored_date": "2026-03-01",
                    "row": {
                        "member_ref": "",
                        "ltf_licenseid": "LTF-EX-0001",
                        "wt_licenseid": "LUX-EX-2731",
                        "from_grade": "",
                        "to_grade": "9th Kup",
                        "promotion_date": "2026-03-01",
                        "notes": "",
                    },
                }
            ]
        )
        self.assertEqual(batch.counts.get("errors"), 1)
        self.assertFalse(GradePromotionHistory.objects.filter(to_grade="9th Kup").exists())

    def test_commit_does_not_attach_another_clubs_member(self):
        stored = self._upload(
            _csv_file("grades.csv", "member_ref,to_grade,promotion_date\nLTF-OTHER,9th Kup,2026-03-01\n"),
            csv_sheet="grades",
        )
        refused = self._commit(stored, extra={"csv_sheet": "grades"})
        self.assertEqual(refused.status_code, 400, refused.content[:400])
        self.assertFalse(GradePromotionHistory.objects.filter(member=self.foreign).exists())

        batch = self._apply(
            [
                {
                    "sheet": "grades",
                    "line": 2,
                    "codes": [],
                    "action": "create",
                    "member_id": self.foreign.id,
                    "stored_date": "2026-03-01",
                    "row": {
                        "member_ref": "LTF-OTHER",
                        "ltf_licenseid": "",
                        "wt_licenseid": "",
                        "from_grade": "",
                        "to_grade": "9th Kup",
                        "promotion_date": "2026-03-01",
                        "notes": "",
                    },
                },
                {
                    "sheet": "licences",
                    "line": 3,
                    "codes": [],
                    "action": "create",
                    "member_id": None,
                    "stored_date": "",
                    "row": {
                        "member_ref": "LUX-OTHER",
                        "ltf_licenseid": "",
                        "wt_licenseid": "",
                        "license_type": "Athlete",
                        "year": "2026",
                        "start_date": "",
                        "end_date": "",
                        "status": "",
                    },
                },
            ]
        )
        self.assertEqual(batch.counts.get("errors"), 2)
        self.assertFalse(GradePromotionHistory.objects.filter(member=self.foreign).exists())
        self.assertFalse(License.objects.filter(member=self.foreign).exists())
        self.assertNotIn("SECRET", json.dumps(batch.late_errors))


@override_settings(
    DEBUG=True,
    MODULE_CODE_PUBLIC_KEY="",
    MODULE_CODE_PRIVATE_KEY="",
    CELERY_TASK_ALWAYS_EAGER=True,
    CELERY_TASK_EAGER_PROPAGATES=True,
)
class HouseholdCommitLookupTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(
            username="house-lookup-admin", password="pass12345", role=User.Roles.CLUB_ADMIN
        )
        self.ltf = User.objects.create_user(
            username="house-lookup-ltf", password="pass12345", role=User.Roles.LTF_ADMIN
        )
        _open_grace(self.admin, self.ltf)
        self.club = Club.objects.create(name="Example Club", city="Luxembourg", created_by=self.admin)
        self.club.admins.add(self.admin)
        self.other = Club.objects.create(name="Other Club", city="Luxembourg", created_by=self.admin)
        self.member = Member.objects.create(
            club=self.club,
            first_name="Ada",
            last_name="EXAMPLE",
            sex=Member.Sex.FEMALE,
            ltf_licenseid="LTF-EX-0001",
            wt_licenseid="LUX-EX-2730",
        )
        self.peer = Member.objects.create(
            club=self.club,
            first_name="Lea",
            last_name="KELLER",
            sex=Member.Sex.FEMALE,
            ltf_licenseid="LTF-EX-0002",
            wt_licenseid="LUX-EX-2731",
        )
        self.foreign = Member.objects.create(
            club=self.other,
            first_name="Noor",
            last_name="SECRET",
            sex=Member.Sex.FEMALE,
            ltf_licenseid="LTF-OTHER",
            wt_licenseid="LUX-OTHER",
        )
        token = sign_payload(build_payload(module_ids=[CLUB_MANAGEMENT_MODULE_ID], install_id=install_id_str()))
        redeem_product_code(token)
        set_club_assignment(club=self.club, module_id=CLUB_MANAGEMENT_MODULE_ID, enabled=True, user=self.ltf)
        self.header = {"HTTP_X_DESK": f"club_admin:{self.club.id}"}
        self.client.force_authenticate(user=self.admin)

    def _commit_json(self, body):
        stored = self.client.post(
            "/api/club-data/import/",
            {"file": _json_file(body)},
            format="multipart",
            **self.header,
        )
        self.assertEqual(stored.status_code, 201, stored.content[:400])
        return stored, self.client.post(
            f"/api/club-data/import/{stored.data['id']}/commit/",
            {"mapping": {}, "actions": {}},
            format="json",
            **self.header,
        )

    def _apply(self, decisions):
        stored = ClubDataImportUpload.objects.create(
            club=self.club,
            requested_by=self.admin,
            stored=SimpleUploadedFile("house.json", b'{"members":[]}', content_type="application/json"),
            original_name="house.json",
            file_format="json",
        )
        batch = ClubDataImportBatch.objects.create(
            club=self.club,
            upload=stored,
            requested_by=self.admin,
            rows_total=len(decisions),
        )
        apply_decisions(self.club.id, decisions, batch)
        batch.refresh_from_db()
        return batch

    def test_commit_saves_a_household_email_named_by_an_ltf_license_id(self):
        _stored, committed = self._commit_json(
            {
                "members": [
                    {
                        "member_ref": "LTF-EX-0001",
                        "last_name": "EXAMPLE",
                        "first_name": "Ada",
                        "sex": "F",
                        "ltf_licenseid": "LTF-EX-0001",
                        "emails": [{"email": "ada.ltf@example.test", "use_for_invoice": "false"}],
                    }
                ]
            }
        )
        self.assertEqual(committed.status_code, 202, committed.content[:500])
        self.assertEqual(committed.data["status"], "succeeded", committed.data)
        self.assertTrue(MemberEmail.objects.filter(member=self.member, email="ada.ltf@example.test").exists())

    def test_commit_saves_a_household_email_named_by_a_wt_license_id(self):
        stored = self.client.post(
            "/api/club-data/import/",
            {
                "file": _csv_file(
                    "emails.csv",
                    "member_ref,email,use_for_invoice\nLUX-EX-2730,ada.wt@example.test,false\n",
                ),
                "csv_sheet": "emails",
            },
            format="multipart",
            **self.header,
        )
        self.assertEqual(stored.status_code, 201, stored.content[:400])
        committed = self.client.post(
            f"/api/club-data/import/{stored.data['id']}/commit/",
            {"mapping": {}, "actions": {}, "csv_sheet": "emails"},
            format="json",
            **self.header,
        )
        self.assertEqual(committed.status_code, 202, committed.content[:500])
        self.assertEqual(committed.data["status"], "succeeded", committed.data)
        self.assertTrue(MemberEmail.objects.filter(member=self.member, email="ada.wt@example.test").exists())

    def test_commit_saves_a_household_email_for_a_member_created_in_the_same_file(self):
        _stored, committed = self._commit_json(
            {
                "members": [
                    {
                        "member_ref": "m-new",
                        "last_name": "NEW",
                        "first_name": "Mira",
                        "sex": "F",
                        "ltf_licenseid": "LTF-NEW-2",
                        "emails": [{"email": "mira.new@example.test", "use_for_invoice": "false"}],
                    }
                ]
            }
        )
        self.assertEqual(committed.status_code, 202, committed.content[:500])
        self.assertEqual(committed.data["status"], "succeeded", committed.data)
        created = Member.objects.get(ltf_licenseid="LTF-NEW-2")
        self.assertTrue(MemberEmail.objects.filter(member=created, email="mira.new@example.test").exists())

    def test_commit_refuses_a_household_row_whose_ltf_and_wt_ids_name_two_members(self):
        stored = self.client.post(
            "/api/club-data/import/",
            {
                "file": _csv_file(
                    "emails.csv",
                    "ltf_licenseid,wt_licenseid,email,use_for_invoice\n"
                    "LTF-EX-0001,LUX-EX-2731,clash@example.test,false\n",
                ),
                "csv_sheet": "emails",
            },
            format="multipart",
            **self.header,
        )
        self.assertEqual(stored.status_code, 201, stored.content[:400])
        refused = self.client.post(
            f"/api/club-data/import/{stored.data['id']}/commit/",
            {"mapping": {}, "actions": {}, "csv_sheet": "emails"},
            format="json",
            **self.header,
        )
        self.assertEqual(refused.status_code, 400, refused.content[:400])
        self.assertFalse(MemberEmail.objects.filter(email="clash@example.test").exists())

        batch = self._apply(
            [
                {
                    "sheet": "emails",
                    "line": 2,
                    "codes": [],
                    "action": "create",
                    "member_id": None,
                    "target_id": None,
                    "row": {
                        "member_ref": "",
                        "ltf_licenseid": "LTF-EX-0001",
                        "wt_licenseid": "LUX-EX-2731",
                        "email": "clash@example.test",
                        "use_for_invoice": "false",
                    },
                }
            ]
        )
        self.assertEqual(batch.counts.get("errors"), 1)
        self.assertFalse(MemberEmail.objects.filter(email="clash@example.test").exists())

    def test_commit_does_not_save_a_household_row_onto_another_clubs_member(self):
        _stored, refused = self._commit_json(
            {
                "members": [
                    {
                        "member_ref": "LTF-OTHER",
                        "last_name": "",
                        "first_name": "",
                        "sex": "F",
                        "ltf_licenseid": "LTF-OTHER",
                        "emails": [{"email": "secret@example.test", "use_for_invoice": "false"}],
                    }
                ]
            }
        )
        self.assertEqual(refused.status_code, 400, refused.content[:400])
        self.assertFalse(MemberEmail.objects.filter(member=self.foreign).exists())

        batch = self._apply(
            [
                {
                    "sheet": "emails",
                    "line": 2,
                    "codes": [],
                    "action": "create",
                    "member_id": self.foreign.id,
                    "target_id": None,
                    "row": {
                        "member_ref": "LTF-OTHER",
                        "ltf_licenseid": "",
                        "wt_licenseid": "",
                        "email": "secret@example.test",
                        "use_for_invoice": "false",
                    },
                }
            ]
        )
        self.assertEqual(batch.counts.get("errors"), 1)
        self.assertFalse(MemberEmail.objects.filter(email="secret@example.test").exists())
        self.assertNotIn("SECRET", json.dumps(batch.late_errors))


class CommitLookupWithoutClubTests(TestCase):
    def setUp(self):
        owner = User.objects.create_user(
            username="lookup-none-owner", password="pass12345", role=User.Roles.LTF_ADMIN
        )
        self.club = Club.objects.create(name="Example Club", created_by=owner)
        self.club_member = Member.objects.create(
            club=self.club,
            first_name="Ada",
            last_name="EXAMPLE",
            sex=Member.Sex.FEMALE,
            ltf_licenseid="LTF-EX-0001",
            wt_licenseid="LUX-EX-2730",
        )
        self.staff = Member.objects.create(
            club=None,
            first_name="Noor",
            last_name="STAFF",
            sex=Member.Sex.FEMALE,
            ltf_licenseid="LTF-STAFF-1",
            wt_licenseid="LUX-STAFF-1",
        )

    def test_a_licence_lookup_with_no_club_finds_a_member_in_any_club(self):
        by_ltf = _find_member(
            None,
            {"member_ref": "LTF-EX-0001", "ltf_licenseid": "", "wt_licenseid": ""},
            {},
            None,
        )
        by_wt = _find_member(
            None,
            {"member_ref": "", "ltf_licenseid": "", "wt_licenseid": "LUX-EX-2730"},
            {},
            None,
        )
        by_id = _find_member(None, {"member_ref": "", "ltf_licenseid": "", "wt_licenseid": ""}, {}, self.club_member.id)
        self.assertEqual(by_ltf.id, self.club_member.id)
        self.assertEqual(by_wt.id, self.club_member.id)
        self.assertEqual(by_id.id, self.club_member.id)

    def test_a_household_lookup_with_no_club_does_not_find_a_club_member(self):
        by_ltf = _member(
            None,
            {"member_ref": "LTF-EX-0001", "ltf_licenseid": "", "wt_licenseid": ""},
            {},
            {"member_id": None},
        )
        by_wt = _member(
            None,
            {"member_ref": "", "ltf_licenseid": "", "wt_licenseid": "LUX-EX-2730"},
            {},
            {"member_id": None},
        )
        by_id = _member(
            None,
            {"member_ref": "", "ltf_licenseid": "", "wt_licenseid": ""},
            {},
            {"member_id": self.club_member.id},
        )
        self.assertIsNone(by_ltf)
        self.assertIsNone(by_wt)
        self.assertIsNone(by_id)

    def test_a_household_lookup_with_no_club_finds_a_member_who_has_no_club(self):
        by_ltf = _member(
            None,
            {"member_ref": "LTF-STAFF-1", "ltf_licenseid": "", "wt_licenseid": ""},
            {},
            {"member_id": None},
        )
        by_id = _member(
            None,
            {"member_ref": "", "ltf_licenseid": "", "wt_licenseid": ""},
            {},
            {"member_id": self.staff.id},
        )
        self.assertEqual(by_ltf.id, self.staff.id)
        self.assertEqual(by_id.id, self.staff.id)

    def test_both_lookups_accept_a_same_file_reference_when_the_club_is_missing(self):
        refs = {"m-new": self.club_member, "M-NEW": self.club_member}
        row = {"member_ref": "m-new", "ltf_licenseid": "", "wt_licenseid": ""}
        licence = _find_member(None, row, refs, None)
        household = _member(None, row, refs, {"member_id": None})
        self.assertEqual(licence.id, self.club_member.id)
        self.assertEqual(household.id, self.club_member.id)

    def test_both_lookups_refuse_another_club_when_the_club_is_set(self):
        other = Club.objects.create(name="Other Club", created_by=self.club.created_by)
        foreign = Member.objects.create(
            club=other,
            first_name="Lea",
            last_name="SECRET",
            sex=Member.Sex.FEMALE,
            ltf_licenseid="LTF-OTHER",
        )
        row = {"member_ref": "LTF-OTHER", "ltf_licenseid": "", "wt_licenseid": ""}
        self.assertIsNone(_find_member(self.club.id, row, {}, foreign.id))
        self.assertIsNone(_member(self.club.id, row, {}, {"member_id": foreign.id}))
        self.assertIsNone(_find_member(self.club.id, row, {"LTF-OTHER": foreign}, None))
        self.assertIsNone(_member(self.club.id, row, {"LTF-OTHER": foreign}, {"member_id": None}))

    def test_review_still_marks_a_same_file_grade_before_commit(self):
        parsed = parse_upload(
            json.dumps(
                {
                    "members": [
                        {
                            "member_ref": "m-new",
                            "last_name": "NEW",
                            "first_name": "Mira",
                            "sex": "F",
                            "ltf_licenseid": "LTF-NEW-3",
                            "grades": [{"to_grade": "9th Kup", "promotion_date": "2026-03-01"}],
                        }
                    ]
                }
            ).encode(),
            "json",
        )
        report, decisions = review_upload(parsed, self.club.id, {})
        grade = next(item for item in decisions if item["sheet"] == "grades")
        self.assertNotIn("unknown_member", grade["codes"])
        self.assertEqual(grade["action"], "create")
        self.assertIsNone(grade.get("member_id"))
        self.assertEqual(report["counts"]["error"], 0)
