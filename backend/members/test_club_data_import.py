import io
import json
import zipfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from openpyxl import Workbook, load_workbook
from rest_framework.test import APIClient

from accounts.models import User
from clubmgmt.models import MemberRecord
from clubs.models import Club
from members.club_data_import import MAX_BYTES, ImportFileError, parse_upload
from licenses.models import LicenseType
from members.models import GradePromotionHistory, Member
from members.ssn_countries import luxembourg_check_digits
from members.ssn_mask import MASKED_SOCIAL_SECURITY_NUMBER
from members.test_verification import _open_grace
from ops.models import OpsAuditLog


def _lu(body: str) -> str:
    return body + luxembourg_check_digits(body)


class ClubDataImportTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(username="import-admin", password="pass12345", role=User.Roles.CLUB_ADMIN)
        self.coach = User.objects.create_user(username="import-coach", password="pass12345", role=User.Roles.COACH)
        _open_grace(self.admin, self.coach)
        self.club = Club.objects.create(name="Example Club", city="Luxembourg", address="1 Road", created_by=self.admin)
        self.club.admins.add(self.admin)
        self.club.trainers.add(self.coach)
        self.header = {"HTTP_X_DESK": f"club_admin:{self.club.id}"}

    def test_template_puts_the_last_name_first_and_uses_fake_rows(self):
        self.client.force_authenticate(user=self.admin)
        french = self.client.get(
            "/api/club-data/import/template/",
            {"file_format": "xlsx", "locale": "fr"},
            **self.header,
        )
        self.assertEqual(french.status_code, 200, french.content[:300])
        book = load_workbook(io.BytesIO(french.content))
        self.assertEqual(book.sheetnames[0], "Mode d'emploi")
        self.assertEqual(book.sheetnames[1:], ["members", "licences", "grades"])
        self.assertGreater(book["members"].column_dimensions["A"].width or 0, 0)
        self.assertEqual(book["members"].freeze_panes, "A3")
        self.assertTrue(str(book["members"].auto_filter.ref).startswith("A2:"))
        rows = list(book["members"].iter_rows(values_only=True))
        flat = [cell for row in rows for cell in row]
        self.assertNotIn("usual_name", flat)
        self.assertNotIn("Nom usuel", flat)
        self.assertEqual(rows[0][1], "Nom")
        self.assertEqual(rows[0][2], "Prénom")
        self.assertEqual(rows[1][1], "last_name")
        self.assertEqual(rows[1][2], "first_name")
        self.assertIn("EXAMPLE", rows[2])
        self.assertIn("Ada", rows[2])
        self.assertNotIn(_lu("19711002130"), [cell for cell in rows[2]])

    def test_check_masks_the_number_and_a_dry_run_writes_nothing(self):
        self.client.force_authenticate(user=self.admin)
        number = _lu("19711002130")
        Member.objects.create(
            club=self.club,
            first_name="Ada",
            last_name="EXAMPLE",
            sex=Member.Sex.FEMALE,
            ltf_licenseid="LTF-EX-0001",
        )
        before = Member.objects.count()
        book = Workbook()
        sheet = book.active
        sheet.title = "members"
        sheet.append(["Last name", "First name", "LTF license ID", "Social security number", "Social security country"])
        sheet.append(["last_name", "first_name", "ltf_licenseid", "social_security_number", "social_security_country"])
        sheet.append(["EXAMPLE", "Ada", "LTF-EX-0001", number, "LU"])
        formula = book.create_sheet("grades")
        formula.append(["Member reference", "To grade", "Promotion date"])
        formula.append(["member_ref", "to_grade", "promotion_date"])
        formula.append(["LTF-EX-0001", "=9th Kup", "2026-03-01"])
        payload = io.BytesIO()
        book.save(payload)
        uploaded = SimpleUploadedFile(
            "club.xlsx",
            payload.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response = self.client.post("/api/club-data/import/", {"file": uploaded}, format="multipart", **self.header)
        self.assertEqual(response.status_code, 201, response.content[:400])
        self.assertEqual(response.data["sheets"][0]["fields"][1], "last_name")
        self.assertEqual(response.data["sheets"][0]["fields"][2], "first_name")
        self.assertNotIn("usual_name", response.data["sheets"][0]["fields"])
        self.assertLess(
            response.data["sheets"][0]["fields"].index("last_name"),
            response.data["sheets"][0]["fields"].index("first_name"),
        )
        body = json.dumps(response.data)
        self.assertNotIn(number, body)
        checked = self.client.post(
            f"/api/club-data/import/{response.data['id']}/check/",
            {"mapping": {}, "actions": {}},
            format="json",
            **self.header,
        )
        self.assertEqual(checked.status_code, 200, checked.content[:500])
        text = json.dumps(checked.data)
        self.assertNotIn(number, text)
        member_row = next(row for row in checked.data["rows"] if row["sheet"] == "members")
        self.assertEqual(member_row["preview"]["social_security_number"], MASKED_SOCIAL_SECURITY_NUMBER)
        self.assertEqual(member_row["action"], "update")
        self.assertIn("possible_duplicate", member_row["codes"])
        grade_row = next(row for row in checked.data["rows"] if row["sheet"] == "grades")
        self.assertEqual(grade_row["preview"]["to_grade"], "=9th Kup")
        self.assertIn("unknown_grade", grade_row["codes"])
        dry = self.client.post(
            f"/api/club-data/import/{response.data['id']}/dry-run/",
            {"mapping": {}},
            format="json",
            **self.header,
        )
        self.assertEqual(dry.status_code, 200, dry.content[:400])
        self.assertFalse(dry.data["saved"])
        self.assertTrue(dry.data["dry_run"])
        self.assertEqual(Member.objects.count(), before)
        audit = OpsAuditLog.objects.filter(action="data.import").latest("id")
        dumped = json.dumps(audit.metadata)
        self.assertNotIn(number, dumped)
        self.assertNotIn("EXAMPLE", audit.message)
        self.assertTrue(audit.metadata["numbers_included"])

    def test_an_existing_number_is_not_created_again(self):
        self.client.force_authenticate(user=self.admin)
        number = _lu("18931201057")
        other = Club.objects.create(name="Other Club", created_by=self.admin)
        person = Member.objects.create(
            club=other, first_name="Lea", last_name="KELLER", sex=Member.Sex.FEMALE, ltf_licenseid="LTF-OTHER"
        )
        MemberRecord.objects.create(member=person, social_security_number=number, social_security_country="LU")
        book = Workbook()
        sheet = book.active
        sheet.title = "members"
        sheet.append(["Last name", "First name", "LTF license ID", "Social security number", "Social security country"])
        sheet.append(["last_name", "first_name", "ltf_licenseid", "social_security_number", "social_security_country"])
        sheet.append(["NEW", "Person", "LTF-NEW-1", f"{number[0:4]}.{number[4:8]}.{number[8:11]}-{number[11:]}", "LU"])
        payload = io.BytesIO()
        book.save(payload)
        uploaded = SimpleUploadedFile(
            "taken.xlsx",
            payload.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        created = self.client.post("/api/club-data/import/", {"file": uploaded}, format="multipart", **self.header)
        self.assertEqual(created.status_code, 201, created.content[:400])
        checked = self.client.post(
            f"/api/club-data/import/{created.data['id']}/check/",
            {"mapping": {}, "actions": {}},
            format="json",
            **self.header,
        )
        self.assertEqual(checked.status_code, 200, checked.content[:500])
        row = next(item for item in checked.data["rows"] if item["sheet"] == "members")
        self.assertIn("ssn_taken", row["codes"])
        self.assertEqual(row["action"], "skip")
        self.assertNotIn(number, json.dumps(checked.data))
        self.assertFalse(Member.objects.filter(ltf_licenseid="LTF-NEW-1").exists())

    def test_missing_last_name_and_a_saved_mapping(self):
        self.client.force_authenticate(user=self.admin)
        saved = self.client.post(
            "/api/club-data/import/mappings/",
            {
                "name": "French file",
                "sheet": "members",
                "headers": ["Nom", "Prénom"],
                "mapping": {"Nom": "last_name", "Prénom": "first_name"},
            },
            format="json",
            **self.header,
        )
        self.assertEqual(saved.status_code, 201, saved.content)
        raw = "Nom,Prénom\n,Ada\n".encode()
        uploaded = SimpleUploadedFile("people.csv", raw, content_type="text/csv")
        response = self.client.post("/api/club-data/import/", {"file": uploaded}, format="multipart", **self.header)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.data["sheets"][0]["saved"]["name"], "French file")
        self.assertEqual(response.data["sheets"][0]["suggested"]["Nom"], "last_name")
        checked = self.client.post(
            f"/api/club-data/import/{response.data['id']}/check/",
            {"mapping": response.data["sheets"][0]["suggested"] and {"members": response.data["sheets"][0]["suggested"]}},
            format="json",
            **self.header,
        )
        self.assertEqual(checked.status_code, 200, checked.content[:400])
        self.assertEqual(checked.data["rows"][0]["status"], "error")
        self.assertIn("missing_last_name", checked.data["rows"][0]["codes"])

    def test_refuses_a_coach_a_macro_and_a_zip_that_escapes(self):
        self.client.force_authenticate(user=self.coach)
        refused = self.client.get(
            "/api/club-data/import/template/",
            {"file_format": "xlsx"},
            HTTP_X_DESK=f"coach:{self.club.id}",
        )
        self.assertEqual(refused.status_code, 403)
        self.client.force_authenticate(user=self.admin)
        macro = SimpleUploadedFile("book.xlsm", b"PK", content_type="application/vnd.ms-excel.sheet.macroEnabled.12")
        blocked = self.client.post("/api/club-data/import/", {"file": macro}, format="multipart", **self.header)
        self.assertEqual(blocked.status_code, 400)
        nested = io.BytesIO()
        with zipfile.ZipFile(nested, "w") as archive:
            archive.writestr("../members.csv", "last_name\nEXAMPLE\n")
        slipped = SimpleUploadedFile("tables.zip", nested.getvalue(), content_type="application/zip")
        rejected = self.client.post("/api/club-data/import/", {"file": slipped}, format="multipart", **self.header)
        self.assertEqual(rejected.status_code, 400)
        with self.assertRaises(Exception) as raised:
            parse_upload(b"x" * (MAX_BYTES + 1), "csv")
        self.assertEqual(raised.exception.code, "too_large")
        self.assertEqual(MemberRecord.objects.count(), 0)

    def test_club_named_sheets_are_named_when_the_file_is_empty(self):
        self.client.force_authenticate(user=self.admin)
        book = Workbook()
        book.active.title = "Example Club"
        book.create_sheet("Other Club")
        payload = io.BytesIO()
        book.save(payload)
        raw = payload.getvalue()
        parsed = parse_upload(raw, "xlsx")
        self.assertEqual(parsed["sheets"], [])
        self.assertEqual([tab["name"] for tab in parsed["unmatched"]], ["Example Club", "Other Club"])
        upload = SimpleUploadedFile(
            "clubs.xlsx",
            raw,
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        accepted = self.client.post("/api/club-data/import/", {"file": upload}, format="multipart", **self.header)
        self.assertEqual(accepted.status_code, 201, accepted.data)
        self.assertEqual([tab["name"] for tab in accepted.data["unmatched"]], ["Example Club", "Other Club"])

    @override_settings(CELERY_TASK_ALWAYS_EAGER=True, CELERY_TASK_EAGER_PROPAGATES=True)
    def test_commit_then_undo_keeps_the_grade_and_hides_the_number(self):
        self.client.force_authenticate(user=self.admin)
        number = _lu("19711002130")
        LicenseType.objects.create(name="Athlete", code="athlete-import")
        book = Workbook()
        members = book.active
        members.title = "members"
        members.append(["Last name", "First name", "LTF license ID", "Social security number"])
        members.append(["last_name", "first_name", "ltf_licenseid", "social_security_number"])
        members.append(["EXAMPLE", "Noor", "LTF-EX-0099", number])
        grades = book.create_sheet("grades")
        grades.append(["Member reference", "From grade", "To grade", "Promotion date"])
        grades.append(["member_ref", "from_grade", "to_grade", "promotion_date"])
        grades.append(["LTF-EX-0099", "10th Kup", "9th Kup", "2026-03-01"])
        payload = io.BytesIO()
        book.save(payload)
        uploaded = SimpleUploadedFile(
            "people.xlsx",
            payload.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        stored = self.client.post("/api/club-data/import/", {"file": uploaded}, format="multipart", **self.header)
        self.assertEqual(stored.status_code, 201, stored.content[:400])
        refused = self.client.post(
            f"/api/club-data/import/{stored.data['id']}/commit/",
            {"mapping": {"members": {"Last name": "ignore"}}},
            format="json",
            **self.header,
        )
        self.assertEqual(refused.status_code, 400)
        self.assertEqual(Member.objects.filter(last_name="EXAMPLE").count(), 0)
        committed = self.client.post(
            f"/api/club-data/import/{stored.data['id']}/commit/",
            {"mapping": {}},
            format="json",
            **self.header,
        )
        self.assertEqual(committed.status_code, 202, committed.content[:500])
        self.assertEqual(committed.data["status"], "succeeded")
        self.assertGreaterEqual(committed.data["rows_done"], 1)
        self.assertTrue(committed.data["grades_not_undone"])
        body = json.dumps(committed.data)
        self.assertNotIn(number, body)
        person = Member.objects.get(ltf_licenseid="LTF-EX-0099")
        self.assertTrue(GradePromotionHistory.objects.filter(member=person, to_grade="9th Kup").exists())
        result = self.client.get(
            f"/api/club-data/import/batches/{committed.data['id']}/result/?file_format=json",
            **self.header,
        )
        self.assertEqual(result.status_code, 200)
        self.assertNotIn(number, result.content.decode())
        wrong = self.client.post(
            f"/api/club-data/import/batches/{committed.data['id']}/undo/",
            {"batch_id": "0"},
            format="json",
            **self.header,
        )
        self.assertEqual(wrong.status_code, 400)
        undone = self.client.post(
            f"/api/club-data/import/batches/{committed.data['id']}/undo/",
            {"batch_id": str(committed.data["id"])},
            format="json",
            **self.header,
        )
        self.assertEqual(undone.status_code, 200, undone.content[:400])
        self.assertTrue(undone.data["undone"])
        self.assertGreaterEqual(undone.data["grades_kept"], 1)
        self.assertTrue(Member.objects.filter(pk=person.id).exists())
        self.assertTrue(GradePromotionHistory.objects.filter(member=person, to_grade="9th Kup").exists())
        audit = OpsAuditLog.objects.filter(action="data.import", metadata__phase="undo").latest("id")
        self.assertNotIn(number, json.dumps(audit.metadata))
        self.assertNotIn(number, audit.message)


    @override_settings(CELERY_TASK_ALWAYS_EAGER=True, CELERY_TASK_EAGER_PROPAGATES=True)
    def test_commit_trims_a_wt_license_id_and_rejects_the_same_id_again(self):
        self.client.force_authenticate(user=self.admin)
        book = Workbook()
        members = book.active
        members.title = "members"
        members.append(["Last name", "First name", "WT license ID"])
        members.append(["last_name", "first_name", "wt_licenseid"])
        members.append(["Keller", "Lea", " lux-1234 "])
        payload = io.BytesIO()
        book.save(payload)
        uploaded = SimpleUploadedFile(
            "wt.xlsx",
            payload.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        stored = self.client.post("/api/club-data/import/", {"file": uploaded}, format="multipart", **self.header)
        self.assertEqual(stored.status_code, 201, stored.content[:400])
        committed = self.client.post(
            f"/api/club-data/import/{stored.data['id']}/commit/",
            {"mapping": {}},
            format="json",
            **self.header,
        )
        self.assertEqual(committed.status_code, 202, committed.content[:800])
        self.assertEqual(committed.data["status"], "succeeded", committed.data)
        person = Member.objects.get(last_name="KELLER")
        self.assertEqual(person.wt_licenseid, "LUX-1234")

        again = Workbook()
        sheet = again.active
        sheet.title = "members"
        sheet.append(["Last name", "First name", "WT license ID"])
        sheet.append(["last_name", "first_name", "wt_licenseid"])
        sheet.append(["Keller", "Noa", "LUX-1234"])
        second = io.BytesIO()
        again.save(second)
        uploaded_again = SimpleUploadedFile(
            "wt-again.xlsx",
            second.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        stored_again = self.client.post(
            "/api/club-data/import/",
            {"file": uploaded_again},
            format="multipart",
            **self.header,
        )
        self.assertEqual(stored_again.status_code, 201, stored_again.content[:400])
        clash = self.client.post(
            f"/api/club-data/import/{stored_again.data['id']}/commit/",
            {"mapping": {}},
            format="json",
            **self.header,
        )
        self.assertEqual(clash.status_code, 202, clash.content[:500])
        self.assertGreaterEqual(clash.data["counts"]["errors"], 1)
        self.assertEqual(Member.objects.filter(wt_licenseid="LUX-1234").count(), 1)
        self.assertFalse(Member.objects.filter(first_name="Noa").exists())

    def test_child_sheets_resolve_ltf_or_wt_license_ids(self):
        from members.club_data_import import check_upload, parse_upload

        Member.objects.create(
            club=self.club,
            first_name="Ada",
            last_name="EXAMPLE",
            sex=Member.Sex.FEMALE,
            ltf_licenseid="LTF-EX-0001",
            wt_licenseid="LUX-EX-2730",
        )
        other = Club.objects.create(name="Other Club", city="Luxembourg", created_by=self.admin)
        Member.objects.create(
            club=other,
            first_name="Noor",
            last_name="SECRET",
            sex=Member.Sex.FEMALE,
            wt_licenseid="LUX-EX-9999",
        )
        grades = (
            "member_ref,to_grade,promotion_date\n"
            "LUX-EX-2730,9th Kup,2026-03-01\n"
            "LUX-EX-4040,9th Kup,2026-03-01\n"
            "LUX-EX-9999,9th Kup,2026-03-01\n"
        ).encode()
        report = check_upload(parse_upload(grades, "csv", csv_sheet="grades"), self.club.id, {})
        by_ref = {row["preview"]["member_ref"]: row for row in report["rows"]}
        self.assertEqual(by_ref["LUX-EX-2730"]["preview"]["member_last_name"], "EXAMPLE")
        self.assertNotIn("unknown_member", by_ref["LUX-EX-2730"]["codes"])
        self.assertIn("unknown_member", by_ref["LUX-EX-4040"]["codes"])
        self.assertIn("other_club", by_ref["LUX-EX-9999"]["codes"])
        self.assertNotIn("SECRET", json.dumps(report))

        mapped = check_upload(
            parse_upload(b"WT ID,to_grade,promotion_date\nLUX-EX-2730,8th Kup,2026-04-01\n", "csv", csv_sheet="grades"),
            self.club.id,
            {"grades": {"WT ID": "wt_licenseid", "to_grade": "to_grade", "promotion_date": "promotion_date"}},
        )
        self.assertNotIn("unknown_member", mapped["rows"][0]["codes"])
        self.assertEqual(mapped["rows"][0]["preview"]["member_last_name"], "EXAMPLE")

        strict = check_upload(
            parse_upload(b"LTF ID,to_grade,promotion_date\nLUX-EX-2730,8th Kup,2026-04-01\n", "csv", csv_sheet="grades"),
            self.club.id,
            {"grades": {"LTF ID": "ltf_licenseid", "to_grade": "to_grade", "promotion_date": "promotion_date"}},
        )
        self.assertIn("unknown_member", strict["rows"][0]["codes"])

        ltf_mapped = check_upload(
            parse_upload(b"LTF ID,to_grade,promotion_date\nLTF-EX-0001,8th Kup,2026-04-01\n", "csv", csv_sheet="grades"),
            self.club.id,
            {"grades": {"LTF ID": "ltf_licenseid", "to_grade": "to_grade", "promotion_date": "promotion_date"}},
        )
        self.assertNotIn("unknown_member", ltf_mapped["rows"][0]["codes"])
        self.assertEqual(ltf_mapped["rows"][0]["preview"]["member_last_name"], "EXAMPLE")

        licences = check_upload(
            parse_upload(b"member_ref,year\nLUX-EX-4040,2026\n", "csv", csv_sheet="licences"),
            self.club.id,
            {},
        )
        self.assertIn("unknown_member", licences["rows"][0]["codes"])

    def test_import_leaves_joined_at_empty(self):
        from members.club_data_import_commit import _apply_member
        from members.ssn_countries import SsnError, validate_ssn

        row = {
            "social_security_number": "",
            "social_security_country": "",
            "sex": "F",
            "email": "ada.example@example.test",
            "ltf_licenseid": "",
            "wt_licenseid": "",
            "belt_rank": "",
            "is_active": "",
            "primary_license_role": "",
            "secondary_license_role": "",
            "first_name": "Ada",
            "last_name": "EXAMPLE",
            "nationality_1": "LU",
            "member_ref": "",
            "joined_at": "2018-01-01",
        }
        result = _apply_member(
            self.club.id,
            {"action": "create", "stored_date": ""},
            row,
            {},
            validate_ssn,
            SsnError,
            MemberRecord,
        )
        record = MemberRecord.objects.get(member_id=result["id"])
        self.assertIsNone(record.joined_at)
        self.assertEqual(record.nationality_1, "LU")


class ClubDataImportQuickWinTests(TestCase):
    def test_sheet_aliases_and_csv_target(self):
        from members.club_data_import import canonical_sheet_name, parse_upload

        self.assertEqual(canonical_sheet_name("Licenses"), "licences")
        self.assertEqual(canonical_sheet_name("Grade history"), "grades")
        parsed = parse_upload(b"last_name,first_name\nEXAMPLE,Ada\n", "csv", csv_sheet="licences")
        self.assertEqual(parsed["sheets"][0]["key"], "licences")

    def test_hyphen_dates_and_belt_words_normalize(self):
        from members.club_data_import import _parse_date, normalize_grade

        self.assertEqual(_parse_date("21-11-2026"), ("2026-11-21", None))
        self.assertEqual(_parse_date("01/02/2026", "MM/DD/YYYY"), ("2026-01-02", None))
        self.assertEqual(_parse_date("01/02/2026", "DD/MM/YYYY"), ("2026-02-01", None))
        self.assertEqual(normalize_grade("1. Dan"), "1st Dan")
        self.assertEqual(normalize_grade("10th Kup"), "10th Kup")
        self.assertEqual(normalize_grade("blue belt"), "blue belt")

    def test_sex_words_become_m_or_f_and_other_values_are_rejected(self):
        from members.club_data_import import normalize_import_sex

        self.assertEqual(normalize_import_sex(" Male "), ("M", None))
        self.assertEqual(normalize_import_sex("Homme"), ("M", None))
        self.assertEqual(normalize_import_sex("Männlich"), ("M", None))
        self.assertEqual(normalize_import_sex("female"), ("F", None))
        self.assertEqual(normalize_import_sex("Femme"), ("F", None))
        self.assertEqual(normalize_import_sex("Weiblich"), ("F", None))
        self.assertEqual(normalize_import_sex("X"), ("", "bad_sex"))
        self.assertEqual(normalize_import_sex(""), ("", None))

    def test_a_new_social_security_number_still_checks_name_and_birth_date(self):
        from members.club_data_import import check_upload, parse_upload
        from members.models import Member

        owner = User.objects.create_user(username="import-owner", password="pass12345", role=User.Roles.LTF_ADMIN)
        club = Club.objects.create(name="Import Club", created_by=owner)
        Member.objects.create(
            club=club,
            first_name="Ada",
            last_name="EXAMPLE",
            sex=Member.Sex.FEMALE,
            date_of_birth="1990-01-02",
        )
        raw = (
            "last_name,first_name,date_of_birth,social_security_number,social_security_country\n"
            "EXAMPLE,Ada,1990-01-02,19711002130,LU\n"
        ).encode()
        # The number is only a shape here; the name check must still run when the number is new.
        report = check_upload(parse_upload(raw, "csv"), club.id, {})
        codes = report["rows"][0]["codes"]
        self.assertIn("possible_duplicate", codes)


class ClubDataImportSsnKeyTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(
            username="ssn-import-admin", password="pass12345", role=User.Roles.CLUB_ADMIN
        )
        _open_grace(self.admin)
        self.club = Club.objects.create(name="Key Club", city="Luxembourg", address="1 Road", created_by=self.admin)
        self.club.admins.add(self.admin)
        self.header = {"HTTP_X_DESK": f"club_admin:{self.club.id}"}
        self.number = "1893120105732"

    def _upload_csv(self, raw: bytes, name: str = "people.csv"):
        uploaded = SimpleUploadedFile(name, raw, content_type="text/csv")
        return self.client.post("/api/club-data/import/", {"file": uploaded}, format="multipart", **self.header)

    def test_import_matches_a_stored_number_through_ssn_key(self):
        from members.club_data_import import check_upload, parse_upload

        person = Member.objects.create(
            club=self.club,
            first_name="Lea",
            last_name="KELLER",
            sex=Member.Sex.FEMALE,
            date_of_birth="1893-12-01",
        )
        record = MemberRecord.objects.create(
            member=person, social_security_number=self.number, social_security_country="LU"
        )
        MemberRecord.objects.filter(pk=record.pk).update(social_security_number="unreadable-ciphertext")
        raw = (
            "last_name,first_name,social_security_number,social_security_country\n"
            f"OTHER,Noor,{self.number},LU\n"
        ).encode()
        report = check_upload(parse_upload(raw, "csv"), self.club.id, {})
        row = report["rows"][0]
        self.assertEqual(row["action"], "update")
        self.assertIn("possible_duplicate", row["codes"])
        self.assertNotIn(self.number, json.dumps(report))
        self.assertEqual(row["preview"]["social_security_number"], MASKED_SOCIAL_SECURITY_NUMBER)

    def test_a_date_of_birth_that_does_not_match_the_number_is_dob_mismatch(self):
        self.client.force_authenticate(user=self.admin)
        raw = (
            "last_name,first_name,date_of_birth,social_security_number,social_security_country\n"
            f"KELLER,Lea,1993-12-02,{self.number},LU\n"
        ).encode()
        stored = self._upload_csv(raw)
        self.assertEqual(stored.status_code, 201, stored.content[:400])
        checked = self.client.post(
            f"/api/club-data/import/{stored.data['id']}/check/",
            {"mapping": {}, "actions": {}},
            format="json",
            **self.header,
        )
        self.assertEqual(checked.status_code, 200, checked.content[:500])
        row = next(item for item in checked.data["rows"] if item["sheet"] == "members")
        self.assertEqual(row["status"], "error")
        self.assertIn("dob_mismatch", row["codes"])
        self.assertNotIn(self.number, json.dumps(checked.data))
        self.assertFalse(Member.objects.filter(last_name="KELLER").exists())

    def test_a_matching_date_of_birth_is_not_dob_mismatch(self):
        from members.club_data_import import check_upload, parse_upload

        number = _lu("19711002130")
        raw = (
            "last_name,first_name,date_of_birth,social_security_number,social_security_country\n"
            f"KELLER,Lea,1971-10-02,{number},LU\n"
        ).encode()
        report = check_upload(parse_upload(raw, "csv"), self.club.id, {})
        self.assertNotIn("dob_mismatch", report["rows"][0]["codes"])
        self.assertNotEqual(report["rows"][0]["status"], "error")

    @override_settings(CELERY_TASK_ALWAYS_EAGER=True, CELERY_TASK_EAGER_PROPAGATES=True)
    def test_commit_does_not_save_a_dob_mismatch_row(self):
        from django.core.exceptions import ValidationError

        from members.club_data_import_commit import _apply_member
        from members.ssn_countries import SsnError, validate_ssn

        self.client.force_authenticate(user=self.admin)
        raw = (
            "last_name,first_name,date_of_birth,sex,social_security_number,social_security_country\n"
            f"KELLER,Lea,1993-12-02,F,{self.number},LU\n"
        ).encode()
        stored = self._upload_csv(raw, "mismatch.csv")
        self.assertEqual(stored.status_code, 201, stored.content[:400])
        refused = self.client.post(
            f"/api/club-data/import/{stored.data['id']}/commit/",
            {"mapping": {}},
            format="json",
            **self.header,
        )
        self.assertEqual(refused.status_code, 400, refused.content[:500])
        self.assertFalse(Member.objects.filter(last_name="KELLER").exists())
        row = {
            "social_security_number": self.number,
            "social_security_country": "LU",
            "sex": "F",
            "email": "",
            "ltf_licenseid": "",
            "wt_licenseid": "",
            "belt_rank": "",
            "is_active": "",
            "primary_license_role": "",
            "secondary_license_role": "",
            "first_name": "Lea",
            "last_name": "KELLER",
            "nationality_1": "",
            "member_ref": "",
        }
        with self.assertRaises(ValidationError) as caught:
            _apply_member(
                self.club.id,
                {"action": "create", "stored_date": "1993-12-02"},
                row,
                {},
                validate_ssn,
                SsnError,
                MemberRecord,
            )
        self.assertIn("dob_mismatch", str(caught.exception))
        self.assertFalse(Member.objects.filter(last_name="KELLER").exists())
        self.assertNotIn(self.number, str(caught.exception))


class ClubDataDateGoldenTests(SimpleTestCase):
    def test_the_golden_club_data_date_table(self):
        from members.club_data_import import _parse_date

        rows = (
            ("2026-11-29", "2026-11-29", None),
            ("21/11/2026", "2026-11-21", None),
            ("21.11.2026", "2026-11-21", None),
            ("01/02/2026", "2026-02-01", "ambiguous_date"),
            ("", "", None),
            ("not-a-date", "", "bad_date"),
        )
        for raw, stored, code in rows:
            self.assertEqual(_parse_date(raw), (stored, code), raw)
