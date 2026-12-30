from datetime import date

from django.core.files.base import ContentFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import User
from clubs.models import Club
from licenses.models import License, LicenseType, LicenseTypePolicy
from members.club_data_import import check_upload, parse_upload, review_upload
from members.club_data_import_commit import apply_decisions
from members.models import ClubDataImportBatch, ClubDataImportUpload, Member
from members.test_verification import _open_grace


def _licence_csv(*rows: str) -> bytes:
    header = "member_ref,license_type,year,start_date,end_date,status"
    return ("\n".join((header, *rows)) + "\n").encode()


class ClubDataImportLicenseOverlapTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(
            username="import-licence-admin", password="pass12345", role=User.Roles.CLUB_ADMIN
        )
        _open_grace(self.admin)
        self.club = Club.objects.create(
            name="Licence Import Club", city="Luxembourg", address="1 Road", created_by=self.admin
        )
        self.club.admins.add(self.admin)
        self.header = {"HTTP_X_DESK": f"club_admin:{self.club.id}"}
        self.member = Member.objects.create(
            club=self.club,
            first_name="Ada",
            last_name="EXAMPLE",
            sex=Member.Sex.FEMALE,
            ltf_licenseid="LTF-EX-0001",
        )
        self.annual = self._type("Annual", "annual-import", "primary")
        self.semi = self._type("Semi", "semi-import", "primary")
        self.recreation = self._type("Recreation", "recreation-import", "recreational")

    def _type(self, name, code, group):
        license_type = LicenseType.objects.create(name=name, code=code, exclusivity_group=group)
        LicenseTypePolicy.objects.create(license_type=license_type)
        return license_type

    def _license(self, license_type, status_value, year=2026, start=None, end=None):
        return License.objects.create(
            member=self.member,
            club=self.club,
            license_type=license_type,
            year=year,
            start_date=start or date(year, 1, 1),
            end_date=end or date(year, 12, 31),
            status=status_value,
        )

    def _review(self, *rows: str):
        parsed = parse_upload(_licence_csv(*rows), "csv", csv_sheet="licences")
        return check_upload(parsed, self.club.id, {})

    def _row(self, report, line=2):
        return next(item for item in report["rows"] if item["sheet"] == "licences" and item["line"] == line)

    def test_review_blocks_a_pending_licence_of_the_same_type(self):
        self._license(self.annual, License.Status.PENDING)
        report = self._review("LTF-EX-0001,Annual,2026,2026-01-01,2026-12-31,pending")
        self.assertIn("overlapping_license", self._row(report)["codes"])
        self.assertEqual(self._row(report)["status"], "error")

    def test_review_blocks_an_active_licence_of_the_same_type(self):
        self._license(self.annual, License.Status.ACTIVE)
        report = self._review("LTF-EX-0001,Annual,2026,2026-01-01,2026-12-31,active")
        self.assertIn("overlapping_license", self._row(report)["codes"])

    def test_review_blocks_a_different_type_in_the_same_exclusivity_group(self):
        self._license(self.semi, License.Status.PENDING)
        report = self._review("LTF-EX-0001,Annual,2026,2026-01-01,2026-12-31,pending")
        self.assertIn("overlapping_license", self._row(report)["codes"])

    def test_review_allows_a_licence_in_a_different_exclusivity_group(self):
        self._license(self.annual, License.Status.ACTIVE)
        report = self._review("LTF-EX-0001,Recreation,2026,2026-01-01,2026-12-31,pending")
        self.assertNotIn("overlapping_license", self._row(report)["codes"])
        self.assertEqual(self._row(report)["status"], "ok")

    def test_review_allows_the_same_group_in_a_year_that_does_not_overlap(self):
        self._license(self.annual, License.Status.EXPIRED, year=2025)
        report = self._review("LTF-EX-0001,Annual,2026,2026-01-01,2026-12-31,pending")
        self.assertNotIn("overlapping_license", self._row(report)["codes"])
        self.assertEqual(self._row(report)["status"], "ok")

    def test_review_blocks_a_duration_overlap_across_years(self):
        self._license(
            self.semi,
            License.Status.ACTIVE,
            year=2025,
            start=date(2025, 6, 1),
            end=date(2026, 5, 31),
        )
        report = self._review("LTF-EX-0001,Annual,2026,2026-01-01,2026-12-31,pending")
        self.assertIn("overlapping_license", self._row(report)["codes"])

    def test_review_leaves_an_expired_licence_and_allows_a_new_pending_row(self):
        expired = self._license(self.annual, License.Status.EXPIRED)
        report = self._review("LTF-EX-0001,Semi,2026,2026-01-01,2026-12-31,pending")
        self.assertNotIn("overlapping_license", self._row(report)["codes"])
        expired.refresh_from_db()
        self.assertEqual(expired.status, License.Status.EXPIRED)

    def test_review_allows_an_expired_import_row_beside_an_active_licence(self):
        self._license(self.annual, License.Status.ACTIVE)
        report = self._review("LTF-EX-0001,Semi,2026,2026-01-01,2026-12-31,expired")
        self.assertNotIn("overlapping_license", self._row(report)["codes"])

    def test_review_blocks_two_same_type_rows_in_the_file(self):
        report = self._review(
            "LTF-EX-0001,Annual,2025,2025-06-01,2026-05-31,pending",
            "LTF-EX-0001,Annual,2026,2026-01-01,2026-12-31,pending",
        )
        self.assertIn("overlapping_license", self._row(report, 2)["codes"])
        self.assertIn("overlapping_license", self._row(report, 3)["codes"])

    def test_review_refuses_two_identical_licence_rows_in_the_file(self):
        report = self._review(
            "LTF-EX-0001,Annual,2026,2026-01-01,2026-12-31,pending",
            "LTF-EX-0001,Annual,2026,2026-01-01,2026-12-31,pending",
        )
        self.assertEqual(self._row(report, 2)["status"], "error")
        self.assertEqual(self._row(report, 3)["status"], "error")

    def test_review_blocks_two_same_group_types_in_the_file(self):
        report = self._review(
            "LTF-EX-0001,Annual,2026,2026-01-01,2026-12-31,pending",
            "LTF-EX-0001,Semi,2026,2026-01-01,2026-12-31,active",
        )
        self.assertIn("overlapping_license", self._row(report, 2)["codes"])
        self.assertIn("overlapping_license", self._row(report, 3)["codes"])

    def test_review_allows_two_different_groups_in_the_file(self):
        report = self._review(
            "LTF-EX-0001,Annual,2026,2026-01-01,2026-12-31,pending",
            "LTF-EX-0001,Recreation,2026,2026-01-01,2026-12-31,pending",
        )
        self.assertNotIn("overlapping_license", self._row(report, 2)["codes"])
        self.assertNotIn("overlapping_license", self._row(report, 3)["codes"])

    def test_review_blocks_same_group_rows_for_a_member_created_in_the_file(self):
        members = (
            "member_ref,last_name,first_name\n"
            "m-0002,EXAMPLE,Noor\n"
        ).encode()
        licences = _licence_csv(
            "m-0002,Annual,2026,2026-01-01,2026-12-31,pending",
            "m-0002,Semi,2026,2026-01-01,2026-12-31,pending",
        )
        parsed_members = parse_upload(members, "csv", csv_sheet="members")
        parsed_licences = parse_upload(licences, "csv", csv_sheet="licences")
        parsed = {
            "sheets": parsed_members["sheets"] + parsed_licences["sheets"],
            "unmatched": [],
            "warnings": [],
            "numbers_included": False,
        }
        report = check_upload(parsed, self.club.id, {})
        licence_rows = [row for row in report["rows"] if row["sheet"] == "licences"]
        self.assertEqual(len(licence_rows), 2)
        self.assertTrue(all("overlapping_license" in row["codes"] for row in licence_rows))

    def _batch(self):
        upload = ClubDataImportUpload.objects.create(
            club=self.club,
            requested_by=self.admin,
            stored=ContentFile(b"licences", name="licences.csv"),
            original_name="licences.csv",
            file_format="csv",
        )
        return ClubDataImportBatch.objects.create(
            club=self.club, upload=upload, requested_by=self.admin
        )

    def test_commit_does_not_save_an_overlapping_pending_licence(self):
        existing = self._license(self.annual, License.Status.PENDING)
        parsed = parse_upload(
            _licence_csv("LTF-EX-0001,Semi,2026,2026-01-01,2026-12-31,pending"),
            "csv",
            csv_sheet="licences",
        )
        _report, decisions = review_upload(parsed, self.club.id, {})
        for item in decisions:
            item["codes"] = [code for code in item["codes"] if code != "overlapping_license"]
        batch = self._batch()
        apply_decisions(self.club.id, decisions, batch)
        self.assertEqual(License.objects.filter(member=self.member).count(), 1)
        self.assertEqual(License.objects.get(pk=existing.pk).license_type_id, self.annual.id)
        self.assertEqual(batch.late_errors[0]["code"], "overlapping_license")

    def test_commit_does_not_hit_the_active_group_constraint(self):
        self._license(self.annual, License.Status.ACTIVE)
        parsed = parse_upload(
            _licence_csv("LTF-EX-0001,Semi,2026,2026-01-01,2026-12-31,active"),
            "csv",
            csv_sheet="licences",
        )
        _report, decisions = review_upload(parsed, self.club.id, {})
        for item in decisions:
            item["codes"] = [code for code in item["codes"] if code != "overlapping_license"]
        batch = self._batch()
        apply_decisions(self.club.id, decisions, batch)
        self.assertEqual(
            License.objects.filter(member=self.member, status=License.Status.ACTIVE).count(),
            1,
        )
        self.assertEqual(batch.late_errors[0]["code"], "overlapping_license")

    def test_commit_saves_a_licence_in_a_different_exclusivity_group(self):
        self._license(self.annual, License.Status.ACTIVE)
        parsed = parse_upload(
            _licence_csv("LTF-EX-0001,Recreation,2026,2026-01-01,2026-12-31,pending"),
            "csv",
            csv_sheet="licences",
        )
        _report, decisions = review_upload(parsed, self.club.id, {})
        batch = self._batch()
        apply_decisions(self.club.id, decisions, batch)
        self.assertTrue(
            License.objects.filter(
                member=self.member, license_type=self.recreation, status=License.Status.PENDING
            ).exists()
        )
        self.assertEqual(batch.late_errors, [])

    def test_commit_saves_the_second_of_two_within_file_rows_only_when_groups_differ(self):
        parsed = parse_upload(
            _licence_csv(
                "LTF-EX-0001,Annual,2026,2026-01-01,2026-12-31,pending",
                "LTF-EX-0001,Recreation,2026,2026-01-01,2026-12-31,pending",
            ),
            "csv",
            csv_sheet="licences",
        )
        _report, decisions = review_upload(parsed, self.club.id, {})
        batch = self._batch()
        apply_decisions(self.club.id, decisions, batch)
        self.assertEqual(License.objects.filter(member=self.member).count(), 2)

    @override_settings(CELERY_TASK_ALWAYS_EAGER=True, CELERY_TASK_EAGER_PROPAGATES=True)
    def test_http_commit_refuses_an_overlapping_licence_file(self):
        self._license(self.semi, License.Status.ACTIVE)
        self.client.force_authenticate(user=self.admin)
        from django.core.files.uploadedfile import SimpleUploadedFile

        uploaded = SimpleUploadedFile(
            "licences.csv",
            _licence_csv("LTF-EX-0001,Annual,2026,2026-01-01,2026-12-31,pending"),
            content_type="text/csv",
        )
        stored = self.client.post(
            "/api/club-data/import/",
            {"file": uploaded, "csv_sheet": "licences"},
            format="multipart",
            **self.header,
        )
        self.assertEqual(stored.status_code, 201, stored.content[:400])
        checked = self.client.post(
            f"/api/club-data/import/{stored.data['id']}/check/",
            {"mapping": {}, "actions": {}, "csv_sheet": "licences"},
            format="json",
            **self.header,
        )
        self.assertEqual(checked.status_code, 200, checked.content[:500])
        self.assertIn("overlapping_license", checked.data["rows"][0]["codes"])
        refused = self.client.post(
            f"/api/club-data/import/{stored.data['id']}/commit/",
            {"mapping": {}, "csv_sheet": "licences"},
            format="json",
            **self.header,
        )
        self.assertEqual(refused.status_code, 400)
        self.assertEqual(License.objects.filter(member=self.member).count(), 1)
