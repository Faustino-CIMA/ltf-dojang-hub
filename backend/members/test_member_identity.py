import json

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from clubmgmt.models import MemberRecord
from clubs.models import Club
from ops.models import OpsAuditLog

from members.models import Member, MemberVerification
from members.ssn_countries import luxembourg_check_digits
from members.ssn_mask import MASKED_SOCIAL_SECURITY_NUMBER
from members.test_verification import _open_grace


def _lu(body: str) -> str:
    return body + luxembourg_check_digits(body)


class MemberIdentityPanelTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.ltf_admin = User.objects.create_user(
            username="identity-ltf", password="pass12345", role=User.Roles.LTF_ADMIN
        )
        self.club_admin = User.objects.create_user(
            username="identity-club", password="pass12345", role=User.Roles.CLUB_ADMIN
        )
        self.coach = User.objects.create_user(
            username="identity-coach", password="pass12345", role=User.Roles.COACH
        )
        self.finance = User.objects.create_user(
            username="identity-finance", password="pass12345", role=User.Roles.LTF_FINANCE
        )
        _open_grace(self.ltf_admin, self.club_admin, self.coach, self.finance)
        self.club = Club.objects.create(
            name="Identity Club", city="Luxembourg", address="1 Road", created_by=self.ltf_admin
        )
        self.club.admins.add(self.club_admin)
        self.club.trainers.add(self.coach)
        self.number = _lu("19711002130")
        self.member = Member.objects.create(
            club=self.club, first_name="Ada", last_name="SILVA", sex=Member.Sex.FEMALE
        )
        MemberRecord.objects.create(
            member=self.member,
            social_security_number=self.number,
            social_security_country="LU",
            nationality_1="LU",
            nationality_2="PT",
        )

    def test_search_does_not_find_1893120105732(self):
        self.member.club_record.social_security_number = "1893120105732"
        self.member.club_record.social_security_country = "LU"
        self.member.club_record.save(update_fields=["social_security_number", "social_security_country"])
        self.client.force_authenticate(user=self.club_admin)
        searched = self.client.get("/api/members/", {"q": "1893120105732"})
        self.assertEqual(searched.status_code, 200, searched.data)
        payload = searched.data["results"] if isinstance(searched.data, dict) and "results" in searched.data else searched.data
        self.assertFalse(any(row.get("id") == self.member.id for row in payload))
        self.assertNotIn("1893120105732", json.dumps(searched.data))

    def test_staff_cannot_give_a_second_member_the_same_number(self):
        other = Member.objects.create(club=self.club, first_name="Bea", last_name="COSTA", sex=Member.Sex.FEMALE)
        spaced = f"{self.number[0:4]} {self.number[4:8]} {self.number[8:11]} {self.number[11:]}"
        self.client.force_authenticate(user=self.club_admin)
        response = self.client.patch(
            f"/api/members/{other.id}/",
            {"social_security_number": spaced, "social_security_country": "LU"},
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("ssn_taken", json.dumps(response.data))
        self.assertNotIn(self.number, response.content.decode())
        from members.ssn_identity import ssn_hmac

        self.assertFalse(MemberRecord.objects.filter(member=other, ssn_key=ssn_hmac("LU", self.number)).exists())

    def test_detail_shows_identity_to_the_club_admin_and_hides_it_from_other_roles(self):
        self.client.force_authenticate(user=self.club_admin)
        detail = self.client.get(f"/api/members/{self.member.id}/")
        self.assertEqual(detail.status_code, 200, detail.data)
        self.assertEqual(detail.data["social_security_number"], MASKED_SOCIAL_SECURITY_NUMBER)
        self.assertFalse(any(character.isdigit() for character in detail.data["social_security_number"]))
        self.assertNotIn(self.number, json.dumps(detail.data))
        self.assertEqual(detail.data["social_security_country"], "LU")
        self.assertEqual(detail.data["nationality_1"], "LU")
        self.assertEqual(detail.data["nationality_2"], "PT")
        listing = self.client.get("/api/members/")
        self.assertNotIn(self.number, json.dumps(listing.data))
        for user in (self.coach, self.finance):
            self.client.force_authenticate(user=user)
            hidden = self.client.get(f"/api/members/{self.member.id}/")
            self.assertEqual(hidden.status_code, 200, hidden.data)
            self.assertNotIn("social_security_number", hidden.data)
            self.assertNotIn(self.number, json.dumps(hidden.data))

    def test_edit_keeps_a_locked_number_and_still_saves_nationality(self):
        MemberVerification.objects.create(
            member=self.member,
            status=MemberVerification.Status.VERIFIED,
            method="card",
            locked_fields=["first_name", "last_name", "date_of_birth", "sex", "social_security_number"],
        )
        self.client.force_authenticate(user=self.club_admin)
        saved = self.client.patch(
            f"/api/members/{self.member.id}/",
            {"nationality_1": "FR", "nationality_2": ""},
            format="json",
        )
        self.assertEqual(saved.status_code, 200, saved.data)
        self.member.club_record.refresh_from_db()
        self.assertEqual(self.member.club_record.nationality_1, "FR")
        self.assertEqual(self.member.club_record.social_security_number, self.number)
        blocked = self.client.patch(
            f"/api/members/{self.member.id}/",
            {"social_security_number": _lu("19711002131"), "social_security_country": "LU"},
            format="json",
        )
        self.assertEqual(blocked.status_code, 400)
        self.assertIn("social_security_number", blocked.data)
        self.member.club_record.refresh_from_db()
        self.assertEqual(self.member.club_record.social_security_number, self.number)

    def test_given_name_save_keeps_nationality_and_a_clear_still_clears(self):
        self.member.first_name = "Ada Jules"
        self.member.save(update_fields=["first_name"])
        self.client.force_authenticate(user=self.club_admin)
        renamed = self.client.patch(
            f"/api/members/{self.member.id}/",
            {"first_name": "Ada"},
            format="json",
        )
        self.assertEqual(renamed.status_code, 200, renamed.data)
        self.member.refresh_from_db()
        self.member.club_record.refresh_from_db()
        self.assertEqual(self.member.first_name, "Ada")
        self.assertEqual(self.member.club_record.nationality_1, "LU")
        self.assertEqual(self.member.club_record.nationality_2, "PT")

        cleared = self.client.patch(
            f"/api/members/{self.member.id}/",
            {"nationality_1": "", "nationality_2": "PT"},
            format="json",
        )
        self.assertEqual(cleared.status_code, 200, cleared.data)
        self.member.club_record.refresh_from_db()
        self.assertEqual(self.member.club_record.nationality_1, "")
        self.assertEqual(self.member.club_record.nationality_2, "PT")

        changed = self.client.patch(
            f"/api/members/{self.member.id}/",
            {"nationality_1": "FR", "nationality_2": "PT"},
            format="json",
        )
        self.assertEqual(changed.status_code, 200, changed.data)
        self.member.club_record.refresh_from_db()
        self.assertEqual(self.member.club_record.nationality_1, "FR")
        self.assertEqual(self.member.club_record.nationality_2, "PT")

    def test_saving_the_mask_keeps_the_stored_number(self):
        self.client.force_authenticate(user=self.club_admin)
        saved = self.client.patch(
            f"/api/members/{self.member.id}/",
            {"social_security_number": MASKED_SOCIAL_SECURITY_NUMBER, "social_security_country": "LU"},
            format="json",
        )
        self.assertEqual(saved.status_code, 200, saved.data)
        self.member.club_record.refresh_from_db()
        self.assertEqual(self.member.club_record.social_security_number, self.number)
        detail = self.client.get(f"/api/members/{self.member.id}/")
        self.assertEqual(detail.data["social_security_number"], MASKED_SOCIAL_SECURITY_NUMBER)
        self.assertNotIn(self.number, json.dumps(detail.data))

    def test_the_member_can_read_their_own_number_and_not_another(self):
        owner = User.objects.create_user(username="identity-owner", password="pass12345", role=User.Roles.MEMBER)
        _open_grace(owner)
        self.member.user = owner
        self.member.save(update_fields=["user"])
        other = Member.objects.create(club=self.club, first_name="Bea", last_name="COSTA", sex=Member.Sex.FEMALE)
        MemberRecord.objects.create(member=other, social_security_number=_lu("19900101120"), social_security_country="LU")
        self.client.force_authenticate(user=owner)
        own = self.client.get(f"/api/members/{self.member.id}/")
        self.assertEqual(own.status_code, 200, own.data)
        self.assertEqual(own.data["social_security_number"], MASKED_SOCIAL_SECURITY_NUMBER)
        self.assertNotIn(self.number, json.dumps(own.data))
        revealed = self.client.post(f"/api/members/{self.member.id}/social-security-number/reveal/")
        self.assertEqual(revealed.status_code, 200, revealed.data)
        self.assertEqual(revealed.data["social_security_number"], self.number)
        self.assertEqual(OpsAuditLog.objects.filter(action="member.social_security_shown").count(), 0)
        other_number = _lu("19900101120")
        stolen = self.client.post(f"/api/members/{other.id}/social-security-number/reveal/")
        self.assertEqual(stolen.status_code, 404)
        self.assertNotIn(other_number, stolen.content.decode())
        self.assertNotIn(self.number, stolen.content.decode())
        self.assertEqual(OpsAuditLog.objects.filter(action="member.social_security_shown").count(), 0)
        hidden = self.client.get(f"/api/members/{other.id}/")
        if hidden.status_code == 200:
            self.assertNotIn("social_security_number", hidden.data)

    def test_showing_the_number_is_audited_for_staff_and_refused_for_a_coach(self):
        self.client.force_authenticate(user=self.club_admin)
        shown = self.client.post(f"/api/members/{self.member.id}/social-security-number/reveal/")
        self.assertEqual(shown.status_code, 200, shown.data)
        self.assertEqual(shown.data["social_security_number"], self.number)
        audit = OpsAuditLog.objects.get(action="member.social_security_shown", target_id=str(self.member.id))
        self.assertEqual(audit.actor_id, self.club_admin.id)
        self.assertNotIn(self.number, audit.message)
        self.assertNotIn(self.number, json.dumps(audit.metadata))
        self.client.force_authenticate(user=self.coach)
        refused = self.client.post(f"/api/members/{self.member.id}/social-security-number/reveal/")
        self.assertEqual(refused.status_code, 403)
        self.assertEqual(OpsAuditLog.objects.filter(action="member.social_security_shown").count(), 1)
        owner = User.objects.create_user(username="identity-self", password="pass12345", role=User.Roles.MEMBER)
        _open_grace(owner)
        self.member.user = owner
        self.member.save(update_fields=["user"])
        self.client.force_authenticate(user=owner)
        quiet = self.client.post(f"/api/members/{self.member.id}/social-security-number/reveal/")
        self.assertEqual(quiet.status_code, 200, quiet.data)
        self.assertEqual(quiet.data["social_security_number"], self.number)
        self.assertEqual(OpsAuditLog.objects.filter(action="member.social_security_shown").count(), 1)

    def _unlock_club_mgmt(self):
        from modules.codes import build_payload, sign_payload
        from modules.entitlements import install_id_str, redeem_product_code, set_club_assignment
        from modules.registry import CLUB_MANAGEMENT_MODULE_ID

        token = sign_payload(build_payload(module_ids=[CLUB_MANAGEMENT_MODULE_ID], install_id=install_id_str()))
        redeem_product_code(token)
        set_club_assignment(club=self.club, module_id=CLUB_MANAGEMENT_MODULE_ID, enabled=True, user=self.ltf_admin)

    def test_a_bad_check_digit_is_a_field_error_and_a_valid_number_saves(self):
        self.client.force_authenticate(user=self.club_admin)
        refused = self.client.patch(
            f"/api/members/{self.member.id}/",
            {
                "first_name": "Changed",
                "social_security_number": "1893120105733",
                "social_security_country": "LU",
            },
            format="json",
        )
        self.assertEqual(refused.status_code, 400, refused.data)
        self.assertEqual(refused.data["social_security_number"], ["ssn_invalid"])
        self.assertNotIn("check", json.dumps(refused.data).lower())
        self.member.refresh_from_db()
        self.member.club_record.refresh_from_db()
        self.assertEqual(self.member.first_name, "Ada")
        self.assertEqual(self.member.club_record.social_security_number, self.number)
        for bad in ("123", "1893023105732"):
            shaped = self.client.patch(
                f"/api/members/{self.member.id}/",
                {"social_security_number": bad, "social_security_country": "LU"},
                format="json",
            )
            self.assertEqual(shaped.status_code, 400, shaped.data)
            self.assertEqual(shaped.data["social_security_number"], ["ssn_invalid"])
        self.member.club_record.refresh_from_db()
        self.assertEqual(self.member.club_record.social_security_number, self.number)

        fresh = Member.objects.create(club=self.club, first_name="Noa", last_name="KELLER", sex=Member.Sex.FEMALE)
        saved = self.client.patch(
            f"/api/members/{fresh.id}/",
            {"social_security_number": "1893120105732", "social_security_country": "LU"},
            format="json",
        )
        self.assertEqual(saved.status_code, 200, saved.data)
        fresh.refresh_from_db()
        self.assertEqual(fresh.club_record.social_security_number, "1893120105732")

        self._unlock_club_mgmt()
        record = self.client.put(
            f"/api/club-management/records/for-member/{self.member.id}/?club={self.club.id}",
            {"social_security_number": "1893120105733", "social_security_country": "LU"},
            format="json",
        )
        self.assertEqual(record.status_code, 400, record.data)
        self.assertEqual(record.data["social_security_number"], ["ssn_invalid"])
        self.member.club_record.refresh_from_db()
        self.assertEqual(self.member.club_record.social_security_number, self.number)

        taken = self.client.patch(
            f"/api/members/{fresh.id}/",
            {"social_security_number": self.number, "social_security_country": "LU"},
            format="json",
        )
        self.assertEqual(taken.status_code, 400, taken.data)
        self.assertIn("ssn_taken", json.dumps(taken.data))
        fresh.club_record.refresh_from_db()
        self.assertEqual(fresh.club_record.social_security_number, "1893120105732")

        owner = User.objects.create_user(username="identity-own-ssn", password="pass12345", role=User.Roles.MEMBER)
        _open_grace(owner)
        fresh.user = owner
        fresh.save(update_fields=["user"])
        self.client.force_authenticate(user=owner)
        hidden = self.client.patch(
            f"/api/members/{fresh.id}/",
            {"social_security_number": self.number, "social_security_country": "LU"},
            format="json",
        )
        self.assertEqual(hidden.status_code, 400, hidden.data)
        self.assertEqual(hidden.data["social_security_number"], ["ssn_unaccepted"])
        self.assertNotIn("ssn_taken", json.dumps(hidden.data))
        fresh.club_record.refresh_from_db()
        self.assertEqual(fresh.club_record.social_security_number, "1893120105732")
