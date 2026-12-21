"""A competing member shows a colour. The conclusion is never written out."""

from datetime import date
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from clubmgmt.models import MedicoOutcome, MemberContact, Person, PersonEmail
from clubs.models import Club
from members.club_data_export import MEMBER_KEYS
from members.competing import badge_colour
from members.models import AdminNotice, Member


def _years_ago(years: int) -> date:
    today = timezone.localdate()
    return today.replace(year=today.year - years)


@override_settings(DEBUG=True, EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class CompetingBadgeTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(username="comp-owner", password="pass12345", role=User.Roles.LTF_ADMIN)
        self.club = Club.objects.create(name="Example Dojang", communication_language="en", created_by=self.owner)
        self.admin = User.objects.create_user(username="comp-admin", password="pass12345", role=User.Roles.CLUB_ADMIN)
        self.coach = User.objects.create_user(username="comp-coach", password="pass12345", role=User.Roles.COACH)
        self.ltf = User.objects.create_user(username="comp-ltf", password="pass12345", role=User.Roles.LTF_ADMIN)
        self.club.admins.add(self.admin)
        self.club.trainers.add(self.coach)
        from accounts.mfa import get_policy
        from accounts.models import StaffMfaGrace

        policy = get_policy()
        if policy is not None:
            policy.shipped_on = timezone.localdate()
            policy.grace_days = 14
            policy.save(update_fields=["shipped_on", "grace_days"])
        StaffMfaGrace.objects.filter(user_id__in=[self.admin.id, self.coach.id, self.ltf.id, self.owner.id]).delete()
        self.member = Member.objects.create(
            club=self.club,
            first_name="Lea",
            last_name="Keller",
            email="lea.keller@example.test",
            date_of_birth=_years_ago(30),
        )
        self.header = {"HTTP_X_DESK": f"club_admin:{self.club.id}"}

    def _colour(self, digit, year):
        return badge_colour(digit, year, timezone.localdate())

    def test_colours_follow_the_digit_and_the_reexam_year(self):
        today = timezone.localdate()
        self.assertEqual(self._colour(None, None), "outline")
        self.assertEqual(self._colour(0, today.year + 1), "green")
        self.assertEqual(self._colour(1, today.year + 1), "amber")
        self.assertEqual(self._colour(2, today.year), "amber")
        self.assertEqual(self._colour(3, today.year + 1), "red")
        self.assertEqual(self._colour(0, today.year - 1), "outline")
        self.assertEqual(badge_colour(3, today.year, date(today.year + 1, 1, 1)), "outline")

    def test_the_badge_is_only_there_when_the_member_is_competing(self):
        young = Member.objects.create(
            club=self.club, first_name="Ada", last_name="Keller", date_of_birth=_years_ago(6), email="ada@example.test"
        )
        older = Member.objects.create(
            club=self.club, first_name="Max", last_name="Keller", date_of_birth=_years_ago(51), email="max@example.test"
        )
        self.client.force_authenticate(user=self.admin)
        for person in (self.member, young, older):
            turned = self.client.patch(
                f"/api/members/{person.id}/",
                {"is_competing": True},
                format="json",
                **self.header,
            )
            self.assertEqual(turned.status_code, 200, turned.data)
            self.assertEqual(turned.data["competing_badge"], "outline")
            self.assertNotIn("Apte", str(turned.data))
            self.assertNotIn("fit", str(turned.data).lower())
        off = self.client.patch(
            f"/api/members/{self.member.id}/",
            {"is_competing": False},
            format="json",
            **self.header,
        )
        self.assertNotIn("competing_badge", off.data)

    def test_a_stored_result_shows_the_badge_when_the_member_is_not_competing(self):
        MedicoOutcome.objects.create(
            member=self.member,
            outcome=0,
            examined_on=date(2026, 3, 2),
            reexam_year=timezone.localdate().year + 1,
        )
        self.client.force_authenticate(user=self.admin)
        seen = self.client.get(f"/api/members/{self.member.id}/", **self.header)
        self.assertEqual(seen.status_code, 200, seen.data)
        self.assertFalse(seen.data["is_competing"])
        self.assertEqual(seen.data["competing_badge"], "green")

    def test_an_expired_result_still_sends_the_competing_email(self):
        MedicoOutcome.objects.create(
            member=self.member,
            outcome=0,
            examined_on=date(2024, 3, 2),
            reexam_year=timezone.localdate().year - 1,
        )
        self.client.force_authenticate(user=self.admin)
        with patch("accounts.email_utils.send_resend_email", return_value=(True, "")) as mailed:
            turned = self.client.patch(
                f"/api/members/{self.member.id}/", {"is_competing": True}, format="json", **self.header
            )
        self.assertEqual(turned.status_code, 200, turned.data)
        self.assertEqual(mailed.call_count, 1)
        self.assertTrue(
            AdminNotice.objects.filter(member=self.member, kind=AdminNotice.Kind.MEDICO_EXAM, resolved_at__isnull=True).exists()
        )

    def test_a_valid_result_skips_the_competing_email_and_the_notice(self):
        MedicoOutcome.objects.create(
            member=self.member,
            outcome=0,
            examined_on=date(2026, 3, 2),
            reexam_year=timezone.localdate().year + 1,
        )
        self.client.force_authenticate(user=self.admin)
        with patch("accounts.email_utils.send_resend_email", return_value=(True, "")) as mailed:
            turned = self.client.patch(
                f"/api/members/{self.member.id}/", {"is_competing": True}, format="json", **self.header
            )
        self.assertEqual(turned.status_code, 200, turned.data)
        self.assertEqual(mailed.call_count, 0)
        self.assertFalse(
            AdminNotice.objects.filter(member=self.member, kind=AdminNotice.Kind.MEDICO_EXAM).exists()
        )

    def test_storing_a_valid_result_resolves_the_medico_notice(self):
        self.client.force_authenticate(user=self.admin)
        with patch("accounts.email_utils.send_resend_email", return_value=(True, "")):
            self.client.patch(f"/api/members/{self.member.id}/", {"is_competing": True}, format="json", **self.header)
        self.assertTrue(
            AdminNotice.objects.filter(member=self.member, kind=AdminNotice.Kind.MEDICO_EXAM, resolved_at__isnull=True).exists()
        )
        self.client.force_authenticate(user=self.ltf)
        stored = self.client.put(
            f"/api/members/{self.member.id}/medico-outcome/",
            {"digit": 0, "examined_on": "2026-03-02", "reexam_year": timezone.localdate().year + 1},
            format="json",
            HTTP_X_DESK="ltf_admin",
        )
        self.assertEqual(stored.status_code, 200, stored.data)
        self.assertFalse(
            AdminNotice.objects.filter(member=self.member, kind=AdminNotice.Kind.MEDICO_EXAM, resolved_at__isnull=True).exists()
        )

    def test_turning_the_flag_on_notifies_only_from_7_through_50(self):
        young = Member.objects.create(
            club=self.club, first_name="Ada", last_name="Keller", date_of_birth=_years_ago(6), email="ada.keller@example.test"
        )
        self.client.force_authenticate(user=self.admin)
        with patch("accounts.email_utils.send_resend_email", return_value=(True, "")) as mailed:
            child = self.client.patch(f"/api/members/{young.id}/", {"is_competing": True}, format="json", **self.header)
            adult = self.client.patch(
                f"/api/members/{self.member.id}/", {"is_competing": True}, format="json", **self.header
            )
        self.assertEqual(child.status_code, 200, child.data)
        self.assertEqual([call.args[0] for call in mailed.call_args_list], ["lea.keller@example.test"])
        self.assertIn("controle-medico-sportif.html", mailed.call_args.args[2])
        self.assertIn("Hello Lea KELLER", mailed.call_args.args[2])
        self.assertNotIn("Apte", mailed.call_args.args[2])
        self.assertTrue(
            AdminNotice.objects.filter(member=self.member, kind=AdminNotice.Kind.MEDICO_EXAM, resolved_at__isnull=True).exists()
        )
        self.assertFalse(AdminNotice.objects.filter(member=young, kind=AdminNotice.Kind.MEDICO_EXAM).exists())
        self.assertEqual(adult.status_code, 200)

    def test_a_minors_email_goes_to_the_guardian(self):
        minor = Member.objects.create(
            club=self.club,
            first_name="Noa",
            last_name="Keller",
            email="noa.keller@example.test",
            date_of_birth=_years_ago(10),
        )
        person = Person.objects.create(club=self.club, first_name="Lea", last_name="Keller")
        PersonEmail.objects.create(person=person, email="lea.keller@example.test")
        MemberContact.objects.create(member=minor, person=person, relation="mother")
        self.client.force_authenticate(user=self.admin)
        with patch("accounts.email_utils.send_resend_email", return_value=(True, "")) as mailed:
            response = self.client.patch(
                f"/api/members/{minor.id}/", {"is_competing": True}, format="json", **self.header
            )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(mailed.call_count, 1)
        self.assertEqual(mailed.call_args.args[0], "lea.keller@example.test")
        self.assertIn("Hello Lea KELLER", mailed.call_args.args[2])
        self.assertIn("Noa KELLER", mailed.call_args.args[2])
        self.assertNotIn("noa.keller@example.test", mailed.call_args.args[2])
        alone = Member.objects.create(
            club=self.club, first_name="Bea", last_name="Keller", date_of_birth=_years_ago(10), email="bea@example.test"
        )
        with patch("accounts.email_utils.send_resend_email", return_value=(True, "")) as silent:
            missing = self.client.patch(
                f"/api/members/{alone.id}/", {"is_competing": True}, format="json", **self.header
            )
        self.assertEqual(silent.call_count, 0)
        self.assertTrue(missing.data["guardian_email_missing"])

    def test_an_admin_can_store_a_digit_and_a_coach_sees_neither_badge_nor_digit(self):
        self.client.force_authenticate(user=self.ltf)
        stored = self.client.put(
            f"/api/members/{self.member.id}/medico-outcome/",
            {"digit": 3, "examined_on": "2026-03-02", "reexam_year": timezone.localdate().year + 1},
            format="json",
            HTTP_X_DESK="ltf_admin",
        )
        self.assertEqual(stored.status_code, 200, stored.data)
        self.assertEqual(stored.data["medico_digit"], 3)
        self.assertEqual(stored.data["examined_on"], "2026-03-02")
        self.assertNotIn("Apte", str(stored.data))
        self.assertNotIn("Inapte", str(stored.data))
        row = MedicoOutcome.objects.get(member=self.member)
        self.assertEqual(row.outcome, 3)
        self.assertFalse(getattr(row, "medico_file", None))
        self.client.force_authenticate(user=self.admin)
        self.client.patch(f"/api/members/{self.member.id}/", {"is_competing": True}, format="json", **self.header)
        seen = self.client.get(f"/api/members/{self.member.id}/", **self.header)
        self.assertEqual(seen.data["competing_badge"], "red")
        self.client.force_authenticate(user=self.coach)
        hidden = self.client.get(f"/api/members/{self.member.id}/", HTTP_X_DESK=f"coach:{self.club.id}")
        self.assertEqual(hidden.status_code, 200, hidden.data)
        self.assertNotIn("competing_badge", hidden.data)
        self.assertNotIn("medico_digit", hidden.data)
        self.assertNotIn("is_competing", hidden.data)
        self.assertNotIn("Apte", str(hidden.data))
        refused = self.client.put(
            f"/api/members/{self.member.id}/medico-outcome/",
            {"digit": 0, "examined_on": "2026-03-02", "reexam_year": 2027},
            format="json",
            HTTP_X_DESK=f"coach:{self.club.id}",
        )
        self.assertEqual(refused.status_code, 403)
        self.assertEqual(MedicoOutcome.objects.get(member=self.member).outcome, 3)

    def test_the_export_has_no_outcome_column(self):
        joined = " ".join(MEMBER_KEYS)
        self.assertNotIn("outcome", joined)
        self.assertNotIn("medico", joined)
        self.assertNotIn("competing", joined)

    def test_a_member_cannot_turn_the_flag_on(self):
        login = User.objects.create_user(username="comp-member", password="pass12345", role=User.Roles.MEMBER)
        self.member.user = login
        self.member.save(update_fields=["user"])
        self.client.force_authenticate(user=login)
        response = self.client.patch(
            f"/api/members/{self.member.id}/",
            {"is_competing": True},
            format="json",
            HTTP_X_DESK="member",
        )
        self.assertEqual(response.status_code, 403)
        self.member.refresh_from_db()
        self.assertFalse(self.member.is_competing)
