from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from members.models import AdminNotice, Member
from modules.codes import build_payload, sign_payload
from modules.entitlements import install_id_str, redeem_product_code, set_club_assignment
from modules.registry import CLUB_MANAGEMENT_MODULE_ID

from .billing_reminder import notify_due_reminders, one_month_after
from .enrolment_pdf import EnrolmentPdfError, approve_adult_enrolment
from .models import BillingReminder, MembershipFee
from .onboarding_approve import approve_child_enrolment
from .onboarding_models import OnboardingSubmission
from .test_onboarding_adult import EMAIL as ADULT_EMAIL
from .test_onboarding_adult import AdultJoinTests
from .test_onboarding_child import ChildJoinTests


def _open_finance(club, username: str):
    admin = User.objects.create_user(
        username=username,
        password="pass12345",
        role=User.Roles.CLUB_ADMIN,
        email=f"{username}@example.test",
    )
    club.admins.add(admin)
    token = sign_payload(build_payload(module_ids=[CLUB_MANAGEMENT_MODULE_ID], install_id=install_id_str()))
    redeem_product_code(token)
    set_club_assignment(club=club, module_id=CLUB_MANAGEMENT_MODULE_ID, enabled=True, user=admin)
    return admin


class FamilyFeeReminderTests(ChildJoinTests):
    def test_a_chosen_fee_still_creates_the_invoice(self):
        fee = self._fee()
        row = OnboardingSubmission.objects.get(pk=self._post().data["id"])
        self._approve(row)
        self.assertEqual(self.club.orders.count(), 1)
        self.assertFalse(BillingReminder.objects.filter(club=self.club).exists())
        self.assertEqual(fee.name, "Youth")

    def test_decide_later_stores_the_default_reminder_and_no_invoice(self):
        _open_finance(self.club, "fee-family-admin")
        self._fee()
        row = OnboardingSubmission.objects.get(pk=self._post().data["id"])
        with patch("licenses.weasyprint_adapter.write_pdf", return_value=b"%PDF"):
            with patch("accounts.email_utils.send_resend_email"):
                approve_child_enrolment(row, fee_id=None, decide_later=True)
        reminder = BillingReminder.objects.get(club=self.club)
        self.assertEqual(reminder.status, BillingReminder.Status.PENDING)
        self.assertEqual(reminder.due_on, one_month_after(timezone.localdate()))
        self.assertIsNotNone(reminder.family_id)
        self.assertEqual(self.club.orders.count(), 0)

    def test_a_custom_reminder_date_is_kept(self):
        _open_finance(self.club, "fee-family-date")
        self._fee()
        row = OnboardingSubmission.objects.get(pk=self._post().data["id"])
        due = timezone.localdate() + timedelta(days=10)
        with patch("licenses.weasyprint_adapter.write_pdf", return_value=b"%PDF"):
            with patch("accounts.email_utils.send_resend_email"):
                approve_child_enrolment(row, fee_id=None, decide_later=True, reminder_date=due.isoformat())
        self.assertEqual(BillingReminder.objects.get(club=self.club).due_on, due)

    def test_finance_off_or_no_plan_approves_without_a_reminder(self):
        row = OnboardingSubmission.objects.get(pk=self._post().data["id"])
        with patch("licenses.weasyprint_adapter.write_pdf", return_value=b"%PDF"):
            with patch("accounts.email_utils.send_resend_email"):
                approve_child_enrolment(row, fee_id=None)
        self.assertTrue(Member.objects.filter(first_name="Ada").exists())
        self.assertFalse(BillingReminder.objects.exists())

        _open_finance(self.club, "fee-family-empty")
        self.proof = "child-proof-second"
        from .onboarding_models import JoinEmailProof
        from .test_onboarding_child import EMAIL, _digest

        JoinEmailProof.objects.create(
            club=self.club,
            email=EMAIL,
            token_hash=_digest(self.proof),
            expires_at=timezone.now() + timedelta(hours=2),
        )
        from .test_onboarding_child import _child_ssn

        self.child_number = _child_ssn("002")
        second = OnboardingSubmission.objects.get(pk=self._post().data["id"])
        with patch("licenses.weasyprint_adapter.write_pdf", return_value=b"%PDF"):
            with patch("accounts.email_utils.send_resend_email"):
                approve_child_enrolment(second, fee_id=None, decide_later=True)
        self.assertFalse(BillingReminder.objects.filter(status=BillingReminder.Status.PENDING).exists())

    def test_a_plan_is_still_required_when_finance_is_on(self):
        _open_finance(self.club, "fee-family-required")
        self._fee()
        row = OnboardingSubmission.objects.get(pk=self._post().data["id"])
        with self.assertRaises(EnrolmentPdfError) as caught:
            approve_child_enrolment(row, fee_id=None)
        self.assertEqual(caught.exception.code, "fee_required")

    def test_assigning_a_fee_resolves_the_reminder(self):
        admin = _open_finance(self.club, "fee-family-clear")
        fee = self._fee()
        row = OnboardingSubmission.objects.get(pk=self._post().data["id"])
        with patch("licenses.weasyprint_adapter.write_pdf", return_value=b"%PDF"):
            with patch("accounts.email_utils.send_resend_email"):
                approve_child_enrolment(row, fee_id=None, decide_later=True)
        member = Member.objects.get(first_name="Ada")
        from members.test_verification import _open_grace

        _open_grace(admin)
        self.client.force_authenticate(user=admin)
        saved = self.client.post(
            f"/api/club-management/billing/assign-fee/?club={self.club.id}",
            {"member": member.id, "fee": fee.id},
            format="json",
        )
        self.assertEqual(saved.status_code, 200, saved.data)
        self.assertEqual(BillingReminder.objects.get(club=self.club).status, BillingReminder.Status.RESOLVED)

    def test_a_due_reminder_is_emailed_once(self):
        admin = _open_finance(self.club, "fee-family-mail")
        self._fee()
        row = OnboardingSubmission.objects.get(pk=self._post().data["id"])
        with patch("licenses.weasyprint_adapter.write_pdf", return_value=b"%PDF"):
            with patch("accounts.email_utils.send_resend_email"):
                approve_child_enrolment(
                    row,
                    fee_id=None,
                    decide_later=True,
                    reminder_date=timezone.localdate().isoformat(),
                )
        with patch("accounts.email_utils.send_resend_email") as mailed:
            self.assertEqual(notify_due_reminders(), 1)
            self.assertEqual(notify_due_reminders(), 0)
        self.assertEqual(mailed.call_count, 1)
        self.assertEqual(mailed.call_args.args[0], admin.email)
        reminder = BillingReminder.objects.get(club=self.club)
        self.assertIsNotNone(reminder.notified_at)
        self.assertTrue(
            AdminNotice.objects.filter(club=self.club, kind=AdminNotice.Kind.FEE_REMINDER, resolved_at__isnull=True).exists()
        )

    def test_an_admin_can_dismiss_or_move_a_reminder(self):
        admin = _open_finance(self.club, "fee-family-edit")
        self._fee()
        row = OnboardingSubmission.objects.get(pk=self._post().data["id"])
        with patch("licenses.weasyprint_adapter.write_pdf", return_value=b"%PDF"):
            with patch("accounts.email_utils.send_resend_email"):
                approve_child_enrolment(row, fee_id=None, decide_later=True)
        reminder = BillingReminder.objects.get(club=self.club)
        from members.test_verification import _open_grace

        _open_grace(admin)
        self.client.force_authenticate(user=admin)
        moved = self.client.patch(
            f"/api/club-management/billing/reminders/{reminder.id}/?club={self.club.id}",
            {"due_on": (timezone.localdate() + timedelta(days=3)).isoformat()},
            format="json",
        )
        self.assertEqual(moved.status_code, 200, moved.data)
        dismissed = self.client.patch(
            f"/api/club-management/billing/reminders/{reminder.id}/?club={self.club.id}",
            {"dismiss": True},
            format="json",
        )
        self.assertEqual(dismissed.status_code, 200, dismissed.data)
        reminder.refresh_from_db()
        self.assertEqual(reminder.status, BillingReminder.Status.DISMISSED)
        self.assertFalse(
            AdminNotice.objects.filter(
                club=self.club,
                kind=AdminNotice.Kind.FEE_REMINDER,
                resolved_at__isnull=True,
            ).exists()
        )

    def test_a_pending_reminder_is_listed_in_notices(self):
        admin = _open_finance(self.club, "fee-family-notice")
        self._fee()
        row = OnboardingSubmission.objects.get(pk=self._post().data["id"])
        with patch("licenses.weasyprint_adapter.write_pdf", return_value=b"%PDF"):
            with patch("accounts.email_utils.send_resend_email"):
                approve_child_enrolment(row, fee_id=None, decide_later=True)
        from members.test_verification import _open_grace

        _open_grace(admin)
        self.client.force_authenticate(user=admin)
        notices = self.client.get("/api/notices/")
        self.assertEqual(notices.status_code, 200, notices.data)
        self.assertTrue(any(item["kind"] == "fee_reminder" for item in notices.data))


