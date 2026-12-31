"""License holds, ordering blocks, print refusal, and public verify. Fake names only."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.utils import timezone
from rest_framework.authtoken.models import Token

from licenses.models import CreditNote, Invoice, License, LicensePrice, LicenseType, LicenseTypePolicy, Order, OrderItem
from licenses.policy import validate_member_license_order
from licenses.tasks import activate_eligible_paid_licenses
from members.models import Member

from .holds import (
    auto_suspend_after_defense,
    investigation_open_for_member,
    public_verify_payload,
    reactivate_ended_suspensions,
)
from .models import DisciplinaryCase, LicenseHold
from .tests import DisciplinaryTestCase
from .workflow import close_due_defenses


class DisciplinaryLicenseEffectTests(DisciplinaryTestCase):
    def setUp(self):
        super().setUp()
        self.subject.email = "lea.keller@example.test"
        self.subject.save(update_fields=["email"])
        self.license_type = LicenseType.objects.create(name="Annual Hold", code="annual-hold")
        LicenseTypePolicy.objects.create(license_type=self.license_type)
        LicensePrice.objects.create(
            license_type=self.license_type,
            amount=Decimal("30.00"),
            currency="EUR",
            effective_from=date(2026, 1, 1),
            created_by=self.owner,
        )
        self.license = License.objects.create(
            member=self.subject,
            club=self.club,
            license_type=self.license_type,
            year=timezone.localdate().year,
            start_date=date(timezone.localdate().year, 1, 1),
            end_date=date(timezone.localdate().year, 12, 31),
            status=License.Status.ACTIVE,
        )
        self.case.status = DisciplinaryCase.Status.CLOSED
        self.case.save(update_fields=["status"])
        self.other_case.status = DisciplinaryCase.Status.CLOSED
        self.other_case.save(update_fields=["status"])

    def _draft(self, **extra):
        self._auth(self.owner, "ltf_admin")
        payload = {
            "subject_member": self.subject.id,
            "summary": "Missed the bow at the Example Open.",
            "proposed_sanction": "suspension",
            "suspend_immediately": False,
            "auto_suspend_after_defense": False,
            "defense_days": 14,
            "revocation_ban_days": 90,
            "appeal_days": 14,
        }
        payload.update(extra)
        created = self.client.post("/api/disciplinary/cases/", payload, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        return created.data

    def _notify(self, case_id):
        with patch("disciplinary.mail.send_resend_email", return_value=(True, "")):
            sent = self.client.post(f"/api/disciplinary/cases/{case_id}/notify/")
        self.assertEqual(sent.status_code, 200, sent.data)
        return sent.data

    def _close_defense(self, case_id):
        case = DisciplinaryCase.objects.get(pk=case_id)
        case.defense_due_on = timezone.localdate() - timedelta(days=1)
        case.save(update_fields=["defense_due_on"])
        close_due_defenses()

    def test_immediate_suspension_sets_the_license_suspended(self):
        row = self._draft(suspend_immediately=True)
        self._notify(row["id"])
        self.license.refresh_from_db()
        self.assertEqual(self.license.status, License.Status.SUSPENDED)
        self.assertTrue(LicenseHold.objects.filter(case_id=row["id"], kind="provisional_suspension").exists())
        self.assertTrue(investigation_open_for_member(self.subject.id))

    def test_draft_does_not_show_investigation(self):
        self._draft()
        self.assertFalse(investigation_open_for_member(self.subject.id))
        self.license.refresh_from_db()
        self.assertEqual(self.license.status, License.Status.ACTIVE)

    def test_notice_without_immediate_keeps_the_license_active_and_marks_investigation(self):
        row = self._draft()
        self._notify(row["id"])
        self.license.refresh_from_db()
        self.assertEqual(self.license.status, License.Status.ACTIVE)
        self.assertTrue(investigation_open_for_member(self.subject.id))
        self._auth(self.club_admin, f"club_admin:{self.club.id}")
        listed = self.client.get(f"/api/licenses/?member_id={self.subject.id}")
        self.assertEqual(listed.status_code, 200, listed.data)
        rows = listed.data["results"] if isinstance(listed.data, dict) else listed.data
        match = next(item for item in rows if item["id"] == self.license.id)
        self.assertTrue(match["under_investigation"])
        self.assertNotIn("summary", match)
        self.assertNotIn("Missed the bow", str(match))

    def test_subject_sees_investigation_without_case_facts_on_the_license(self):
        row = self._draft()
        self._notify(row["id"])
        token, _created = Token.objects.get_or_create(user=self.member_user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}", HTTP_X_DESK="member")
        listed = self.client.get("/api/licenses/")
        self.assertEqual(listed.status_code, 200, listed.data)
        rows = listed.data["results"] if isinstance(listed.data, dict) else listed.data
        match = next(item for item in rows if item["id"] == self.license.id)
        self.assertTrue(match["under_investigation"])
        hidden = self.client.get(f"/api/disciplinary/cases/{row['id']}/")
        self.assertEqual(hidden.status_code, 404)

    def test_suspension_decision_and_early_lift_restore_an_in_date_license(self):
        row = self._draft()
        self._notify(row["id"])
        self._close_defense(row["id"])
        today = timezone.localdate()
        decided = self.client.post(
            f"/api/disciplinary/cases/{row['id']}/decision/",
            {
                "decision": "suspension",
                "decision_reason": "Unsafe kick.",
                "suspension_starts_on": today.isoformat(),
                "suspension_ends_on": (today + timedelta(days=10)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(decided.status_code, 200, decided.data)
        self.license.refresh_from_db()
        self.assertEqual(self.license.status, License.Status.SUSPENDED)
        lifted = self.client.post(
            f"/api/disciplinary/cases/{row['id']}/lift/",
            {"lift_reason": "Medical clearance received."},
            format="json",
        )
        self.assertEqual(lifted.status_code, 200, lifted.data)
        self.license.refresh_from_db()
        self.assertEqual(self.license.status, License.Status.ACTIVE)

    def test_ended_suspension_expires_when_the_license_dates_have_passed(self):
        self.license.end_date = timezone.localdate() - timedelta(days=1)
        self.license.save(update_fields=["end_date"])
        row = self._draft()
        self._notify(row["id"])
        self._close_defense(row["id"])
        today = timezone.localdate()
        decided = self.client.post(
            f"/api/disciplinary/cases/{row['id']}/decision/",
            {
                "decision": "suspension",
                "decision_reason": "Unsafe kick.",
                "suspension_starts_on": (today - timedelta(days=5)).isoformat(),
                "suspension_ends_on": (today - timedelta(days=1)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(decided.status_code, 200, decided.data)
        first = reactivate_ended_suspensions()
        second = reactivate_ended_suspensions()
        self.license.refresh_from_db()
        self.assertEqual(self.license.status, License.Status.EXPIRED)
        self.assertGreaterEqual(first, 1)
        self.assertEqual(second, 0)

    def test_revocation_keeps_the_fee_paid_and_writes_no_credit_note(self):
        order = Order.objects.create(
            club=self.club,
            member=self.subject,
            ledger=Order.Ledger.FEDERATION,
            status=Order.Status.PAID,
            currency="EUR",
            subtotal=Decimal("30.00"),
            tax_total=Decimal("0.00"),
            total=Decimal("30.00"),
        )
        OrderItem.objects.create(
            order=order,
            license=self.license,
            description="Annual Hold license",
            price_snapshot=Decimal("30.00"),
            quantity=1,
        )
        invoice = Invoice.objects.create(
            order=order,
            club=self.club,
            member=self.subject,
            status=Invoice.Status.PAID,
            currency="EUR",
            subtotal=Decimal("30.00"),
            tax_total=Decimal("0.00"),
            total=Decimal("30.00"),
            issued_at=timezone.now(),
            paid_at=timezone.now(),
        )
        row = self._draft(proposed_sanction="revocation")
        self._notify(row["id"])
        self._close_defense(row["id"])
        decided = self.client.post(
            f"/api/disciplinary/cases/{row['id']}/decision/",
            {"decision": "revocation", "decision_reason": "Repeated refusal."},
            format="json",
        )
        self.assertEqual(decided.status_code, 200, decided.data)
        self.license.refresh_from_db()
        invoice.refresh_from_db()
        self.assertEqual(self.license.status, License.Status.REVOKED)
        self.assertEqual(invoice.status, Invoice.Status.PAID)
        self.assertEqual(CreditNote.objects.filter(invoice=invoice).count(), 0)

    def test_every_order_path_is_blocked_while_a_hold_is_open(self):
        row = self._draft(suspend_immediately=True)
        self._notify(row["id"])
        self._auth(self.finance, "ltf_finance")
        created = self.client.post(
            "/api/orders/",
            {
                "club": self.club.id,
                "member": self.subject.id,
                "currency": "EUR",
                "items": [
                    {
                        "license_type": self.license_type.id,
                        "year": timezone.localdate().year,
                        "price_snapshot": "30.00",
                        "quantity": 1,
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(created.status_code, 400, created.data)
        self.assertIn("cannot receive a new license", str(created.data).lower())
        self._auth(self.club_admin, f"club_admin:{self.club.id}")
        batch = self.client.post(
            "/api/club-orders/batch/",
            {
                "club": self.club.id,
                "license_type": self.license_type.id,
                "member_ids": [self.subject.id],
                "year": timezone.localdate().year,
            },
            format="json",
        )
        self.assertEqual(batch.status_code, 400, batch.data)
        eligibility = self.client.post(
            "/api/club-orders/eligibility/",
            {
                "club": self.club.id,
                "member_ids": [self.subject.id],
                "year": timezone.localdate().year,
            },
            format="json",
        )
        self.assertEqual(eligibility.status_code, 200, eligibility.data)
        self.assertIn("license_hold_active", str(eligibility.data))
        self._auth(self.owner, "ltf_admin")
        with self.assertRaises(Exception):
            validate_member_license_order(
                member=self.subject,
                license_type=self.license_type,
                target_year=timezone.localdate().year,
            )
        manual = self.client.post(
            "/api/licenses/",
            {
                "member": self.subject.id,
                "club": self.club.id,
                "license_type": self.license_type.id,
                "year": timezone.localdate().year,
                "status": "pending",
            },
            format="json",
        )
        self.assertEqual(manual.status_code, 400, manual.data)

    def test_paid_pending_stays_pending_and_unpaid_order_is_not_cancelled(self):
        pending = License.objects.create(
            member=self.subject,
            club=self.club,
            license_type=self.license_type,
            year=timezone.localdate().year,
            start_date=date(timezone.localdate().year, 1, 1),
            end_date=date(timezone.localdate().year, 12, 31),
            status=License.Status.PENDING,
        )
        paid = Order.objects.create(
            club=self.club,
            member=self.subject,
            ledger=Order.Ledger.FEDERATION,
            status=Order.Status.PAID,
            currency="EUR",
            subtotal=Decimal("30.00"),
            tax_total=Decimal("0.00"),
            total=Decimal("30.00"),
        )
        OrderItem.objects.create(
            order=paid,
            license=pending,
            description="Annual Hold license",
            price_snapshot=Decimal("30.00"),
            quantity=1,
        )
        unpaid_license = License.objects.create(
            member=self.other_member,
            club=self.other_club,
            license_type=self.license_type,
            year=timezone.localdate().year,
            start_date=date(timezone.localdate().year, 1, 1),
            end_date=date(timezone.localdate().year, 12, 31),
            status=License.Status.PENDING,
        )
        unpaid = Order.objects.create(
            club=self.other_club,
            member=self.other_member,
            ledger=Order.Ledger.FEDERATION,
            status=Order.Status.PENDING,
            currency="EUR",
            subtotal=Decimal("30.00"),
            tax_total=Decimal("0.00"),
            total=Decimal("30.00"),
        )
        OrderItem.objects.create(
            order=unpaid,
            license=unpaid_license,
            description="Annual Hold license",
            price_snapshot=Decimal("30.00"),
            quantity=1,
        )
        row = self._draft(suspend_immediately=True)
        self._notify(row["id"])
        activate_eligible_paid_licenses()
        pending.refresh_from_db()
        paid.refresh_from_db()
        unpaid.refresh_from_db()
        self.assertEqual(pending.status, License.Status.PENDING)
        self.assertEqual(paid.status, Order.Status.PAID)
        self.assertEqual(unpaid.status, Order.Status.PENDING)

    def test_auto_suspend_runs_only_when_the_opening_checkbox_asked_for_it(self):
        skipped = self._draft(auto_suspend_after_defense=False)
        self._notify(skipped["id"])
        case = DisciplinaryCase.objects.get(pk=skipped["id"])
        case.defense_due_on = timezone.localdate() - timedelta(days=1)
        case.save(update_fields=["defense_due_on"])
        close_due_defenses()
        self.assertEqual(auto_suspend_after_defense(), 0)
        self.license.refresh_from_db()
        self.assertEqual(self.license.status, License.Status.ACTIVE)

        asked = self._draft(auto_suspend_after_defense=True, subject_member=self.other_member.id)
        other_license = License.objects.create(
            member=self.other_member,
            club=self.other_club,
            license_type=self.license_type,
            year=timezone.localdate().year,
            start_date=date(timezone.localdate().year, 1, 1),
            end_date=date(timezone.localdate().year, 12, 31),
            status=License.Status.ACTIVE,
        )
        self.other_member.email = "marc.weber@example.test"
        self.other_member.save(update_fields=["email"])
        self._notify(asked["id"])
        asked_case = DisciplinaryCase.objects.get(pk=asked["id"])
        asked_case.defense_due_on = timezone.localdate() - timedelta(days=1)
        asked_case.save(update_fields=["defense_due_on"])
        close_due_defenses()
        self.assertEqual(auto_suspend_after_defense(), 1)
        self.assertEqual(auto_suspend_after_defense(), 0)
        other_license.refresh_from_db()
        self.assertEqual(other_license.status, License.Status.SUSPENDED)

    def test_print_and_preview_refuse_a_suspended_license(self):
        row = self._draft(suspend_immediately=True)
        self._notify(row["id"])
        self._auth(self.owner, "ltf_admin")
        pdf = self.client.get(f"/api/licenses/{self.license.id}/card-pdf/")
        self.assertEqual(pdf.status_code, 409, pdf.data)
        self.assertIn("not valid", str(pdf.data).lower())
        preview = self.client.get(f"/api/members/{self.subject.id}/license-card-preview/?license_id={self.license.id}")
        self.assertEqual(preview.status_code, 409, preview.data)

    def test_public_verify_says_not_valid_without_naming_the_sanction(self):
        self.client.credentials()
        active = self.client.get(f"/api/public/verify-license/{self.license.id}/")
        self.assertEqual(active.status_code, 200, active.data)
        self.assertEqual(active.data["status"], "valid")
        self.assertEqual(active.data["year"], self.license.year)
        self.assertEqual(active.data["license_type_name"], "Annual Hold")
        self.assertNotIn("member", active.data)
        self.assertNotIn("first_name", active.data)
        self.assertNotIn("Keller", str(active.data))
        self.assertNotIn("start_date", active.data)
        self.assertNotIn("end_date", active.data)
        self.license.status = License.Status.SUSPENDED
        self.license.save(update_fields=["status"])
        suspended = self.client.get(f"/api/public/verify-license/{self.license.id}/")
        self.assertEqual(suspended.data["status"], "not_valid")
        self.assertFalse(suspended.data["valid"])
        self.assertNotIn("suspended", str(suspended.data).lower())
        missing = self.client.get("/api/public/verify-license/999999/")
        self.assertEqual(missing.status_code, 200)
        self.assertEqual(missing.data["status"], "not_valid")
        self.assertIsNone(missing.data["year"])
        payload = public_verify_payload(self.license.id)
        self.assertNotIn("case", payload)
        self.assertNotIn("reason", payload)

    def test_ban_lift_allows_a_new_order_and_the_revoked_row_stays_revoked(self):
        row = self._draft(proposed_sanction="revocation")
        self._notify(row["id"])
        self._close_defense(row["id"])
        decided = self.client.post(
            f"/api/disciplinary/cases/{row['id']}/decision/",
            {"decision": "revocation", "decision_reason": "Repeated refusal."},
            format="json",
        )
        self.assertEqual(decided.status_code, 200, decided.data)
        lifted = self.client.post(
            f"/api/disciplinary/cases/{row['id']}/lift/",
            {"lift_reason": "Ban lifted after review."},
            format="json",
        )
        self.assertEqual(lifted.status_code, 200, lifted.data)
        self.license.refresh_from_db()
        self.assertEqual(self.license.status, License.Status.REVOKED)
        validate_member_license_order(
            member=self.subject,
            license_type=self.license_type,
            target_year=timezone.localdate().year,
        )
