"""The 1 November job tells club admins once. Members are emailed only from the page."""

from datetime import date
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.mfa import get_policy
from accounts.models import StaffMfaGrace, User
from clubs.models import Club
from members.models import AdminNotice, Member

from .medico_reminder import notify_club_admins
from .models import MedicoOutcome, MedicoReminder, MedicoReminderYear, MemberContact, Person, PersonEmail


def _open_grace(*users):
    policy = get_policy()
    if policy is not None:
        policy.shipped_on = timezone.localdate()
        policy.grace_days = 14
        policy.save(update_fields=["shipped_on", "grace_days"])
    StaffMfaGrace.objects.filter(user_id__in=[user.id for user in users]).delete()


@override_settings(DEBUG=True, FRONTEND_BASE_URL="http://localhost:3000")
class NovemberReminderTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(
            username="nov-admin",
            password="pass12345",
            email="admin@example.test",
            role=User.Roles.CLUB_ADMIN,
        )
        self.club = Club.objects.create(
            name="Example Dojang",
            communication_language="en",
            created_by=self.admin,
        )
        self.club.admins.add(self.admin)
        _open_grace(self.admin)
        self.header = {"HTTP_X_DESK": f"club_admin:{self.club.id}"}

    def _member(self, born: date, competing=True, digit=None, year=None):
        member = Member.objects.create(
            club=self.club,
            first_name="Lea",
            last_name="Keller",
            email="lea.member@example.test",
            date_of_birth=born,
            is_competing=competing,
        )
        if digit is not None and year is not None:
            MedicoOutcome.objects.create(
                member=member,
                outcome=digit,
                examined_on=date(2026, 3, 2),
                reexam_year=year,
            )
        return member

    def test_the_job_runs_once_per_club_per_year(self):
        day = date(2026, 11, 1)
        with patch("accounts.email_utils.send_resend_email", return_value=(True, "")) as mailed:
            notify_club_admins(day)
            notify_club_admins(day)
        self.assertEqual(MedicoReminderYear.objects.filter(club=self.club, year=2026).count(), 1)
        admin_mail = [call for call in mailed.call_args_list if call.args[0] == "admin@example.test"]
        self.assertEqual(len(admin_mail), 1)
        self.assertIn("/en/dashboard/club/medico-reminders", admin_mail[0].args[2])
        self.assertNotIn("Apte", admin_mail[0].args[2])
        self.assertEqual(
            AdminNotice.objects.filter(club=self.club, kind=AdminNotice.Kind.MEDICO_REMINDER).count(),
            1,
        )

    def test_a_clear_result_after_the_coming_year_is_not_listed(self):
        self._member(date(1996, 1, 1), digit=0, year=timezone.localdate().year + 2)
        self.client.force_authenticate(user=self.admin)
        response = self.client.get(
            f"/api/club-management/medico-reminders/?club={self.club.id}",
            **self.header,
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["members"], [])

    def test_a_temporary_result_is_listed_as_a_colour(self):
        member = self._member(date(1996, 1, 1), digit=1, year=timezone.localdate().year + 5)
        self.client.force_authenticate(user=self.admin)
        response = self.client.get(
            f"/api/club-management/medico-reminders/?club={self.club.id}",
            **self.header,
        )
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()["members"]
        self.assertEqual(len(body), 1)
        self.assertEqual(body[0]["id"], member.id)
        self.assertEqual(body[0]["colour"], "amber")
        self.assertTrue(body[0]["selected"])
        self.assertEqual(body[0]["last_name"], "KELLER")
        self.assertEqual(body[0]["first_name"], "Lea")
        text = response.content.decode()
        self.assertLess(text.find("KELLER"), text.find("Lea"))
        self.assertNotIn("Apte", text)
        self.assertNotIn("digit", text)
        self.assertNotIn('"outcome"', text)

    def test_sending_records_the_date_and_a_minor_goes_to_the_guardian(self):
        adult = self._member(date(1996, 1, 1), digit=1, year=timezone.localdate().year + 5)
        child = Member.objects.create(
            club=self.club,
            first_name="Noa",
            last_name="Keller",
            email="noa.keller@example.test",
            date_of_birth=date(timezone.localdate().year - 10, 6, 1),
            is_competing=True,
        )
        person = Person.objects.create(club=self.club, first_name="Lea", last_name="Keller")
        PersonEmail.objects.create(person=person, email="lea.keller@example.test")
        MemberContact.objects.create(member=child, person=person, relation="mother")
        self.client.force_authenticate(user=self.admin)
        with patch("accounts.email_utils.send_resend_email", return_value=(True, "")) as mailed:
            sent = self.client.post(
                f"/api/club-management/medico-reminders/?club={self.club.id}",
                {"member_ids": [adult.id, child.id]},
                format="json",
                **self.header,
            )
        self.assertEqual(sent.status_code, 200, sent.content)
        self.assertEqual(sent.json()["sent"], 2)
        addresses = [call.args[0] for call in mailed.call_args_list]
        self.assertIn("lea.keller@example.test", addresses)
        self.assertIn("lea.member@example.test", addresses)
        self.assertNotIn("noa.keller@example.test", addresses)
        self.assertNotIn("Apte", mailed.call_args_list[0].args[2])
        bodies = " ".join(call.args[2] for call in mailed.call_args_list)
        self.assertIn("controle-medico-sportif.html", bodies)
        self.assertIn("Noa KELLER", bodies)
        self.assertIn("Lea KELLER", bodies)
        recorded = MedicoReminder.objects.get(member=adult)
        self.assertEqual(recorded.sent_on, timezone.localdate())
        self.assertEqual(recorded.sent_by_id, self.admin.id)
        again = self.client.get(
            f"/api/club-management/medico-reminders/?club={self.club.id}",
            **self.header,
        )
        row = next(item for item in again.json()["members"] if item["id"] == adult.id)
        self.assertFalse(row["selected"])
        self.assertEqual(row["reminded_on"], timezone.localdate().isoformat())
        with patch("accounts.email_utils.send_resend_email", return_value=(True, "")) as quiet:
            self.client.post(
                f"/api/club-management/medico-reminders/?club={self.club.id}",
                {"member_ids": []},
                format="json",
                **self.header,
            )
        self.assertEqual(quiet.call_count, 0)
