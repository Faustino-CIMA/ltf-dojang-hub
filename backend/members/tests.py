from io import BytesIO
import json
import shutil
import tempfile
from datetime import date
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.utils import ProgrammingError
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient
from PIL import Image

from accounts.models import User
from clubs.models import Club
from licenses.card_rendering import resolve_published_standard_card_version
from licenses.models import (
    CardFormatPreset,
    CardTemplate,
    CardTemplateVersion,
    License,
    LicenseHistoryEvent,
    LicenseType,
    PaperProfile,
)

from .models import GradePromotionHistory, Member, MemberLicenseIdCounter
from .services import add_grade_promotion, delete_grade_promotion, generate_next_ltf_license_id


class MemberApiTests(TestCase):
    def setUp(self):
        self.media_root = tempfile.mkdtemp()
        self.media_override = override_settings(MEDIA_ROOT=self.media_root)
        self.media_override.enable()
        self.client = APIClient()
        self.ltf_admin = User.objects.create_user(
            username="ltfadmin",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.club_admin = User.objects.create_user(
            username="clubadmin",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.member_user = User.objects.create_user(
            username="member",
            password="pass12345",
            role=User.Roles.MEMBER,
        )
        self.finance_user = User.objects.create_user(
            username="finance",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
        )
        self.coach_user = User.objects.create_user(
            username="coach",
            password="pass12345",
            role=User.Roles.COACH,
        )

        self.club = Club.objects.create(
            name="Central Club",
            city="Luxembourg",
            address="10 Center Rd",
            created_by=self.ltf_admin,
        )
        self.club.admins.add(self.club_admin, self.coach_user)

        self.member = Member.objects.create(
            user=self.member_user,
            club=self.club,
            first_name="Mia",
            last_name="Lee",
        )
        self.inactive_member = Member.objects.create(
            club=self.club,
            first_name="Noah",
            last_name="Gray",
            is_active=False,
        )
        self.license_type = LicenseType.objects.create(
            name="Members Annual",
            code="members-annual",
        )

    def tearDown(self):
        self.media_override.disable()
        shutil.rmtree(self.media_root, ignore_errors=True)
        super().tearDown()

    def _make_test_image(
        self,
        name: str,
        *,
        width: int = 1400,
        height: int = 1800,
        image_format: str = "JPEG",
    ) -> SimpleUploadedFile:
        image = Image.new("RGB", (width, height), color=(200, 200, 200))
        payload = BytesIO()
        image.save(payload, format=image_format)
        payload.seek(0)
        content_type = "image/png" if image_format.upper() == "PNG" else "image/jpeg"
        return SimpleUploadedFile(name, payload.getvalue(), content_type=content_type)

    def test_member_sees_own_profile(self):
        self.client.force_authenticate(user=self.member_user)
        response = self.client.get("/api/members/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)

    def test_club_admin_sees_club_members(self):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.get("/api/members/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 2)

    def test_member_detail_includes_current_pending_license(self):
        License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=2026,
            status=License.Status.PENDING,
        )
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.get(f"/api/members/{self.member.id}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        current_licenses = response.data["current_licenses"]
        self.assertEqual(len(current_licenses), 1)
        self.assertEqual(current_licenses[0]["status"], License.Status.PENDING)
        self.assertEqual(current_licenses[0]["year"], 2026)
        self.assertEqual(current_licenses[0]["license_type_name"], self.license_type.name)

    def test_coach_sees_club_members(self):
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.get("/api/members/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

    def test_ltf_admin_only_sees_active_members(self):
        self.client.force_authenticate(user=self.ltf_admin)
        response = self.client.get("/api/members/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = {row["id"] for row in response.data}
        self.assertIn(self.member.id, ids)
        self.assertNotIn(self.inactive_member.id, ids)

    def test_ltf_admin_can_filter_members_by_issue(self):
        licensed_member = Member.objects.create(
            club=self.club,
            first_name="Pat",
            last_name="Licensed",
            ltf_licenseid="LTF-900",
            is_active=True,
        )
        License.objects.create(
            member=licensed_member,
            club=self.club,
            license_type=self.license_type,
            year=2026,
            status=License.Status.ACTIVE,
        )
        pending_member = Member.objects.create(
            club=self.club,
            first_name="Quinn",
            last_name="Pending",
            ltf_licenseid="LTF-901",
            is_active=True,
        )
        License.objects.create(
            member=pending_member,
            club=self.club,
            license_type=self.license_type,
            year=2026,
            status=License.Status.PENDING,
        )
        self.client.force_authenticate(user=self.ltf_admin)

        no_license = self.client.get("/api/members/", {"issue": "no_valid_license"})
        self.assertEqual(no_license.status_code, status.HTTP_200_OK)
        no_license_ids = {row["id"] for row in no_license.data}
        self.assertEqual(no_license_ids, {self.member.id})

        missing_id = self.client.get("/api/members/", {"issue": "missing_ltf_licenseid"})
        self.assertEqual(missing_id.status_code, status.HTTP_200_OK)
        missing_ids = {row["id"] for row in missing_id.data}
        self.assertEqual(missing_ids, {self.member.id})
        self.assertNotIn(self.inactive_member.id, missing_ids)

    def test_ltf_finance_only_sees_active_members(self):
        self.client.force_authenticate(user=self.finance_user)
        response = self.client.get("/api/members/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = {row["id"] for row in response.data}
        self.assertIn(self.member.id, ids)
        self.assertNotIn(self.inactive_member.id, ids)

    def test_ltf_admin_inactive_filter_returns_inactive_members(self):
        self.client.force_authenticate(user=self.ltf_admin)
        response = self.client.get("/api/members/", {"is_active": "false"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = {row["id"] for row in response.data}
        self.assertEqual(ids, {self.inactive_member.id})

        active = self.client.get("/api/members/", {"is_active": "true"})
        active_ids = {row["id"] for row in active.data}
        self.assertIn(self.member.id, active_ids)
        self.assertNotIn(self.inactive_member.id, active_ids)

    def test_ltf_admin_cannot_access_inactive_member_detail(self):
        self.client.force_authenticate(user=self.ltf_admin)
        response = self.client.get(f"/api/members/{self.inactive_member.id}/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_ltf_finance_cannot_access_inactive_member_detail(self):
        self.client.force_authenticate(user=self.finance_user)
        response = self.client.get(f"/api/members/{self.inactive_member.id}/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_ltf_admin_cannot_create_member(self):
        self.client.force_authenticate(user=self.ltf_admin)
        response = self.client.post(
            "/api/members/",
            {
                "club": self.club.id,
                "first_name": "Ari",
                "last_name": "Kim",
                "sex": "M",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_club_admin_create_member_auto_generates_ltf_licenseid_with_prefix(self):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            "/api/members/",
            {
                "club": self.club.id,
                "first_name": "Ari",
                "last_name": "Kim",
                "sex": "M",
                "ltf_license_prefix": "LUX",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        created_id = response.data["id"]
        created_member = Member.objects.get(id=created_id)
        self.assertEqual(created_member.ltf_licenseid, "")
        self.assertEqual(created_member.belt_rank, "10th Kup")
        self.assertEqual(response.data["ltf_licenseid"], "")

    def test_club_admin_create_member_auto_generates_ltf_licenseid_with_default_prefix(self):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            "/api/members/",
            {
                "club": self.club.id,
                "first_name": "Iris",
                "last_name": "Cole",
                "sex": "F",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        created_member = Member.objects.get(id=response.data["id"])
        self.assertEqual(created_member.ltf_licenseid, "")
        self.assertEqual(created_member.belt_rank, "10th Kup")
        self.assertEqual(response.data["ltf_licenseid"], "")

    def test_club_admin_create_member_falls_back_when_counter_table_missing(self):
        self.client.force_authenticate(user=self.club_admin)
        with patch(
            "members.services.MemberLicenseIdCounter.objects.select_for_update",
            side_effect=ProgrammingError("relation does not exist"),
        ):
            response = self.client.post(
                "/api/members/",
                {
                    "club": self.club.id,
                    "first_name": "Lina",
                    "last_name": "Vale",
                    "sex": "F",
                    "ltf_license_prefix": "LTF",
                },
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        created_member = Member.objects.get(id=response.data["id"])
        self.assertEqual(created_member.ltf_licenseid, "")

    def test_first_licence_request_assigns_the_next_id_and_keeps_it(self):
        from decimal import Decimal

        from licenses.serializers import OrderCreateSerializer

        self.client.force_authenticate(user=self.club_admin)
        created = self.client.post(
            "/api/members/",
            {"club": self.club.id, "first_name": "No", "last_name": "Number", "sex": "M"},
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        member = Member.objects.get(id=created.data["id"])
        self.assertEqual(member.ltf_licenseid, "")
        Member.objects.create(club=self.club, first_name="Imported", last_name="High", ltf_licenseid="LTF-0019")
        OrderCreateSerializer(context={"request": created.wsgi_request}).create(
            {
                "club": self.club,
                "member": member,
                "currency": "EUR",
                "tax_total": Decimal("0.00"),
                "items": [
                    {
                        "license_type": self.license_type,
                        "year": timezone.localdate().year,
                        "price_snapshot": Decimal("10.00"),
                        "quantity": 1,
                    }
                ],
            }
        )
        member.refresh_from_db()
        self.assertEqual(member.ltf_licenseid, "LTF-0020")
        from members.services import ensure_ltf_license_id

        self.assertEqual(ensure_ltf_license_id(member), "LTF-0020")

    @patch("members.serializers._new_member_needs_ssn", return_value=True)
    def test_club_management_create_stores_a_valid_ssn_and_does_not_echo_it(self, _needed):
        from clubmgmt.models import MemberRecord

        from members.test_verification import _open_grace

        _open_grace(self.club_admin)
        self.client.force_authenticate(user=self.club_admin)
        missing = self.client.post(
            "/api/members/",
            {"club": self.club.id, "first_name": "Ada", "last_name": "NoSsn", "sex": "F"},
            format="json",
        )
        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("social_security_number", missing.data)
        bad = self.client.post(
            "/api/members/",
            {
                "club": self.club.id,
                "first_name": "Ada",
                "last_name": "BadSsn",
                "sex": "F",
                "social_security_number": "123",
            },
            format="json",
        )
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)
        created = self.client.post(
            "/api/members/",
            {
                "club": self.club.id,
                "first_name": "Ada",
                "last_name": "WithSsn",
                "sex": "F",
                "social_security_number": "1971100213046",
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertNotIn("social_security_number", created.data)
        self.assertNotIn("1971100213046", json.dumps(created.data))
        record = MemberRecord.objects.get(member_id=created.data["id"])
        self.assertEqual(record.social_security_number, "1971100213046")
        self.assertEqual(record.joined_at, timezone.localdate())

    @patch("members.serializers._new_member_needs_ssn", return_value=False)
    def test_manual_add_keeps_an_explicit_join_date(self, _needed):
        from clubmgmt.models import MemberRecord

        from members.test_verification import _open_grace

        _open_grace(self.club_admin)
        self.client.force_authenticate(user=self.club_admin)
        created = self.client.post(
            "/api/members/",
            {
                "club": self.club.id,
                "first_name": "Ada",
                "last_name": "Dated",
                "sex": "F",
                "joined_at": "2020-09-01",
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        record = MemberRecord.objects.get(member_id=created.data["id"])
        self.assertEqual(record.joined_at.isoformat(), "2020-09-01")

    @patch("members.serializers._new_member_needs_ssn", return_value=False)
    def test_create_stores_an_optional_ssn_when_club_management_is_off(self, _needed):
        from clubmgmt.models import MemberRecord

        from members.test_verification import _open_grace

        _open_grace(self.club_admin)
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            "/api/members/",
            {
                "club": self.club.id,
                "first_name": "Ada",
                "last_name": "Plain",
                "sex": "F",
                "social_security_number": "1971100213046",
                "social_security_country": "LU",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertNotIn("1971100213046", json.dumps(response.data))
        record = MemberRecord.objects.get(member_id=response.data["id"])
        self.assertEqual(record.social_security_number, "1971100213046")

    def test_generated_ltf_licenseid_follows_the_highest_existing_number(self):
        Member.objects.create(club=self.club, first_name="Low", last_name="Id", ltf_licenseid="LTF-0007")
        Member.objects.create(club=self.club, first_name="High", last_name="Id", ltf_licenseid="LTF-0042")
        MemberLicenseIdCounter.objects.create(prefix="LTF", next_value=3)
        generated = generate_next_ltf_license_id(prefix="LTF")
        self.assertEqual(generated, "LTF-0043")
        Member.objects.create(club=self.club, first_name="Next", last_name="Id", ltf_licenseid=generated)
        again = generate_next_ltf_license_id(prefix="LTF")
        self.assertEqual(again, "LTF-0044")

    def test_generated_ltf_licenseid_skips_imported_gaps_and_a_cleared_number(self):
        Member.objects.create(club=self.club, first_name="Imported", last_name="Gap", ltf_licenseid="LTF-0010")
        MemberLicenseIdCounter.objects.create(prefix="LTF", next_value=1)
        issued = generate_next_ltf_license_id(prefix="LTF")
        self.assertEqual(issued, "LTF-0011")
        holder = Member.objects.create(club=self.club, first_name="Issued", last_name="High", ltf_licenseid=issued)
        holder.ltf_licenseid = ""
        holder.save(update_fields=["ltf_licenseid", "updated_at"])
        self.assertEqual(generate_next_ltf_license_id(prefix="LTF"), "LTF-0012")
        self.assertGreaterEqual(MemberLicenseIdCounter.objects.get(prefix="LTF").next_value, 13)

    def test_generated_ltf_licenseid_is_not_reused_after_the_holder_is_deleted(self):
        Member.objects.create(club=self.club, first_name="Imported", last_name="Gap", ltf_licenseid="LTF-0010")
        MemberLicenseIdCounter.objects.create(prefix="LTF", next_value=1)
        issued = generate_next_ltf_license_id(prefix="LTF")
        holder = Member.objects.create(club=self.club, first_name="Issued", last_name="High", ltf_licenseid=issued)
        holder.delete()
        self.assertEqual(generate_next_ltf_license_id(prefix="LTF"), "LTF-0012")
        from members.services import _bump_ltf_counter_after_prefix_rewrite

        before = MemberLicenseIdCounter.objects.get(prefix="LTF").next_value
        _bump_ltf_counter_after_prefix_rewrite(["LTF-0003"])
        self.assertGreaterEqual(MemberLicenseIdCounter.objects.get(prefix="LTF").next_value, before)

    def test_generated_ltf_licenseid_skips_existing_six_digit_equivalent(self):
        Member.objects.create(
            club=self.club,
            first_name="Old",
            last_name="Serial",
            ltf_licenseid="LTF-000001",
        )
        generated = generate_next_ltf_license_id(prefix="LTF")
        self.assertEqual(generated, "LTF-0002")

    def test_member_create_rejects_duplicate_wt_licenseid(self):
        self.member.wt_licenseid = "WT-0001"
        self.member.save(update_fields=["wt_licenseid", "updated_at"])
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            "/api/members/",
            {
                "club": self.club.id,
                "first_name": "Nina",
                "last_name": "Park",
                "sex": "F",
                "wt_licenseid": "wt-0001",
                "ltf_license_prefix": "LTF",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("wt_licenseid", response.data)

    def test_wt_licenseid_is_trimmed_and_uppercased_without_changing_its_prefix(self):
        from members.test_verification import _open_grace

        _open_grace(self.club_admin)
        stored = Member.objects.create(
            club=self.club,
            first_name="Lea",
            last_name="Keller",
            sex="F",
            wt_licenseid=" lux-1234 ",
            ltf_licenseid=" ltf-0007 ",
        )
        self.assertEqual(stored.wt_licenseid, "LUX-1234")
        self.assertEqual(stored.ltf_licenseid, "LTF-0007")
        stored.wt_licenseid = " lux-99 "
        stored.save(update_fields=["wt_licenseid", "updated_at"])
        stored.refresh_from_db()
        self.assertEqual(stored.wt_licenseid, "LUX-99")

        self.client.force_authenticate(user=self.club_admin)
        created = self.client.post(
            "/api/members/",
            {
                "club": self.club.id,
                "first_name": "Noa",
                "last_name": "Keller",
                "sex": "M",
                "wt_licenseid": " lux-555 ",
                "ltf_licenseid": " ltf-0008 ",
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        self.assertEqual(created.data["wt_licenseid"], "LUX-555")
        self.assertEqual(created.data["ltf_licenseid"], "")

        clash = Member(
            club=self.club,
            first_name="Ida",
            last_name="Keller",
            sex="F",
            wt_licenseid=" lux-99 ",
        )
        with self.assertRaises(ValidationError):
            clash.full_clean()

    def test_member_create_rejects_wt_licenseid_that_differs_only_by_case_or_space(self):
        from members.test_verification import _open_grace

        _open_grace(self.club_admin)
        self.member.wt_licenseid = "LUX-1234"
        self.member.save(update_fields=["wt_licenseid", "updated_at"])
        self.client.force_authenticate(user=self.club_admin)
        for variant in ("lux-1234", " LUX-1234 "):
            response = self.client.post(
                "/api/members/",
                {
                    "club": self.club.id,
                    "first_name": "Nina",
                    "last_name": "Park",
                    "sex": "F",
                    "wt_licenseid": variant,
                },
                format="json",
            )
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST, response.data)
            self.assertIn("wt_licenseid", response.data)
            self.assertNotIn("IntegrityError", json.dumps(response.data))

    def test_a_typed_ltf_license_id_is_ignored_on_create_and_update(self):
        from members.test_verification import _open_grace

        _open_grace(self.club_admin)
        self.member.ltf_licenseid = "LTF-0042"
        self.member.save(update_fields=["ltf_licenseid", "updated_at"])
        self.client.force_authenticate(user=self.club_admin)
        created = self.client.post(
            "/api/members/",
            {
                "club": self.club.id,
                "first_name": "Nina",
                "last_name": "Park",
                "sex": "F",
                "ltf_licenseid": "LTF-9999",
                "wt_licenseid": " lux-8 ",
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        self.assertEqual(created.data["ltf_licenseid"], "")
        self.assertEqual(created.data["wt_licenseid"], "LUX-8")
        self.assertEqual(Member.objects.get(pk=self.member.pk).ltf_licenseid, "LTF-0042")
        updated = self.client.patch(
            f"/api/members/{self.member.id}/",
            {"ltf_licenseid": "LTF-0001", "wt_licenseid": " wt-42 "},
            format="json",
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK, updated.data)
        self.member.refresh_from_db()
        self.assertEqual(self.member.ltf_licenseid, "LTF-0042")
        self.assertEqual(self.member.wt_licenseid, "WT-42")

    def test_ltf_admin_cannot_update_member(self):
        self.client.force_authenticate(user=self.ltf_admin)
        response = self.client.patch(
            f"/api/members/{self.member.id}/",
            {"belt_rank": "3rd Dan"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_ltf_admin_cannot_delete_member(self):
        self.client.force_authenticate(user=self.ltf_admin)
        response = self.client.delete(f"/api/members/{self.member.id}/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_ltf_admin_cannot_promote_grade(self):
        self.client.force_authenticate(user=self.ltf_admin)
        response = self.client.post(
            f"/api/members/{self.member.id}/promote-grade/",
            {"to_grade": "2nd Dan"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_ltf_admin_cannot_upload_profile_picture(self):
        self.member_user.give_consent()
        self.client.force_authenticate(user=self.ltf_admin)
        response = self.client.post(
            f"/api/members/{self.member.id}/profile-picture/",
            {
                "processed_image": self._make_test_image("processed.jpg"),
                "photo_consent_confirmed": "true",
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_coach_can_patch_belt_rank(self):
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.patch(
            f"/api/members/{self.member.id}/",
            {"belt_rank": "2nd Dan"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.member.refresh_from_db()
        self.assertEqual(self.member.belt_rank, "2nd Dan")

    def test_coach_cannot_patch_non_belt_fields(self):
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.patch(
            f"/api/members/{self.member.id}/",
            {"first_name": "Updated"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.member.refresh_from_db()
        self.assertEqual(self.member.first_name, "Mia")

    def test_coach_cannot_toggle_member_status(self):
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.patch(
            f"/api/members/{self.member.id}/",
            {"is_active": False},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.member.refresh_from_db()
        self.assertTrue(self.member.is_active)

    def test_canonicalize_license_role_accepts_mixed_casing(self):
        self.assertEqual(Member.canonicalize_license_role("athlete"), "Athlete")
        self.assertEqual(Member.canonicalize_license_role("ATHLETE"), "Athlete")
        self.assertEqual(Member.canonicalize_license_role(" Athlete "), "Athlete")
        self.assertEqual(Member.canonicalize_license_role("physiotherapist"), "Physiotherapist")
        self.assertEqual(Member.canonicalize_license_role(""), "")
        self.assertEqual(Member.canonicalize_license_role("InvalidRole"), "")

    def test_member_save_stores_capitalized_license_roles(self):
        self.member.primary_license_role = "athlete"
        self.member.secondary_license_role = "COACH"
        self.member.save()
        self.member.refresh_from_db()
        self.assertEqual(self.member.primary_license_role, "Athlete")
        self.assertEqual(self.member.secondary_license_role, "Coach")

    def test_club_admin_can_patch_member_license_roles(self):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.patch(
            f"/api/members/{self.member.id}/",
            {
                "primary_license_role": "athlete",
                "secondary_license_role": "coach",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.member.refresh_from_db()
        self.assertEqual(self.member.primary_license_role, "Athlete")
        self.assertEqual(self.member.secondary_license_role, "Coach")

    def test_club_admin_can_patch_member_with_new_license_roles(self):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.patch(
            f"/api/members/{self.member.id}/",
            {
                "primary_license_role": "volunteer",
                "secondary_license_role": "staff",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.member.refresh_from_db()
        self.assertEqual(self.member.primary_license_role, "Volunteer")
        self.assertEqual(self.member.secondary_license_role, "Staff")

    def test_member_update_rejects_secondary_role_without_primary(self):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.patch(
            f"/api/members/{self.member.id}/",
            {"secondary_license_role": "coach"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("secondary_license_role", response.data)

    def test_member_update_rejects_duplicate_primary_secondary_roles(self):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.patch(
            f"/api/members/{self.member.id}/",
            {
                "primary_license_role": "coach",
                "secondary_license_role": "coach",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("secondary_license_role", response.data)

    def test_coach_cannot_patch_member_license_roles(self):
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.patch(
            f"/api/members/{self.member.id}/",
            {"primary_license_role": "athlete"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.member.refresh_from_db()
        self.assertEqual(self.member.primary_license_role, "")

    def test_coach_cannot_create_member(self):
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.post(
            "/api/members/",
            {
                "club": self.club.id,
                "first_name": "Ari",
                "last_name": "Kim",
                "sex": "M",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_coach_cannot_delete_member(self):
        self.client.force_authenticate(user=self.coach_user)
        response = self.client.delete(f"/api/members/{self.member.id}/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_promote_grade_creates_history_and_syncs_member(self):
        self.member_user.give_consent()
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            f"/api/members/{self.member.id}/promote-grade/",
            {
                "to_grade": "2nd Dan",
                "promotion_date": "2026-06-01",
                "notes": "Strong exam",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.member.refresh_from_db()
        self.assertEqual(self.member.belt_rank, "2nd Dan")
        self.assertEqual(GradePromotionHistory.objects.filter(member=self.member).count(), 1)

    def test_promote_grade_stores_created_by(self):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            f"/api/members/{self.member.id}/promote-grade/",
            {
                "to_grade": "3rd Dan",
                "promotion_date": "2026-07-01",
                "created_by": "LTF",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["created_by"], "LTF")

    def test_update_grade_history(self):
        self.client.force_authenticate(user=self.club_admin)
        create_response = self.client.post(
            f"/api/members/{self.member.id}/promote-grade/",
            {"to_grade": "2nd Dan", "created_by": "Club"},
            format="json",
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        history_id = create_response.data["id"]
        update_response = self.client.patch(
            f"/api/members/{self.member.id}/grade-history/{history_id}/",
            {"to_grade": "3rd Dan", "created_by": "Other Federation"},
            format="json",
        )
        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.assertEqual(update_response.data["to_grade"], "3rd Dan")
        self.assertEqual(update_response.data["created_by"], "Other Federation")
        self.member.refresh_from_db()
        self.assertEqual(self.member.belt_rank, "3rd Dan")

    def test_promote_grade_rejects_unofficial_grade(self):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            f"/api/members/{self.member.id}/promote-grade/",
            {"to_grade": "DAN 1"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("to_grade", response.data)
        self.member.refresh_from_db()
        self.assertNotEqual(self.member.belt_rank, "DAN 1")

    def test_delete_grade_history_resyncs_member_belt_rank(self):
        self.client.force_authenticate(user=self.club_admin)
        first = self.client.post(
            f"/api/members/{self.member.id}/promote-grade/",
            {"to_grade": "2nd Dan", "promotion_date": "2026-06-01"},
            format="json",
        )
        second = self.client.post(
            f"/api/members/{self.member.id}/promote-grade/",
            {"to_grade": "3rd Dan", "promotion_date": "2026-07-01"},
            format="json",
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)
        delete_response = self.client.delete(
            f"/api/members/{self.member.id}/grade-history/{second.data['id']}/"
        )
        self.assertEqual(delete_response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(
            GradePromotionHistory.objects.filter(id=second.data["id"]).exists()
        )
        self.member.refresh_from_db()
        self.assertEqual(self.member.belt_rank, "2nd Dan")

    def test_delete_last_grade_history_clears_member_belt_rank(self):
        self.client.force_authenticate(user=self.club_admin)
        create_response = self.client.post(
            f"/api/members/{self.member.id}/promote-grade/",
            {"to_grade": "2nd Dan"},
            format="json",
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        delete_response = self.client.delete(
            f"/api/members/{self.member.id}/grade-history/{create_response.data['id']}/"
        )
        self.assertEqual(delete_response.status_code, status.HTTP_204_NO_CONTENT)
        self.member.refresh_from_db()
        self.assertEqual(self.member.belt_rank, "")

    def test_ltf_admin_cannot_delete_grade_history(self):
        self.client.force_authenticate(user=self.club_admin)
        create_response = self.client.post(
            f"/api/members/{self.member.id}/promote-grade/",
            {"to_grade": "2nd Dan"},
            format="json",
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        self.client.force_authenticate(user=self.ltf_admin)
        response = self.client.delete(
            f"/api/members/{self.member.id}/grade-history/{create_response.data['id']}/"
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_member_update_rejects_unofficial_belt_rank(self):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.patch(
            f"/api/members/{self.member.id}/",
            {"belt_rank": "DAN 1"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("belt_rank", response.data)

    def test_member_can_view_own_history(self):
        license_record = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=2026,
            status=License.Status.PENDING,
        )
        LicenseHistoryEvent.objects.create(
            member=self.member,
            license=license_record,
            club=self.club,
            event_type=LicenseHistoryEvent.EventType.ISSUED,
            license_year=license_record.year,
            status_after=license_record.status,
            club_name_snapshot=self.club.name,
        )
        add_grade_promotion(self.member, to_grade="1st Dan", actor=self.club_admin)

        self.client.force_authenticate(user=self.member_user)
        response = self.client.get(f"/api/members/{self.member.id}/history/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["license_history"]), 1)
        self.assertEqual(len(response.data["grade_history"]), 1)

    def test_license_history_returns_current_status_after_expiry(self):
        license_record = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=2026,
            status=License.Status.ACTIVE,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
        )
        LicenseHistoryEvent.objects.create(
            member=self.member,
            license=license_record,
            club=self.club,
            event_type=LicenseHistoryEvent.EventType.ISSUED,
            event_at=timezone.now(),
            license_year=license_record.year,
            status_after=License.Status.ACTIVE,
            club_name_snapshot=self.club.name,
        )
        license_record.status = License.Status.EXPIRED
        license_record.save(update_fields=["status", "updated_at"])
        LicenseHistoryEvent.objects.create(
            member=self.member,
            license=license_record,
            club=self.club,
            event_type=LicenseHistoryEvent.EventType.EXPIRED,
            license_year=license_record.year,
            status_before=License.Status.ACTIVE,
            status_after=License.Status.EXPIRED,
            club_name_snapshot=self.club.name,
        )

        self.client.force_authenticate(user=self.club_admin)
        response = self.client.get(f"/api/members/{self.member.id}/license-history/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)
        for row in response.data:
            self.assertEqual(row["license"], license_record.id)
            self.assertEqual(row["license_status"], License.Status.EXPIRED)
            self.assertEqual(row["display_status"], License.Status.EXPIRED)
            self.assertEqual(row["license_start_date"], "2026-01-01")
            self.assertEqual(row["license_end_date"], "2026-12-31")
        active_event = next(row for row in response.data if row["status_after"] == License.Status.ACTIVE)
        self.assertEqual(active_event["license_status"], License.Status.EXPIRED)

        history = self.client.get(f"/api/members/{self.member.id}/history/")
        self.assertEqual(history.status_code, status.HTTP_200_OK)
        self.assertTrue(history.data["license_history"])
        self.assertEqual(history.data["license_history"][0]["license_status"], License.Status.EXPIRED)

    def test_license_history_returns_suspended_status(self):
        license_record = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=2027,
            status=License.Status.SUSPENDED,
        )
        LicenseHistoryEvent.objects.create(
            member=self.member,
            license=license_record,
            club=self.club,
            event_type=LicenseHistoryEvent.EventType.ISSUED,
            license_year=license_record.year,
            status_after=License.Status.ACTIVE,
            club_name_snapshot=self.club.name,
        )
        LicenseHistoryEvent.objects.create(
            member=self.member,
            license=license_record,
            club=self.club,
            event_type=LicenseHistoryEvent.EventType.STATUS_CHANGED,
            license_year=license_record.year,
            status_before=License.Status.ACTIVE,
            status_after=License.Status.SUSPENDED,
            club_name_snapshot=self.club.name,
        )

        self.client.force_authenticate(user=self.club_admin)
        response = self.client.get(f"/api/members/{self.member.id}/history/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["license_history"]), 2)
        for row in response.data["license_history"]:
            self.assertEqual(row["license_status"], License.Status.SUSPENDED)
            self.assertEqual(row["display_status"], License.Status.SUSPENDED)

    def test_finance_history_only_financial_events(self):
        license_record = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=2026,
            status=License.Status.PENDING,
        )
        LicenseHistoryEvent.objects.create(
            member=self.member,
            license=license_record,
            club=self.club,
            event_type=LicenseHistoryEvent.EventType.ISSUED,
            license_year=license_record.year,
            status_after=license_record.status,
            club_name_snapshot=self.club.name,
        )
        order_license = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=2027,
            status=License.Status.PENDING,
        )
        from licenses.models import Order

        order = Order.objects.create(club=self.club, member=self.member)
        LicenseHistoryEvent.objects.create(
            member=self.member,
            license=order_license,
            club=self.club,
            order=order,
            event_type=LicenseHistoryEvent.EventType.ISSUED,
            license_year=order_license.year,
            status_after=order_license.status,
            club_name_snapshot=self.club.name,
        )

        self.client.force_authenticate(user=self.finance_user)
        response = self.client.get(f"/api/members/{self.member.id}/license-history/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_finance_cannot_view_grade_history(self):
        self.client.force_authenticate(user=self.finance_user)
        response = self.client.get(f"/api/members/{self.member.id}/grade-history/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_member_upload_profile_picture_success(self):
        self.member_user.give_consent()
        self.client.force_authenticate(user=self.member_user)
        response = self.client.post(
            f"/api/members/{self.member.id}/profile-picture/",
            {
                "processed_image": self._make_test_image("processed.jpg"),
                "original_image": self._make_test_image("original.jpg"),
                "photo_edit_metadata": json.dumps({"source": "tests"}),
                "photo_consent_confirmed": "true",
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["has_profile_picture"])

        get_response = self.client.get(f"/api/members/{self.member.id}/profile-picture/")
        self.assertEqual(get_response.status_code, status.HTTP_200_OK)
        self.assertTrue(get_response.data["has_profile_picture"])

        detail_response = self.client.get(f"/api/members/{self.member.id}/")
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        self.assertIn(
            f"/api/members/{self.member.id}/profile-picture/processed/",
            str(detail_response.data["profile_picture_url"]),
        )
        self.assertIn(
            f"/api/members/{self.member.id}/profile-picture/thumbnail/",
            str(detail_response.data["profile_picture_thumbnail_url"]),
        )

    def test_profile_picture_upload_tolerates_optional_storage_failures(self):
        from django.db.models.fields.files import FieldFile

        self.member_user.give_consent()
        self.client.force_authenticate(user=self.member_user)

        original_save = FieldFile.save

        def flaky_save(field_file, name, content, save=True):
            if field_file.field.name in {
                "profile_picture_original",
                "profile_picture_thumbnail",
            }:
                raise OSError("simulated optional storage failure")
            return original_save(field_file, name, content, save=save)

        with patch.object(FieldFile, "save", autospec=True, side_effect=flaky_save):
            response = self.client.post(
                f"/api/members/{self.member.id}/profile-picture/",
                {
                    "processed_image": self._make_test_image("processed.jpg"),
                    "original_image": self._make_test_image("original.jpg"),
                    "photo_edit_metadata": json.dumps({"source": "tests"}),
                    "photo_consent_confirmed": "true",
                },
                format="multipart",
            )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.member.refresh_from_db()
        self.assertTrue(bool(self.member.profile_picture_processed))
        self.assertFalse(bool(self.member.profile_picture_original))
        self.assertFalse(bool(self.member.profile_picture_thumbnail))
        self.assertTrue(self.member.photo_edit_metadata.get("original_storage_skipped"))
        self.assertTrue(self.member.photo_edit_metadata.get("thumbnail_storage_skipped"))

    def test_profile_picture_upload_requires_checkbox_consent(self):
        self.member_user.give_consent()
        self.client.force_authenticate(user=self.member_user)
        response = self.client.post(
            f"/api/members/{self.member.id}/profile-picture/",
            {
                "processed_image": self._make_test_image("processed.jpg"),
                "photo_consent_confirmed": "false",
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_profile_picture_upload_allows_photo_consent_without_account_gdpr(self):
        self.assertFalse(self.member_user.consent_given)
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post(
            f"/api/members/{self.member.id}/profile-picture/",
            {
                "processed_image": self._make_test_image("processed.jpg"),
                "photo_consent_confirmed": "true",
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.member.refresh_from_db()
        self.assertTrue(bool(self.member.profile_picture_processed))
        self.assertIsNotNone(self.member.photo_consent_attested_at)
        self.assertEqual(self.member.photo_consent_attested_by_id, self.club_admin.id)

    def test_profile_picture_upload_rejects_too_small_resolution(self):
        self.member_user.give_consent()
        self.client.force_authenticate(user=self.member_user)
        response = self.client.post(
            f"/api/members/{self.member.id}/profile-picture/",
            {
                "processed_image": self._make_test_image(
                    "tiny.jpg", width=200, height=300
                ),
                "photo_consent_confirmed": "true",
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_finance_cannot_upload_profile_picture(self):
        self.member_user.give_consent()
        self.client.force_authenticate(user=self.finance_user)
        response = self.client.post(
            f"/api/members/{self.member.id}/profile-picture/",
            {
                "processed_image": self._make_test_image("processed.jpg"),
                "photo_consent_confirmed": "true",
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_club_admin_can_delete_member_profile_picture(self):
        self.member_user.give_consent()
        self.client.force_authenticate(user=self.club_admin)
        upload_response = self.client.post(
            f"/api/members/{self.member.id}/profile-picture/",
            {
                "processed_image": self._make_test_image("processed.jpg"),
                "photo_consent_confirmed": "true",
            },
            format="multipart",
        )
        self.assertEqual(upload_response.status_code, status.HTTP_201_CREATED)

        delete_response = self.client.delete(f"/api/members/{self.member.id}/profile-picture/")
        self.assertEqual(delete_response.status_code, status.HTTP_204_NO_CONTENT)
        self.member.refresh_from_db()
        self.assertFalse(self.member.profile_picture_processed)
        self.assertFalse(self.member.profile_picture_thumbnail)

    def test_profile_picture_download_returns_file(self):
        self.member_user.give_consent()
        self.client.force_authenticate(user=self.member_user)
        upload_response = self.client.post(
            f"/api/members/{self.member.id}/profile-picture/",
            {
                "processed_image": self._make_test_image("processed.jpg"),
                "photo_consent_confirmed": "true",
            },
            format="multipart",
        )
        self.assertEqual(upload_response.status_code, status.HTTP_201_CREATED)

        download_response = self.client.get(
            f"/api/members/{self.member.id}/profile-picture/download/"
        )
        self.assertEqual(download_response.status_code, status.HTTP_200_OK)
        self.assertIn("attachment", download_response.get("Content-Disposition", ""))

    def test_profile_picture_processed_and_thumbnail_endpoints_return_files(self):
        self.member_user.give_consent()
        self.client.force_authenticate(user=self.member_user)
        upload_response = self.client.post(
            f"/api/members/{self.member.id}/profile-picture/",
            {
                "processed_image": self._make_test_image("processed.jpg"),
                "photo_consent_confirmed": "true",
            },
            format="multipart",
        )
        self.assertEqual(upload_response.status_code, status.HTTP_201_CREATED)

        processed_response = self.client.get(
            f"/api/members/{self.member.id}/profile-picture/processed/"
        )
        self.assertEqual(processed_response.status_code, status.HTTP_200_OK)
        self.assertTrue(
            str(processed_response.get("Content-Type", "")).startswith("image/")
        )
        self.assertNotIn(
            "attachment", str(processed_response.get("Content-Disposition", "")).lower()
        )

        thumbnail_response = self.client.get(
            f"/api/members/{self.member.id}/profile-picture/thumbnail/"
        )
        self.assertEqual(thumbnail_response.status_code, status.HTTP_200_OK)
        self.assertTrue(
            str(thumbnail_response.get("Content-Type", "")).startswith("image/")
        )

    def test_member_list_orders_by_last_name_then_first_name(self):
        Member.objects.create(
            club=self.club,
            first_name="Zoe",
            last_name="Adams",
            is_active=True,
        )
        Member.objects.create(
            club=self.club,
            first_name="Amy",
            last_name="Adams",
            is_active=True,
        )
        self.client.force_authenticate(user=self.club_admin)

        ascending = self.client.get("/api/members/", {"ordering": "name"})
        self.assertEqual(ascending.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [(row["last_name"], row["first_name"]) for row in ascending.data],
            [("ADAMS", "Amy"), ("ADAMS", "Zoe"), ("GRAY", "Noah"), ("LEE", "Mia")],
        )

        descending = self.client.get("/api/members/", {"ordering": "-name"})
        self.assertEqual(
            [(row["last_name"], row["first_name"]) for row in descending.data],
            [("LEE", "Mia"), ("GRAY", "Noah"), ("ADAMS", "Zoe"), ("ADAMS", "Amy")],
        )

        ignored = self.client.get("/api/members/", {"ordering": "not-a-column"})
        self.assertEqual(ignored.status_code, status.HTTP_200_OK)
        self.assertEqual(ignored.data[0]["last_name"], "ADAMS")

    def test_license_list_orders_by_member_name_across_pages(self):
        early = Member.objects.create(
            club=self.club,
            first_name="Amy",
            last_name="Adams",
            is_active=True,
        )
        License.objects.create(
            member=early,
            club=self.club,
            license_type=self.license_type,
            year=2024,
            status=License.Status.ACTIVE,
        )
        License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=2026,
            status=License.Status.ACTIVE,
        )
        self.client.force_authenticate(user=self.club_admin)

        by_member = self.client.get("/api/licenses/", {"ordering": "member", "page": 1, "page_size": 1})
        self.assertEqual(by_member.status_code, status.HTTP_200_OK)
        self.assertEqual(by_member.data["count"], 2)
        self.assertEqual(by_member.data["results"][0]["member"], early.id)

        by_year = self.client.get("/api/licenses/", {"ordering": "-year"})
        self.assertEqual([row["year"] for row in by_year.data], [2026, 2024])


class GradePromotionModelTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="ltf-admin-grade",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.club = Club.objects.create(
            name="Dojang",
            city="Luxembourg",
            address="Main Road",
            created_by=self.admin,
        )
        self.member = Member.objects.create(
            club=self.club,
            first_name="Yuna",
            last_name="Kim",
            belt_rank="8th Kup",
        )

    def test_grade_history_allows_updates(self):
        history = add_grade_promotion(self.member, to_grade="7th Kup", actor=self.admin)
        history.to_grade = "6th Kup"
        history.created_by = "Club"
        history.save()
        history.refresh_from_db()
        self.assertEqual(history.to_grade, "6th Kup")
        self.assertEqual(history.created_by, "Club")

    def test_grade_history_still_blocks_direct_delete(self):
        history = add_grade_promotion(self.member, to_grade="7th Kup", actor=self.admin)
        with self.assertRaises(ValidationError):
            history.delete()

    def test_delete_grade_promotion_service_removes_entry(self):
        first = add_grade_promotion(self.member, to_grade="7th Kup", actor=self.admin)
        second = add_grade_promotion(self.member, to_grade="6th Kup", actor=self.admin)
        delete_grade_promotion(second)
        self.assertFalse(GradePromotionHistory.objects.filter(id=second.id).exists())
        self.assertTrue(GradePromotionHistory.objects.filter(id=first.id).exists())
        self.member.refresh_from_db()
        self.assertEqual(self.member.belt_rank, "7th Kup")

    def test_grade_history_must_be_chronological(self):
        add_grade_promotion(self.member, to_grade="7th Kup", actor=self.admin)
        with self.assertRaises(ValidationError):
            add_grade_promotion(
                self.member,
                to_grade="6th Kup",
                actor=self.admin,
                promotion_date=date(2000, 1, 1),
            )


class MemberImportTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.ltf_admin = User.objects.create_user(
            username="ltfadmin",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.club_admin = User.objects.create_user(
            username="clubadmin",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.club = Club.objects.create(
            name="North Club",
            city="Luxembourg",
            address="12 North Rd",
            created_by=self.ltf_admin,
        )
        self.club.admins.add(self.club_admin)

    def test_preview_requires_club_id(self):
        self.client.force_authenticate(user=self.club_admin)
        csv_data = "first_name,last_name\nAna,Ng\n"
        file_obj = BytesIO(csv_data.encode("utf-8"))
        file_obj.name = "members.csv"
        response = self.client.post(
            "/api/imports/members/preview/",
            {"file": file_obj},
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_preview_club_admin_restricted(self):
        self.client.force_authenticate(user=self.club_admin)
        csv_data = "first_name,last_name\nAna,Ng\n"
        file_obj = BytesIO(csv_data.encode("utf-8"))
        file_obj.name = "members.csv"
        response = self.client.post(
            "/api/imports/members/preview/",
            {"file": file_obj, "club_id": self.club.id},
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("headers", response.data)

    def test_confirm_creates_members(self):
        self.client.force_authenticate(user=self.ltf_admin)
        csv_data = "first_name,last_name,date_of_birth\nAna,Ng,2000-01-01\n"
        file_obj = BytesIO(csv_data.encode("utf-8"))
        file_obj.name = "members.csv"
        mapping = {
            "first_name": "first_name",
            "last_name": "last_name",
            "date_of_birth": "date_of_birth",
        }
        response = self.client.post(
            "/api/imports/members/confirm/",
            {
                "file": file_obj,
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Member.objects.count(), 1)

    def test_confirm_stores_dotted_month_first_and_excel_dates(self):
        self.client.force_authenticate(user=self.ltf_admin)
        cases = (
            ("DD.MM.YYYY", "14.03.2015", date(2015, 3, 14), "Ana"),
            ("MM/DD/YYYY", "03/14/2016", date(2016, 3, 14), "Ben"),
            ("EXCEL", "36526", date(2000, 1, 1), "Cam"),
        )
        for date_format, raw, expected, first_name in cases:
            with self.subTest(date_format=date_format):
                csv_data = f"first_name,last_name,date_of_birth\n{first_name},Ng,{raw}\n"
                file_obj = BytesIO(csv_data.encode("utf-8"))
                file_obj.name = f"members-{date_format}.csv"
                response = self.client.post(
                    "/api/imports/members/confirm/",
                    {
                        "file": file_obj,
                        "mapping": json.dumps(
                            {
                                "first_name": "first_name",
                                "last_name": "last_name",
                                "date_of_birth": "date_of_birth",
                            }
                        ),
                        "club_id": self.club.id,
                        "date_format": date_format,
                    },
                    format="multipart",
                )
                self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
                self.assertEqual(response.data["created"], 1)
                member = Member.objects.get(first_name=first_name)
                self.assertEqual(member.date_of_birth, expected)

    def test_confirm_create_only_skips_existing_ltf_licenseid(self):
        Member.objects.create(
            club=self.club,
            first_name="Existing",
            last_name="Member",
            ltf_licenseid="LTF-000777",
        )
        self.client.force_authenticate(user=self.ltf_admin)
        csv_data = "first_name,last_name,ltf_id\nAna,Ng,LTF-000777\n"
        file_obj = BytesIO(csv_data.encode("utf-8"))
        file_obj.name = "members_duplicate_ltf.csv"
        mapping = {
            "first_name": "first_name",
            "last_name": "last_name",
            "ltf_licenseid": "ltf_id",
        }
        response = self.client.post(
            "/api/imports/members/confirm/",
            {
                "file": file_obj,
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["created"], 0)
        self.assertEqual(response.data["updated"], 0)
        self.assertEqual(response.data["skipped"], 1)
        self.assertEqual(response.data["errors"], [])
        self.assertEqual(Member.objects.count(), 1)
        existing = Member.objects.get(ltf_licenseid="LTF-000777")
        self.assertEqual(existing.first_name, "Existing")

    def test_preview_reports_invalid_license_role(self):
        self.client.force_authenticate(user=self.ltf_admin)
        csv_data = "first_name,last_name,primary_role\nAna,Ng,InvalidRole\n"
        file_obj = BytesIO(csv_data.encode("utf-8"))
        file_obj.name = "members_invalid_roles.csv"
        mapping = {
            "first_name": "first_name",
            "last_name": "last_name",
            "primary_license_role": "primary_role",
        }
        response = self.client.post(
            "/api/imports/members/preview/",
            {
                "file": file_obj,
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["rows"]), 1)
        row = response.data["rows"][0]
        self.assertEqual(row["errors"], [])
        self.assertEqual(row["data"]["primary_license_role"], "")
        self.assertEqual(row["issues"], [])

    def test_preview_names_gender_and_duplicate_and_ignores_trainer(self):
        Member.objects.create(
            club=self.club,
            first_name="Existing",
            last_name="Member",
            ltf_licenseid="LTF-000777",
        )
        self.client.force_authenticate(user=self.ltf_admin)
        csv_data = "first_name,last_name,primary_role,secondary_role,sex,ltf_id\nAna,Ng,Trainer,Athlete,Homme,\nBen,Kay,Coach,,Robot,\nCara,Ng,Athlete,,Female,LTF-000777\n"
        file_obj = BytesIO(csv_data.encode("utf-8"))
        file_obj.name = "members_reasons.csv"
        mapping = {
            "first_name": "first_name",
            "last_name": "last_name",
            "primary_license_role": "primary_role",
            "secondary_license_role": "secondary_role",
            "sex": "sex",
            "ltf_licenseid": "ltf_id",
        }
        response = self.client.post(
            "/api/imports/members/preview/",
            {"file": file_obj, "mapping": json.dumps(mapping), "club_id": self.club.id},
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        ana, ben, cara = response.data["rows"]
        self.assertEqual(ana["data"]["primary_license_role"], "Athlete")
        self.assertEqual(ana["data"]["secondary_license_role"], "")
        self.assertEqual(ana["data"]["sex"], "M")
        self.assertEqual(ana["errors"], [])
        self.assertEqual(ben["errors"], ["sex must be Male or Female"])
        self.assertEqual(ben["issues"], [{"code": "gender", "value": "Robot"}])
        self.assertEqual(cara["errors"], [])
        duplicate = next(item for item in cara["issues"] if item["code"] == "duplicate")
        self.assertIn("MEMBER", duplicate["name"])
        self.assertEqual(duplicate["id"], "LTF-000777")

    def test_preview_canonicalizes_lowercase_license_roles(self):
        self.client.force_authenticate(user=self.ltf_admin)
        csv_data = "first_name,last_name,primary_role,secondary_role\nAna,Ng,athlete,coach\n"
        file_obj = BytesIO(csv_data.encode("utf-8"))
        file_obj.name = "members_lowercase_roles.csv"
        mapping = {
            "first_name": "first_name",
            "last_name": "last_name",
            "primary_license_role": "primary_role",
            "secondary_license_role": "secondary_role",
        }
        response = self.client.post(
            "/api/imports/members/preview/",
            {
                "file": file_obj,
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        row = response.data["rows"][0]
        self.assertEqual(row["data"]["primary_license_role"], "Athlete")
        self.assertEqual(row["data"]["secondary_license_role"], "Coach")
        self.assertEqual(row["errors"], [])

    def test_confirm_creates_members_with_license_roles(self):
        self.client.force_authenticate(user=self.ltf_admin)
        csv_data = "first_name,last_name,primary_role,secondary_role\nAna,Ng,Athlete,Coach\n"
        file_obj = BytesIO(csv_data.encode("utf-8"))
        file_obj.name = "members_roles.csv"
        mapping = {
            "first_name": "first_name",
            "last_name": "last_name",
            "primary_license_role": "primary_role",
            "secondary_license_role": "secondary_role",
        }
        response = self.client.post(
            "/api/imports/members/confirm/",
            {
                "file": file_obj,
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        created = Member.objects.get(first_name="Ana", last_name="NG")
        self.assertEqual(created.primary_license_role, "Athlete")
        self.assertEqual(created.secondary_license_role, "Coach")

    def test_confirm_creates_members_with_new_license_roles(self):
        self.client.force_authenticate(user=self.ltf_admin)
        csv_data = "first_name,last_name,primary_role,secondary_role\nBen,Kay,volunteer,media\n"
        file_obj = BytesIO(csv_data.encode("utf-8"))
        file_obj.name = "members_roles_new.csv"
        mapping = {
            "first_name": "first_name",
            "last_name": "last_name",
            "primary_license_role": "primary_role",
            "secondary_license_role": "secondary_role",
        }
        response = self.client.post(
            "/api/imports/members/confirm/",
            {
                "file": file_obj,
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        created = Member.objects.get(first_name="Ben", last_name="KAY")
        self.assertEqual(created.primary_license_role, "Volunteer")
        self.assertEqual(created.secondary_license_role, "Media")

    def test_confirm_applies_row_overrides_for_invalid_csv_roles(self):
        self.client.force_authenticate(user=self.ltf_admin)
        csv_data = "first_name,last_name,primary_role,secondary_role\nAna,Ng,BadRole,AlsoBad\n"
        file_obj = BytesIO(csv_data.encode("utf-8"))
        file_obj.name = "members_invalid_roles_override.csv"
        mapping = {
            "first_name": "first_name",
            "last_name": "last_name",
            "primary_license_role": "primary_role",
            "secondary_license_role": "secondary_role",
        }
        row_overrides = {
            "1": {
                "primary_license_role": "athlete",
                "secondary_license_role": "coach",
            }
        }
        response = self.client.post(
            "/api/imports/members/confirm/",
            {
                "file": file_obj,
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
                "actions": json.dumps([{"row_index": 1, "action": "create"}]),
                "row_overrides": json.dumps(row_overrides),
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["created"], 1)
        self.assertEqual(response.data["errors"], [])
        created = Member.objects.get(first_name="Ana", last_name="NG")
        self.assertEqual(created.primary_license_role, "Athlete")
        self.assertEqual(created.secondary_license_role, "Coach")

    def test_confirm_applies_row_overrides_array_payload(self):
        self.client.force_authenticate(user=self.ltf_admin)
        csv_data = "first_name,last_name,primary_role,secondary_role\nBen,Kay,Athlete,BadSecondary\n"
        file_obj = BytesIO(csv_data.encode("utf-8"))
        file_obj.name = "members_invalid_secondary_override.csv"
        mapping = {
            "first_name": "first_name",
            "last_name": "last_name",
            "primary_license_role": "primary_role",
            "secondary_license_role": "secondary_role",
        }
        row_overrides = [
            {
                "row_index": 1,
                "primary_license_role": "athlete",
                "secondary_license_role": "",
            }
        ]
        response = self.client.post(
            "/api/imports/members/confirm/",
            {
                "file": file_obj,
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
                "actions": json.dumps([{"row_index": 1, "action": "create"}]),
                "row_overrides": json.dumps(row_overrides),
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["created"], 1)
        self.assertEqual(response.data["errors"], [])
        created = Member.objects.get(first_name="Ben", last_name="KAY")
        self.assertEqual(created.primary_license_role, "Athlete")
        self.assertEqual(created.secondary_license_role, "")

    def test_import_rewrites_ltf_prefix_when_enabled_and_leaves_wt_untouched(self):
        from clubs.models import FederationProfile

        FederationProfile.objects.create(pk=1, rewrite_lux_prefix_on_member_import=True)
        self.client.force_authenticate(user=self.club_admin)
        csv_data = "first_name,last_name,member_id\nAna,Ng,LUX-000321\n"
        file_obj = BytesIO(csv_data.encode("utf-8"))
        file_obj.name = "members_prefix.csv"
        mapping = {
            "first_name": "first_name",
            "last_name": "last_name",
            "wt_licenseid": "member_id",
            "ltf_licenseid": "member_id",
        }
        preview = self.client.post(
            "/api/imports/members/preview/",
            {
                "file": file_obj,
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
            },
            format="multipart",
        )
        self.assertEqual(preview.status_code, status.HTTP_200_OK)
        self.assertTrue(preview.data["ltf_license_prefix_rewrite"]["enabled"])
        self.assertEqual(preview.data["rows"][0]["data"]["wt_licenseid"], "LUX-000321")
        self.assertEqual(preview.data["rows"][0]["data"]["ltf_licenseid"], "LTF-000321")
        self.assertEqual(preview.data["ltf_license_prefix_rewrite"]["rewritten_count"], 1)

        file_obj.seek(0)
        confirm = self.client.post(
            "/api/imports/members/confirm/",
            {
                "file": file_obj,
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
            },
            format="multipart",
        )
        self.assertEqual(confirm.status_code, status.HTTP_200_OK)
        self.assertEqual(confirm.data["created"], 1)
        member = Member.objects.get(first_name="Ana", last_name="NG")
        self.assertEqual(member.wt_licenseid, "LUX-000321")
        self.assertEqual(member.ltf_licenseid, "LTF-000321")

    def test_import_keeps_lux_prefix_when_rewrite_disabled(self):
        self.client.force_authenticate(user=self.club_admin)
        csv_data = "first_name,last_name,member_id\nAna,Ng,LUX-000321\n"
        file_obj = BytesIO(csv_data.encode("utf-8"))
        file_obj.name = "members_prefix_off.csv"
        mapping = {
            "first_name": "first_name",
            "last_name": "last_name",
            "wt_licenseid": "member_id",
            "ltf_licenseid": "member_id",
        }
        confirm = self.client.post(
            "/api/imports/members/confirm/",
            {
                "file": file_obj,
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
            },
            format="multipart",
        )
        self.assertEqual(confirm.status_code, status.HTTP_200_OK)
        self.assertFalse(confirm.data["ltf_license_prefix_rewrite"]["enabled"])
        member = Member.objects.get(first_name="Ana", last_name="NG")
        self.assertEqual(member.wt_licenseid, "LUX-000321")
        self.assertEqual(member.ltf_licenseid, "LUX-000321")

    def test_preview_without_mapping_suggests_membership_end_date(self):
        self.client.force_authenticate(user=self.ltf_admin)
        csv_data = (
            '\ufeff"Member ID","Preferred First Name","Preferred Last Name","Gender",'
            '"Date of Birth","Primary Member Role","Secondary Role","Membership End Date"\n'
            '"LUX-2583","Armand","Scholtes","Male","08/11/1973","Athlete","Staff","31/12/2025"\n'
        )
        file_obj = BytesIO(csv_data.encode("utf-8"))
        file_obj.name = "simplycompete.csv"
        response = self.client.post(
            "/api/imports/members/preview/",
            {
                "file": file_obj,
                "club_id": self.club.id,
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        suggested = response.data["suggested_mapping"]
        self.assertNotIn("membership_end_date", suggested)
        self.assertEqual(response.data["membership_end_date_header"], "Membership End Date")
        self.assertEqual(suggested["first_name"], "Preferred First Name")
        self.assertEqual(suggested["last_name"], "Preferred Last Name")
        self.assertEqual(suggested["sex"], "Gender")
        self.assertEqual(suggested["date_of_birth"], "Date of Birth")
        self.assertEqual(suggested["primary_license_role"], "Primary Member Role")
        self.assertEqual(suggested["secondary_license_role"], "Secondary Role")
        self.assertEqual(suggested["ltf_licenseid"], "Member ID")

    def test_preview_includes_membership_end_year_without_storing_or_failing(self):
        self.client.force_authenticate(user=self.ltf_admin)
        csv_data = (
            "first_name,last_name,Membership End Date\n"
            "Ana,Ng,31/12/2026\n"
            "Ben,Kay,31/12/2025\n"
        )
        file_obj = BytesIO(csv_data.encode("utf-8"))
        file_obj.name = "members_end_dates.csv"
        mapping = {
            "first_name": "first_name",
            "last_name": "last_name",
        }
        response = self.client.post(
            "/api/imports/members/preview/",
            {
                "file": file_obj,
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
                "date_format": "YYYY-MM-DD",
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        rows = response.data["rows"]
        self.assertEqual(rows[0]["data"]["membership_end_year"], 2026)
        self.assertEqual(rows[1]["data"]["membership_end_year"], 2025)
        self.assertEqual(response.data["membership_end_date_header"], "Membership End Date")
        self.assertEqual(rows[0]["errors"], [])
        self.assertEqual(rows[1]["errors"], [])

    def test_confirm_membership_year_policies_skip_and_set_active_status(self):
        self.client.force_authenticate(user=self.ltf_admin)
        csv_data = (
            "first_name,last_name,Membership End Date\n"
            "Ana,Ng,31/12/2026\n"
            "Ben,Kay,31/12/2025\n"
            "Cam,Ort,31/12/2024\n"
        )
        file_obj = BytesIO(csv_data.encode("utf-8"))
        file_obj.name = "members_year_policies.csv"
        mapping = {
            "first_name": "first_name",
            "last_name": "last_name",
        }
        policies = {
            "enabled": True,
            "years": {"2026": "active", "2025": "inactive", "2024": "skip"},
            "unknown": "skip",
        }
        response = self.client.post(
            "/api/imports/members/confirm/",
            {
                "file": file_obj,
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
                "date_format": "DD/MM/YYYY",
                "membership_year_policies": json.dumps(policies),
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["created"], 2)
        self.assertEqual(response.data["skipped"], 1)
        ana = Member.objects.get(first_name="Ana", last_name="NG")
        ben = Member.objects.get(first_name="Ben", last_name="KAY")
        self.assertTrue(ana.is_active)
        self.assertFalse(ben.is_active)
        self.assertFalse(Member.objects.filter(first_name="Cam").exists())

    def test_confirm_without_membership_policies_is_unchanged(self):
        self.client.force_authenticate(user=self.ltf_admin)
        csv_data = "first_name,last_name,Membership End Date\nAna,Ng,31/12/2025\n"
        file_obj = BytesIO(csv_data.encode("utf-8"))
        file_obj.name = "members_no_policy.csv"
        mapping = {
            "first_name": "first_name",
            "last_name": "last_name",
        }
        response = self.client.post(
            "/api/imports/members/confirm/",
            {
                "file": file_obj,
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["created"], 1)
        member = Member.objects.get(first_name="Ana", last_name="NG")
        self.assertTrue(member.is_active)

    def test_regular_import_year_policy_defaults_are_unchanged(self):
        from imports.views import default_membership_year_policy, parse_membership_end_date, parse_membership_end_year

        self.assertIsNone(parse_membership_end_date("", "DD/MM/YYYY"))
        self.assertIsNone(parse_membership_end_date("not-a-date", "DD/MM/YYYY"))
        self.assertEqual(parse_membership_end_date("31/12/2025", "DD/MM/YYYY"), date(2025, 12, 31))
        self.assertEqual(parse_membership_end_date("31/12/2026", "YYYY-MM-DD"), date(2026, 12, 31))
        self.assertEqual(parse_membership_end_date("31.12.2026", "YYYY-MM-DD"), date(2026, 12, 31))
        self.assertEqual(parse_membership_end_date("31-12-2026", "YYYY-MM-DD"), date(2026, 12, 31))
        self.assertEqual(parse_membership_end_date("2026-12-31", "DD/MM/YYYY"), date(2026, 12, 31))
        self.assertEqual(parse_membership_end_year("01/01/2026", "DD/MM/YYYY"), 2026)
        current = 2026
        self.assertEqual(default_membership_year_policy(None, current), "skip")
        self.assertEqual(default_membership_year_policy(2025, current), "skip")
        self.assertEqual(default_membership_year_policy(2026, current), "active")
        self.assertEqual(default_membership_year_policy(2027, current), "active")

        self.client.force_authenticate(user=self.ltf_admin)
        csv_data = (
            "first_name,last_name,Membership End Date\n"
            "Pia,Past,31/12/2025\n"
            "Noe,Early,01/01/2026\n"
            "Lea,Later,31/12/2027\n"
            "Gus,Blank,\n"
            "Ida,Unread,not-a-date\n"
        )
        file_obj = BytesIO(csv_data.encode("utf-8"))
        file_obj.name = "members_default_year_policy.csv"
        policies = {
            "enabled": True,
            "years": {
                "2025": default_membership_year_policy(2025, current),
                "2026": default_membership_year_policy(2026, current),
                "2027": default_membership_year_policy(2027, current),
            },
            "unknown": default_membership_year_policy(None, current),
        }
        response = self.client.post(
            "/api/imports/members/confirm/",
            {
                "file": file_obj,
                "mapping": json.dumps({"first_name": "first_name", "last_name": "last_name"}),
                "club_id": self.club.id,
                "date_format": "DD/MM/YYYY",
                "membership_year_policies": json.dumps(policies),
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["created"], 2)
        self.assertEqual(response.data["skipped"], 3)
        early = Member.objects.get(first_name="Noe", last_name="EARLY")
        later = Member.objects.get(first_name="Lea", last_name="LATER")
        self.assertTrue(early.is_active)
        self.assertTrue(later.is_active)
        self.assertFalse(Member.objects.filter(first_name="Pia").exists())
        self.assertFalse(Member.objects.filter(first_name="Gus").exists())
        self.assertFalse(Member.objects.filter(first_name="Ida").exists())

    def _member_file(self, csv_data, name="members.csv"):
        file_obj = BytesIO(csv_data.encode("utf-8"))
        file_obj.name = name
        return file_obj

    def test_preview_matches_ltf_then_wt_then_name_and_dob_in_club(self):
        other_club = Club.objects.create(name="South Club", created_by=self.ltf_admin)
        ada = Member.objects.create(
            club=self.club,
            first_name="Ada",
            last_name="Ng",
            date_of_birth=date(2000, 1, 1),
            email="ada@old.test",
            ltf_licenseid="LTF-1",
            wt_licenseid="WT-1",
        )
        ben = Member.objects.create(
            club=self.club,
            first_name="Ben",
            last_name="Kay",
            date_of_birth=date(2001, 2, 2),
            email="ben@old.test",
            wt_licenseid="WT-2",
        )
        cam = Member.objects.create(
            club=self.club,
            first_name="Cam",
            last_name="Ort",
            date_of_birth=date(2002, 3, 3),
            email="cam@old.test",
        )
        Member.objects.create(
            club=other_club,
            first_name="Nia",
            last_name="Fox",
            date_of_birth=date(1999, 9, 9),
            email="nia@old.test",
        )
        self.client.force_authenticate(user=self.ltf_admin)
        csv_data = (
            "first_name,last_name,date_of_birth,email,ltf_id,wt_id\n"
            "Renamed,Person,1990-01-01,ada@new.test,LTF-1,\n"
            "Zoe,Kay,2010-01-01,ben@new.test,,WT-2\n"
            "cam,ort,2002-03-03,cam@new.test,,\n"
            "Cam,Ort,,cam-name-only@test,,\n"
            "Nia,Fox,1999-09-09,nia@new.test,,\n"
        )
        mapping = {
            "first_name": "first_name",
            "last_name": "last_name",
            "date_of_birth": "date_of_birth",
            "email": "email",
            "ltf_licenseid": "ltf_id",
            "wt_licenseid": "wt_id",
        }
        response = self.client.post(
            "/api/imports/members/preview/",
            {
                "file": self._member_file(csv_data),
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
                "update_mode": "create_and_update",
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        rows = response.data["rows"]
        self.assertEqual(rows[0]["match_by"], "ltf_licenseid")
        self.assertEqual(rows[0]["existing_id"], ada.id)
        self.assertEqual(rows[0]["disposition"], "update")
        self.assertIn("email", rows[0]["changed_fields"])
        self.assertIn("first_name", rows[0]["changed_fields"])
        self.assertEqual(rows[1]["match_by"], "wt_licenseid")
        self.assertEqual(rows[1]["existing_id"], ben.id)
        self.assertEqual(rows[1]["disposition"], "update")
        self.assertEqual(rows[2]["match_by"], "name_dob")
        self.assertEqual(rows[2]["existing_id"], cam.id)
        self.assertEqual(rows[2]["disposition"], "update")
        self.assertEqual(rows[2]["changed_fields"], ["email"])
        self.assertEqual(rows[3]["disposition"], "create")
        self.assertIsNone(rows[3]["match_by"])
        self.assertIsNone(rows[3]["existing_id"])
        self.assertEqual(rows[4]["disposition"], "create")
        self.assertIsNone(rows[4]["existing_id"])
        self.assertEqual(response.data["summary"], {"create": 2, "update": 3, "skip": 0})

        file_obj = self._member_file(csv_data, "members-skip.csv")
        skip_preview = self.client.post(
            "/api/imports/members/preview/",
            {
                "file": file_obj,
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
                "update_mode": "create_only",
            },
            format="multipart",
        )
        self.assertEqual(skip_preview.status_code, status.HTTP_200_OK, skip_preview.data)
        skipped = skip_preview.data["rows"]
        self.assertEqual(skipped[0]["disposition"], "skip")
        self.assertEqual(skipped[0]["existing_id"], ada.id)
        self.assertEqual(skipped[0]["changed_fields"], [])
        self.assertEqual(skipped[3]["disposition"], "create")
        self.assertEqual(skipped[4]["disposition"], "create")

    def test_update_does_not_blank_unmapped_or_empty_fields(self):
        member = Member.objects.create(
            club=self.club,
            first_name="Ada",
            last_name="Ng",
            date_of_birth=date(2000, 1, 1),
            email="ada@old.test",
            belt_rank="Black",
            sex=Member.Sex.FEMALE,
            is_active=True,
            primary_license_role="Athlete",
            secondary_license_role="Coach",
            ltf_licenseid="LTF-1",
            wt_licenseid="WT-1",
        )
        self.client.force_authenticate(user=self.ltf_admin)
        csv_data = "first_name,last_name,date_of_birth,email,belt_rank,ltf_id,active\nAda,Ng,,ada@new.test,,LTF-1,\n"
        mapping = {
            "first_name": "first_name",
            "last_name": "last_name",
            "date_of_birth": "date_of_birth",
            "email": "email",
            "belt_rank": "belt_rank",
            "ltf_licenseid": "ltf_id",
            "is_active": "active",
        }
        response = self.client.post(
            "/api/imports/members/confirm/",
            {
                "file": self._member_file(csv_data),
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
                "update_mode": "create_and_update",
                "date_format": "YYYY-MM-DD",
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["updated"], 1)
        self.assertEqual(response.data["created"], 0)
        self.assertEqual(response.data["errors"], [])
        member.refresh_from_db()
        self.assertEqual(member.email, "ada@new.test")
        self.assertEqual(member.belt_rank, "Black")
        self.assertEqual(member.date_of_birth, date(2000, 1, 1))
        self.assertEqual(member.primary_license_role, "Athlete")
        self.assertEqual(member.secondary_license_role, "Coach")
        self.assertTrue(member.is_active)
        self.assertEqual(member.sex, Member.Sex.FEMALE)
        self.assertEqual(member.wt_licenseid, "WT-1")
        self.assertEqual(member.club_id, self.club.id)

        from ops.models import OpsAuditLog

        audit = OpsAuditLog.objects.get(action="member_import_update", target_id=str(member.id))
        self.assertEqual(audit.metadata["changes"]["email"]["from"], "ada@old.test")
        self.assertEqual(audit.metadata["changes"]["email"]["to"], "ada@new.test")
        self.assertNotIn("belt_rank", audit.metadata["changes"])
        self.assertNotIn("is_active", audit.metadata["changes"])
        self.assertNotIn("primary_license_role", audit.metadata["changes"])

    def test_update_keeps_club_role_and_status_unless_those_columns_are_mapped(self):
        member = Member.objects.create(
            club=self.club,
            first_name="Ada",
            last_name="Ng",
            email="ada@old.test",
            is_active=True,
            primary_license_role="Athlete",
            ltf_licenseid="LTF-9",
        )
        self.client.force_authenticate(user=self.ltf_admin)
        csv_data = (
            "first_name,last_name,email,role,active,ltf_id\n"
            "Ada,Ng,ada@new.test,Coach,false,LTF-9\n"
        )
        mapping = {
            "first_name": "first_name",
            "last_name": "last_name",
            "email": "email",
            "ltf_licenseid": "ltf_id",
            "primary_license_role": "role",
            "is_active": "active",
        }
        response = self.client.post(
            "/api/imports/members/confirm/",
            {
                "file": self._member_file(csv_data, "members-status.csv"),
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
                "update_mode": "create_and_update",
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["updated"], 1)
        member.refresh_from_db()
        self.assertEqual(member.email, "ada@new.test")
        self.assertEqual(member.primary_license_role, "Coach")
        self.assertFalse(member.is_active)
        self.assertEqual(member.club_id, self.club.id)

    def test_club_admin_cannot_update_member_from_another_club(self):
        other_club = Club.objects.create(name="South Club", created_by=self.ltf_admin)
        member = Member.objects.create(
            club=other_club,
            first_name="Nia",
            last_name="Fox",
            email="nia@old.test",
            ltf_licenseid="LTF-9",
        )
        self.client.force_authenticate(user=self.club_admin)
        csv_data = "first_name,last_name,email,ltf_id\nNia,Fox,nia@stolen.test,LTF-9\n"
        mapping = {
            "first_name": "first_name",
            "last_name": "last_name",
            "email": "email",
            "ltf_licenseid": "ltf_id",
        }
        response = self.client.post(
            "/api/imports/members/confirm/",
            {
                "file": self._member_file(csv_data, "members-other-club.csv"),
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
                "update_mode": "create_and_update",
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["updated"], 0)
        self.assertEqual(response.data["created"], 0)
        self.assertEqual(len(response.data["errors"]), 1)
        member.refresh_from_db()
        self.assertEqual(member.email, "nia@old.test")
        self.assertEqual(member.club_id, other_club.id)

        from ops.models import OpsAuditLog

        self.assertFalse(
            OpsAuditLog.objects.filter(action="member_import_update", target_id=str(member.id)).exists()
        )

        self.client.force_authenticate(user=self.ltf_admin)
        allowed = self.client.post(
            "/api/imports/members/confirm/",
            {
                "file": self._member_file(csv_data, "members-ltf-update.csv"),
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
                "update_mode": "create_and_update",
            },
            format="multipart",
        )
        self.assertEqual(allowed.status_code, status.HTTP_200_OK, allowed.data)
        self.assertEqual(allowed.data["updated"], 1)
        member.refresh_from_db()
        self.assertEqual(member.email, "nia@stolen.test")
        self.assertEqual(member.club_id, other_club.id)

    def test_update_rejects_license_id_owned_by_someone_else(self):
        ada = Member.objects.create(
            club=self.club,
            first_name="Ada",
            last_name="Ng",
            ltf_licenseid="LTF-1",
            wt_licenseid="WT-1",
            email="ada@old.test",
        )
        Member.objects.create(
            club=self.club,
            first_name="Ben",
            last_name="Kay",
            ltf_licenseid="LTF-2",
            wt_licenseid="WT-2",
        )
        self.client.force_authenticate(user=self.ltf_admin)
        csv_data = "first_name,last_name,email,ltf_id,wt_id\nAda,Ng,ada@new.test,LTF-1,WT-2\n"
        mapping = {
            "first_name": "first_name",
            "last_name": "last_name",
            "email": "email",
            "ltf_licenseid": "ltf_id",
            "wt_licenseid": "wt_id",
        }
        response = self.client.post(
            "/api/imports/members/confirm/",
            {
                "file": self._member_file(csv_data, "members-conflict.csv"),
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
                "update_mode": "create_and_update",
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["updated"], 0)
        self.assertIn("wt_licenseid must be unique", response.data["errors"][0]["errors"])
        ada.refresh_from_db()
        self.assertEqual(ada.email, "ada@old.test")
        self.assertEqual(ada.wt_licenseid, "WT-1")

    def test_import_trims_a_wt_license_id_and_does_not_rewrite_its_prefix(self):
        from clubs.models import FederationProfile

        FederationProfile.objects.create(pk=1, rewrite_lux_prefix_on_member_import=True)
        self.client.force_authenticate(user=self.ltf_admin)
        csv_data = "first_name,last_name,member_id\nLea,Keller, lux-1234 \n"
        file_obj = BytesIO(csv_data.encode("utf-8"))
        file_obj.name = "members-wt-space.csv"
        mapping = {
            "first_name": "first_name",
            "last_name": "last_name",
            "wt_licenseid": "member_id",
            "ltf_licenseid": "member_id",
        }
        response = self.client.post(
            "/api/imports/members/confirm/",
            {
                "file": file_obj,
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["created"], 1)
        member = Member.objects.get(first_name="Lea", last_name="KELLER")
        self.assertEqual(member.wt_licenseid, "LUX-1234")
        self.assertEqual(member.ltf_licenseid, "LTF-1234")

    def test_import_rejects_a_wt_license_id_that_differs_only_by_space(self):
        Member.objects.create(
            club=self.club,
            first_name="Ada",
            last_name="Ng",
            ltf_licenseid="LTF-1",
            wt_licenseid="WT-1",
            email="ada@old.test",
        )
        Member.objects.create(
            club=self.club,
            first_name="Ben",
            last_name="Kay",
            ltf_licenseid="LTF-2",
            wt_licenseid="WT-2",
        )
        self.client.force_authenticate(user=self.ltf_admin)
        csv_data = "first_name,last_name,email,ltf_id,wt_id\nAda,Ng,ada@new.test,LTF-1, WT-2 \n"
        mapping = {
            "first_name": "first_name",
            "last_name": "last_name",
            "email": "email",
            "ltf_licenseid": "ltf_id",
            "wt_licenseid": "wt_id",
        }
        response = self.client.post(
            "/api/imports/members/confirm/",
            {
                "file": self._member_file(csv_data, "members-wt-space-conflict.csv"),
                "mapping": json.dumps(mapping),
                "club_id": self.club.id,
                "update_mode": "create_and_update",
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["updated"], 0)
        self.assertIn("wt_licenseid must be unique", response.data["errors"][0]["errors"])


class LtfLicensePrefixRewriteTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.ltf_admin = User.objects.create_user(
            username="prefixadmin",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.club_admin = User.objects.create_user(
            username="prefixclub",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.club = Club.objects.create(name="Prefix Club", created_by=self.ltf_admin)
        self.club.admins.add(self.club_admin)
        self._open_mfa(self.ltf_admin, self.club_admin)

    def _open_mfa(self, *users):
        from accounts.mfa import get_policy
        from accounts.models import StaffMfaGrace

        policy = get_policy()
        if policy is not None:
            policy.shipped_on = timezone.localdate()
            policy.grace_days = 14
            policy.save(update_fields=["shipped_on", "grace_days"])
        StaffMfaGrace.objects.filter(user_id__in=[user.id for user in users]).delete()

    def test_club_admin_cannot_enable_import_rewrite(self):
        from clubs.models import FederationProfile

        FederationProfile.objects.create(pk=1, rewrite_lux_prefix_on_member_import=False)
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.patch(
            "/api/federation-profile/",
            {"rewrite_lux_prefix_on_member_import": True},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_ltf_admin_can_rewrite_existing_ltf_ids_and_skip_conflicts(self):
        Member.objects.create(
            club=self.club,
            first_name="Mia",
            last_name="Lux",
            wt_licenseid="LUX-000111",
            ltf_licenseid="LUX-000111",
        )
        Member.objects.create(
            club=self.club,
            first_name="Leo",
            last_name="Taken",
            wt_licenseid="LUX-000222",
            ltf_licenseid="LTF-000111",
        )
        Member.objects.create(
            club=self.club,
            first_name="Noa",
            last_name="Ok",
            wt_licenseid="LUX-000333",
            ltf_licenseid="LUX-000333",
        )
        self.client.force_authenticate(user=self.ltf_admin)
        preview = self.client.get("/api/members/ltf-license-prefix-rewrite/")
        self.assertEqual(preview.status_code, status.HTTP_200_OK)
        self.assertEqual(preview.data["candidate_count"], 1)
        self.assertEqual(preview.data["conflict_count"], 1)

        apply_response = self.client.post("/api/members/ltf-license-prefix-rewrite/")
        self.assertEqual(apply_response.status_code, status.HTTP_200_OK)
        self.assertEqual(apply_response.data["rewritten"], 1)
        mia = Member.objects.get(first_name="Mia")
        leo = Member.objects.get(first_name="Leo")
        noa = Member.objects.get(first_name="Noa")
        self.assertEqual(mia.ltf_licenseid, "LUX-000111")
        self.assertEqual(mia.wt_licenseid, "LUX-000111")
        self.assertEqual(leo.ltf_licenseid, "LTF-000111")
        self.assertEqual(noa.ltf_licenseid, "LTF-000333")
        self.assertEqual(noa.wt_licenseid, "LUX-000333")

    def test_club_admin_cannot_rewrite_existing_ltf_ids(self):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.post("/api/members/ltf-license-prefix-rewrite/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_ltf_finance_can_preview_and_apply_the_prefix_rewrite(self):
        from clubs.models import FederationProfile

        finance = User.objects.create_user(
            username="prefixfinance",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
        )
        self._open_mfa(finance)
        FederationProfile.objects.create(pk=1, rewrite_lux_prefix_on_member_import=False)
        self.client.force_authenticate(user=finance)
        preview = self.client.get("/api/members/ltf-license-prefix-rewrite/")
        self.assertEqual(preview.status_code, status.HTTP_200_OK)
        saved = self.client.patch(
            "/api/federation-profile/",
            {"rewrite_lux_prefix_on_member_import": True},
            format="json",
        )
        self.assertEqual(saved.status_code, status.HTTP_200_OK, saved.data)
        self.assertTrue(saved.data["rewrite_lux_prefix_on_member_import"])
        blocked = self.client.patch(
            "/api/federation-profile/",
            {"name": "Other federation"},
            format="json",
        )
        self.assertEqual(blocked.status_code, status.HTTP_403_FORBIDDEN)


@override_settings(
    RESEND_API_KEY="replace-me",
    MAILERS={"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}},
)
class MemberTransferApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.ltf_admin = User.objects.create_user(
            username="transfer-ltf",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
            email="ltf.transfer@example.com",
        )
        self.source_admin = User.objects.create_user(
            username="source-admin",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
            email="source.admin@example.com",
        )
        self.dest_admin = User.objects.create_user(
            username="dest-admin",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
            email="dest.admin@example.com",
        )
        self.source_club = Club.objects.create(
            name="Source Club",
            city="Luxembourg",
            created_by=self.ltf_admin,
        )
        self.dest_club = Club.objects.create(
            name="Dest Club",
            city="Esch",
            created_by=self.ltf_admin,
        )
        self.source_club.admins.add(self.source_admin)
        self.dest_club.admins.add(self.dest_admin)
        self.athlete = Member.objects.create(
            club=self.source_club,
            first_name="Alex",
            last_name="Moved",
            email="alex.moved@example.com",
        )
        self.license_type = LicenseType.objects.create(name="Transfer Paid", code="transfer-paid")
        self.license = License.objects.create(
            member=self.athlete,
            club=self.source_club,
            license_type=self.license_type,
            year=2026,
            status=License.Status.ACTIVE,
        )

    def test_club_admin_can_create_free_transfer_and_destination_completes_it(self):
        self.client.force_authenticate(user=self.source_admin)
        from django.core import mail
        from django.test import override_settings

        with override_settings(
            RESEND_API_KEY="replace-me",
            MAILERS={"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}},
        ):
            created = self.client.post(
                "/api/member-transfers/",
                {
                    "member_id": self.athlete.id,
                    "to_club_id": self.dest_club.id,
                    "fee_amount": "0",
                    "note": "Please take Alex.",
                    "locale": "en",
                },
                format="json",
            )
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["status"], "pending")
        self.assertFalse(created.data["has_fee"])
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("dest.admin@example.com", mail.outbox[0].to)

        transfer_id = created.data["id"]
        self.client.force_authenticate(user=self.dest_admin)
        with override_settings(
            RESEND_API_KEY="replace-me",
            MAILERS={"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}},
        ):
            accepted = self.client.post(
                f"/api/member-transfers/{transfer_id}/accept/",
                {"locale": "en"},
                format="json",
            )
        self.assertEqual(accepted.status_code, 200)
        self.assertEqual(accepted.data["status"], "completed")
        self.athlete.refresh_from_db()
        self.license.refresh_from_db()
        self.assertEqual(self.athlete.club_id, self.dest_club.id)
        self.assertEqual(self.license.club_id, self.dest_club.id)

    def test_fee_transfer_notifies_ltf_admin(self):
        self.client.force_authenticate(user=self.source_admin)
        from django.core import mail
        from django.test import override_settings

        with override_settings(
            RESEND_API_KEY="replace-me",
            MAILERS={"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}},
        ):
            created = self.client.post(
                "/api/member-transfers/",
                {
                    "member_id": self.athlete.id,
                    "to_club_id": self.dest_club.id,
                    "fee_amount": "150.00",
                    "locale": "en",
                },
                format="json",
            )
        self.assertEqual(created.status_code, 201)
        self.assertTrue(created.data["has_fee"])
        self.assertTrue(created.data["ltf_notified"])
        recipients = [address for message in mail.outbox for address in message.to]
        self.assertIn("dest.admin@example.com", recipients)
        self.assertIn("ltf.transfer@example.com", recipients)

    def test_cannot_transfer_source_club_admin(self):
        admin_member = Member.objects.create(
            user=self.source_admin,
            club=self.source_club,
            first_name="Source",
            last_name="Admin",
        )
        self.client.force_authenticate(user=self.source_admin)
        response = self.client.post(
            "/api/member-transfers/",
            {"member_id": admin_member.id, "to_club_id": self.dest_club.id},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["detail"], "member_is_club_admin")

    def test_destination_can_message_and_source_can_cancel(self):
        self.client.force_authenticate(user=self.source_admin)
        created = self.client.post(
            "/api/member-transfers/",
            {"member_id": self.athlete.id, "to_club_id": self.dest_club.id},
            format="json",
        )
        transfer_id = created.data["id"]
        self.client.force_authenticate(user=self.dest_admin)
        messaged = self.client.post(
            f"/api/member-transfers/{transfer_id}/messages/",
            {"body": "Can we make this free?"},
            format="json",
        )
        self.assertEqual(messaged.status_code, 201)
        self.assertEqual(len(messaged.data["messages"]), 1)
        self.client.force_authenticate(user=self.source_admin)
        cancelled = self.client.post(f"/api/member-transfers/{transfer_id}/cancel/", {}, format="json")
        self.assertEqual(cancelled.status_code, 200)
        self.assertEqual(cancelled.data["status"], "cancelled")
        self.athlete.refresh_from_db()
        self.assertEqual(self.athlete.club_id, self.source_club.id)

    def _complete_transfer(self, from_admin, to_admin, to_club):
        self.client.force_authenticate(user=from_admin)
        created = self.client.post(
            "/api/member-transfers/",
            {"member_id": self.athlete.id, "to_club_id": to_club.id, "fee_amount": "0"},
            format="json",
        )
        self.assertEqual(created.status_code, 201)
        self.client.force_authenticate(user=to_admin)
        accepted = self.client.post(
            f"/api/member-transfers/{created.data['id']}/accept/",
            {},
            format="json",
        )
        self.assertEqual(accepted.status_code, 200)
        return accepted.data

    def test_completed_transfer_sets_joined_at_to_the_arrival_day(self):
        from datetime import date

        from clubmgmt.models import MemberRecord

        MemberRecord.objects.create(member=self.athlete, joined_at=date(2019, 3, 4))
        self._complete_transfer(self.source_admin, self.dest_admin, self.dest_club)
        self.athlete.refresh_from_db()
        record = MemberRecord.objects.get(member=self.athlete)
        self.assertEqual(self.athlete.club_id, self.dest_club.id)
        self.assertEqual(record.joined_at, timezone.localdate())

    def test_member_keeps_completed_transfer_history_and_can_be_flagged(self):
        from clubs.models import FederationProfile

        third_admin = User.objects.create_user(
            username="third-admin",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        third_club = Club.objects.create(name="Third Club", created_by=self.ltf_admin)
        third_club.admins.add(third_admin)

        self._complete_transfer(self.source_admin, self.dest_admin, self.dest_club)
        self._complete_transfer(self.dest_admin, third_admin, third_club)

        self.client.force_authenticate(user=self.ltf_admin)
        history = self.client.get(f"/api/members/{self.athlete.id}/club-transfers/")
        self.assertEqual(history.status_code, 200)
        self.assertEqual(history.data["completed_transfer_count"], 2)
        self.assertFalse(history.data["is_club_tourist"])
        self.assertEqual(len(history.data["transfers"]), 2)

        detail = self.client.get(f"/api/members/{self.athlete.id}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["completed_transfer_count"], 2)
        self.assertFalse(detail.data["is_club_tourist"])

        profile, _ = FederationProfile.objects.get_or_create(pk=1)
        profile.club_tourist_transfer_threshold = 2
        profile.save(update_fields=["club_tourist_transfer_threshold"])

        flagged = self.client.get(f"/api/members/{self.athlete.id}/")
        self.assertTrue(flagged.data["is_club_tourist"])

        monitor = self.client.get("/api/member-transfers/movements/")
        self.assertEqual(monitor.status_code, 200)
        self.assertEqual(monitor.data["threshold"], 2)
        flagged_ids = {row["id"] for row in monitor.data["flagged_members"]}
        self.assertIn(self.athlete.id, flagged_ids)
        club_by_id = {row["id"]: row for row in monitor.data["clubs"]}
        self.assertEqual(club_by_id[self.source_club.id]["outgoing"], 1)
        self.assertEqual(club_by_id[self.dest_club.id]["incoming"], 1)
        self.assertEqual(club_by_id[self.dest_club.id]["outgoing"], 1)
        self.assertEqual(club_by_id[third_club.id]["incoming"], 1)

        self.client.force_authenticate(user=self.source_admin)
        forbidden = self.client.get("/api/member-transfers/movements/")
        self.assertEqual(forbidden.status_code, 403)

        self.client.force_authenticate(user=third_admin)
        club_history = self.client.get(f"/api/members/{self.athlete.id}/club-transfers/")
        self.assertEqual(club_history.status_code, 200)
        self.assertEqual(club_history.data["completed_transfer_count"], 2)


def _preview_design_payload() -> dict:
    return {
        "elements": [
            {
                "id": "member-name",
                "type": "text",
                "x_mm": "2.00",
                "y_mm": "2.00",
                "width_mm": "40.00",
                "height_mm": "8.00",
                "text": "{{member.first_name}} {{member.last_name}}",
            }
        ],
        "metadata": {"unit": "mm"},
    }


class MemberLicenseCardPreviewApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.ltf_admin = User.objects.create_user(
            username="card-preview-ltf",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.club_admin = User.objects.create_user(
            username="card-preview-club",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.other_club_admin = User.objects.create_user(
            username="card-preview-other-club",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.club = Club.objects.create(name="Preview Club", created_by=self.ltf_admin)
        self.club.admins.add(self.club_admin)
        self.other_club = Club.objects.create(name="Other Preview Club", created_by=self.ltf_admin)
        self.other_club.admins.add(self.other_club_admin)
        self.member = Member.objects.create(
            club=self.club,
            first_name="Mia",
            last_name="Lee",
            ltf_licenseid="LTF-CARD-001",
        )
        self.license_type = LicenseType.objects.create(
            name="Preview Annual",
            code="preview-card-annual",
        )
        self.active_license = License.objects.create(
            member=self.member,
            club=self.club,
            license_type=self.license_type,
            year=2026,
            status=License.Status.ACTIVE,
        )
        self.card_format = CardFormatPreset.objects.get(code="3c")
        self.paper_profile = PaperProfile.objects.get(code="sigel-lp798")
        self.template = CardTemplate.objects.create(
            name="Standard 3C Card",
            is_default=True,
            created_by=self.ltf_admin,
            updated_by=self.ltf_admin,
        )
        self.published_version = CardTemplateVersion.objects.create(
            template=self.template,
            version_number=1,
            status=CardTemplateVersion.Status.PUBLISHED,
            card_format=self.card_format,
            paper_profile=self.paper_profile,
            design_payload=_preview_design_payload(),
            created_by=self.ltf_admin,
            published_by=self.ltf_admin,
            published_at=timezone.now(),
        )

    def test_resolve_prefers_default_published_template(self):
        named = CardTemplate.objects.create(
            name="Standard 3C Card Alternate",
            is_default=False,
            created_by=self.ltf_admin,
            updated_by=self.ltf_admin,
        )
        CardTemplateVersion.objects.create(
            template=named,
            version_number=2,
            status=CardTemplateVersion.Status.PUBLISHED,
            card_format=self.card_format,
            paper_profile=self.paper_profile,
            design_payload=_preview_design_payload(),
            created_by=self.ltf_admin,
            published_by=self.ltf_admin,
            published_at=timezone.now(),
        )
        resolved = resolve_published_standard_card_version()
        self.assertIsNotNone(resolved)
        self.assertEqual(resolved.template_id, self.template.id)

    def test_resolve_falls_back_to_named_standard_3c_template(self):
        self.template.is_default = False
        self.template.save(update_fields=["is_default", "updated_at"])
        other = CardTemplate.objects.create(
            name="Club Badge Card",
            is_default=False,
            created_by=self.ltf_admin,
            updated_by=self.ltf_admin,
        )
        CardTemplateVersion.objects.create(
            template=other,
            version_number=1,
            status=CardTemplateVersion.Status.PUBLISHED,
            card_format=self.card_format,
            paper_profile=self.paper_profile,
            design_payload=_preview_design_payload(),
            created_by=self.ltf_admin,
            published_by=self.ltf_admin,
            published_at=timezone.now(),
        )
        resolved = resolve_published_standard_card_version()
        self.assertIsNotNone(resolved)
        self.assertEqual(resolved.template_id, self.template.id)

    def test_ltf_admin_gets_member_license_card_preview(self):
        self.client.force_authenticate(user=self.ltf_admin)
        response = self.client.get(
            f"/api/members/{self.member.id}/license-card-preview/?license_id={self.active_license.id}&side=front"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["template_name"], "Standard 3C Card")
        self.assertEqual(response.data["license_id"], self.active_license.id)
        self.assertEqual(response.data["active_side"], "front")
        self.assertEqual(response.data["card_format"]["code"], "3c")
        self.assertNotIn("html", response.data)
        self.assertNotIn("css", response.data)

    def test_club_admin_can_preview_own_club_member(self):
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.get(f"/api/members/{self.member.id}/license-card-preview/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["license_id"], self.active_license.id)

    def test_other_club_admin_cannot_preview_member(self):
        self.client.force_authenticate(user=self.other_club_admin)
        response = self.client.get(f"/api/members/{self.member.id}/license-card-preview/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_unauthenticated_cannot_preview(self):
        response = self.client.get(f"/api/members/{self.member.id}/license-card-preview/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def _own_member_user(self, username: str, *, minor: bool) -> User:
        user = User.objects.create_user(
            username=username,
            password="pass12345",
            role=User.Roles.MEMBER,
            minor_account=minor,
        )
        self.member.user = user
        self.member.save(update_fields=["user", "updated_at"])
        return user

    def test_member_reads_own_card_and_not_another_members(self):
        self.client.force_authenticate(user=self._own_member_user("card-preview-member", minor=False))
        other = Member.objects.create(
            club=self.club,
            first_name="Noah",
            last_name="Kim",
            ltf_licenseid="LTF-CARD-002",
        )
        own = self.client.get(f"/api/members/{self.member.id}/license-card-preview/")
        self.assertEqual(own.status_code, status.HTTP_200_OK)
        self.assertEqual(own.data["license_id"], self.active_license.id)
        refused = self.client.get(f"/api/members/{other.id}/license-card-preview/")
        self.assertEqual(refused.status_code, status.HTTP_404_NOT_FOUND)

    def test_minor_reads_own_card_and_is_refused_another_members(self):
        self.client.force_authenticate(user=self._own_member_user("card-preview-minor", minor=True))
        other = Member.objects.create(
            club=self.other_club,
            first_name="Noah",
            last_name="Kim",
            ltf_licenseid="LTF-CARD-003",
        )
        own = self.client.get(f"/api/members/{self.member.id}/license-card-preview/")
        self.assertEqual(own.status_code, status.HTTP_200_OK)
        self.assertEqual(own.data["license_id"], self.active_license.id)
        refused = self.client.get(f"/api/members/{other.id}/license-card-preview/")
        self.assertEqual(refused.status_code, status.HTTP_404_NOT_FOUND)
        self.assertNotIn("html", refused.data)

    def test_preview_png_is_cached_until_the_member_changes(self):
        from django.core.cache import cache

        cache.clear()
        self.client.force_authenticate(user=self.ltf_admin)
        url = f"/api/members/{self.member.id}/license-card-preview/?output=png"
        png = b"\x89PNG\r\n\x1a\nfake"
        with (
            patch("licenses.card_preview_image.render_card_pdf_bytes", return_value=b"%PDF-1.4") as pdf,
            patch("licenses.card_preview_image.rasterize_pdf_page", return_value=png) as raster,
        ):
            first = self.client.get(url)
            second = self.client.get(url)
            self.assertEqual(first.status_code, status.HTTP_200_OK)
            self.assertEqual(first["Content-Type"], "image/png")
            self.assertEqual(first["Cache-Control"], "private, no-store")
            self.assertEqual(second.content, png)
            self.assertEqual(pdf.call_count, 1)
            self.assertEqual(raster.call_count, 1)
            # A timestamp bump alone does not change the printed card.
            Member.objects.filter(pk=self.member.pk).update(updated_at=timezone.now())
            self.client.get(url)
            self.assertEqual(raster.call_count, 1)

    def test_grade_change_produces_a_new_preview(self):
        from django.core.cache import cache

        cache.clear()
        self.client.force_authenticate(user=self.ltf_admin)
        url = f"/api/members/{self.member.id}/license-card-preview/?output=png"
        pngs = [b"\x89PNG\r\n\x1a\nfirst", b"\x89PNG\r\n\x1a\nsecond"]

        def rasterize(*_args, **_kwargs):
            return pngs[raster.call_count - 1]

        with (
            patch("licenses.card_preview_image.render_card_pdf_bytes", return_value=b"%PDF-1.4"),
            patch("licenses.card_preview_image.rasterize_pdf_page", side_effect=rasterize) as raster,
        ):
            before = self.client.get(url)
            # QuerySet.update leaves updated_at alone, so the old key would
            # keep the previous picture.
            Member.objects.filter(pk=self.member.pk).update(belt_rank="2nd Dan")
            after = self.client.get(url)
        self.assertEqual(before.status_code, status.HTTP_200_OK)
        self.assertEqual(after.status_code, status.HTTP_200_OK)
        self.assertEqual(raster.call_count, 2)
        self.assertNotEqual(before.content, after.content)
        self.assertIn(b"second", after.content)

    def test_minor_png_is_only_their_own_card(self):
        self.client.force_authenticate(user=self._own_member_user("card-preview-minor-png", minor=True))
        other = Member.objects.create(
            club=self.other_club,
            first_name="Noah",
            last_name="Kim",
            ltf_licenseid="LTF-CARD-004",
        )
        png = b"\x89PNG\r\n\x1a\nfake"
        with patch("licenses.card_preview_image.render_cached_card_png", return_value=png):
            own = self.client.get(f"/api/members/{self.member.id}/license-card-preview/?output=png")
            refused = self.client.get(f"/api/members/{other.id}/license-card-preview/?output=png")
        self.assertEqual(own.status_code, status.HTTP_200_OK)
        self.assertTrue(own.content.startswith(b"\x89PNG"))
        self.assertEqual(refused.status_code, status.HTTP_404_NOT_FOUND)

    def test_preview_png_matches_the_print_pdf_at_three_times_screen_size(self):
        import time
        from io import BytesIO

        from PIL import Image

        from licenses.card_preview_image import PREVIEW_TARGET_WIDTH_PX

        self.client.force_authenticate(user=self.ltf_admin)
        started = time.perf_counter()
        response = self.client.get(
            f"/api/members/{self.member.id}/license-card-preview/?output=png&license_id={self.active_license.id}"
        )
        elapsed = time.perf_counter() - started
        print(f"\nlicense card preview png render {elapsed:.3f}s")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.content.startswith(b"\x89PNG"))
        image = Image.open(BytesIO(response.content))
        self.assertEqual(image.size[0], PREVIEW_TARGET_WIDTH_PX)
        self.assertAlmostEqual(image.size[0] / image.size[1], 85 / 55, delta=0.02)
        self.assertLess(elapsed, 15)

    def test_returns_404_when_no_published_template(self):
        CardTemplateVersion.objects.all().delete()
        self.client.force_authenticate(user=self.ltf_admin)
        response = self.client.get(f"/api/members/{self.member.id}/license-card-preview/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            response.data["detail"],
            "No published license card template is available.",
        )