class AdultFeeReminderTests(AdultJoinTests):
    def _file(self):
        response = self._post()
        self.assertEqual(response.status_code, 201, response.data)
        return OnboardingSubmission.objects.get(pk=response.data["id"])

    def test_an_adult_can_decide_the_fee_later(self):
        _open_finance(self.club, "fee-adult-admin")
        MembershipFee.objects.create(club=self.club, name="Adult", amount="180.00", year=2026, is_active=True)
        row = self._file()
        with patch("licenses.weasyprint_adapter.write_pdf", return_value=b"%PDF-adult"):
            approve_adult_enrolment(row, decide_later=True)
        member = Member.objects.get(email=ADULT_EMAIL)
        reminder = BillingReminder.objects.get(club=self.club, member=member)
        self.assertEqual(reminder.due_on, one_month_after(timezone.localdate()))
        self.assertIsNone(member.club_record.membership_fee_id)

    def test_an_adult_fee_is_assigned_when_chosen(self):
        fee = MembershipFee.objects.create(club=self.club, name="Adult", amount="180.00", year=2026, is_active=True)
        row = self._file()
        with patch("licenses.weasyprint_adapter.write_pdf", return_value=b"%PDF-adult"):
            approve_adult_enrolment(row, fee_id=fee.id)
        member = Member.objects.get(email=ADULT_EMAIL)
        self.assertEqual(member.club_record.membership_fee_id, fee.id)
        self.assertFalse(BillingReminder.objects.exists())
