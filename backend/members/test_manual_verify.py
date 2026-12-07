import json

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import DeskGrant, User
from clubmgmt.models import MemberRecord
from clubs.models import Club
from members.models import Member, MemberVerification
from members.ssn_countries import luxembourg_check_digits
from members.test_verification import _open_grace
from ops.models import OpsAuditLog

SSN = "1893120105732"


def _lu(body: str) -> str:
    return body + luxembourg_check_digits(body)


class ManualVerifyTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.ltf = User.objects.create_user(username="manual-ltf", password="pass12345", role=User.Roles.LTF_ADMIN)
        self.admin = User.objects.create_user(username="manual-club", password="pass12345", role=User.Roles.CLUB_ADMIN)
        self.coach = User.objects.create_user(username="manual-coach", password="pass12345", role=User.Roles.COACH)
        self.finance = User.objects.create_user(username="manual-finance", password="pass12345", role=User.Roles.LTF_FINANCE)
        _open_grace(self.ltf, self.admin, self.coach, self.finance)
        self.club = Club.objects.create(name="Example Dojang", created_by=self.ltf)
        self.club.admins.add(self.admin)
        self.club.trainers.add(self.coach)
        DeskGrant.objects.create(
            user=self.ltf,
            desk=DeskGrant.Desk.CLUB_ADMIN,
            level=DeskGrant.Level.FULL,
            club=self.club,
            source=DeskGrant.Source.LEGACY,
            valid_from=timezone.localdate(),
        )
        self.member = Member.objects.create(
            club=self.club,
            first_name="Lea",
            last_name="KELLER",
            sex=Member.Sex.FEMALE,
            date_of_birth="1893-12-01",
        )
        MemberRecord.objects.create(member=self.member, social_security_number=SSN, social_security_country="LU")

    def _post(self, user, payload=None, desk=""):
        self.client.force_authenticate(user=user)
        if desk:
            self.client.credentials(HTTP_X_DESK=desk)
        else:
            self.client.credentials()
        return self.client.post(
            f"/api/members/{self.member.id}/verification/manual/",
            payload if payload is not None else {"reason": "eu_staff"},
            format="json",
        )

    def test_a_club_admin_can_mark_verified_without_a_card(self):
        response = self._post(self.admin)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["verified"])
        self.assertEqual(response.data["method"], "manual")
        self.assertEqual(response.data["manual_reason"], "eu_staff")
        row = MemberVerification.objects.get(member=self.member)
        self.assertEqual(row.status, MemberVerification.Status.VERIFIED)
        self.assertEqual(row.method, MemberVerification.Method.MANUAL)
        self.assertEqual(row.verified_by_id, self.admin.id)
        self.assertEqual(list(row.locked_fields), ["first_name", "last_name", "date_of_birth", "sex", "social_security_number"])
        audit = OpsAuditLog.objects.get(action="member_verification.verify", target_id=str(self.member.id))
        dumped = json.dumps({"message": audit.message, "metadata": audit.metadata})
        self.assertNotIn(SSN, dumped)
        self.assertIn("eu_staff", audit.message)
        again = self._post(self.admin)
        self.assertEqual(again.status_code, 409)
        self.assertEqual(again.data["detail"], "verified")

    def test_an_ltf_admin_can_mark_verified_only_while_acting_as_the_club(self):
        refused = self._post(self.ltf)
        self.assertEqual(refused.status_code, 403)
        allowed = self._post(self.ltf, desk=f"club_admin:{self.club.id}")
        self.assertEqual(allowed.status_code, 200, allowed.data)
        self.assertEqual(allowed.data["method"], "manual")

    def test_a_coach_and_finance_are_refused(self):
        self.assertEqual(self._post(self.coach).status_code, 403)
        self.assertEqual(self._post(self.finance).status_code, 403)
        self.assertFalse(MemberVerification.objects.filter(member=self.member, status="verified").exists())

    def test_a_bad_number_or_a_mismatched_date_is_refused(self):
        record = self.member.club_record
        # A stored number is now checked on save, so the bad digit is written
        # past that check. Manual verify still has to refuse it.
        MemberRecord.objects.filter(pk=record.pk).update(
            social_security_number=_lu("18931201057")[:-1] + "9",
        )
        record.refresh_from_db()
        bad = self._post(self.admin)
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(bad.data["detail"], "ssn_invalid")
        record.social_security_number = SSN
        record.save(update_fields=["social_security_number"])
        self.member.date_of_birth = "1893-12-02"
        self.member.save(update_fields=["date_of_birth"])
        mismatch = self._post(self.admin)
        self.assertEqual(mismatch.status_code, 400)
        self.assertEqual(mismatch.data["detail"], "birth_mismatch")
        self.assertNotIn(SSN, mismatch.content.decode())
        self.member.date_of_birth = None
        self.member.save(update_fields=["date_of_birth"])
        record.social_security_number = ""
        record.save(update_fields=["social_security_number"])
        missing = self._post(self.admin)
        self.assertEqual(missing.status_code, 400)
        self.assertEqual(missing.data["detail"], "missing_number")

    def test_other_needs_a_note_and_a_photo_is_refused(self):
        empty = self._post(self.admin, {"reason": "other"})
        self.assertEqual(empty.status_code, 400)
        self.assertEqual(empty.data["detail"], "reason")
        photo = self.client.post(
            f"/api/members/{self.member.id}/verification/manual/",
            {"reason": "eu_staff", "photo": "not-a-file"},
            format="json",
        )
        self.assertEqual(photo.status_code, 400)
        noted = self._post(self.admin, {"reason": "other", "note": "Insured by the institution scheme."})
        self.assertEqual(noted.status_code, 200, noted.data)
        self.assertEqual(noted.data["manual_reason"], "other: Insured by the institution scheme.")
        self.assertNotIn(SSN, noted.content.decode())
