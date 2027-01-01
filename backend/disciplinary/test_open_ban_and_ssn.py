"""Open-ended bans and sanctions that follow the SSN key. Fake names only."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.utils import timezone
from rest_framework.authtoken.models import Token

from clubmgmt.models import MemberRecord
from clubmgmt.onboarding_models import ClubOnboardingSettings, ClubRulesVersion, JoinEmailProof
from licenses.cancellations import license_activation_blocked
from licenses.models import License, LicensePrice, LicenseType, LicenseTypePolicy
from licenses.policy import validate_member_license_order
from members.club_data_import import check_upload, parse_upload
from members.models import Member, MemberTransfer
from members.transfers import accept_transfer, create_transfer
from members.ssn_countries import luxembourg_check_digits
from members.ssn_identity import ssn_hmac
from ops.models import OpsAuditLog

from .holds import member_hold_block, reactivate_ended_suspensions
from .models import DisciplinaryCase, DisciplinaryCaseEvent, LicenseHold
from .tests import DisciplinaryTestCase
from .workflow import close_due_defenses


def _lu(body: str) -> str:
    return body + luxembourg_check_digits(body)


class OpenBanAndSsnTests(DisciplinaryTestCase):
    def setUp(self):
        super().setUp()
        self.number = _lu("19960302012")
        self.other_number = _lu("19980404012")
        MemberRecord.objects.create(
            member=self.subject,
            social_security_country="LU",
            social_security_number=self.number,
        )
        self.license_type = LicenseType.objects.create(name="Annual Ban", code="annual-ban")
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

    def _auth_token(self, user, desk: str) -> None:
        token, _created = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}", HTTP_X_DESK=desk)

    def _draft(self, **extra):
        self._auth_token(self.owner, "ltf_admin")
        payload = {
            "subject_member": self.subject.id,
            "summary": "Missed the bow at the Example Open.",
            "proposed_sanction": "revocation",
            "suspend_immediately": False,
            "auto_suspend_after_defense": False,
            "defense_days": 14,
            "revocation_ban_days": 90,
            "revocation_ban_mode": "fixed",
            "appeal_days": 14,
        }
        payload.update(extra)
        created = self.client.post("/api/disciplinary/cases/", payload, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        return created.data

    def _notify_and_close_defense(self, case_id):
        with patch("disciplinary.mail.send_resend_email", return_value=(True, "")):
            sent = self.client.post(f"/api/disciplinary/cases/{case_id}/notify/")
        self.assertEqual(sent.status_code, 200, sent.data)
        case = DisciplinaryCase.objects.get(pk=case_id)
        case.defense_due_on = timezone.localdate() - timedelta(days=1)
        case.save(update_fields=["defense_due_on"])
        close_due_defenses()

    def _revoke(self, case_id, **extra):
        payload = {"decision": "revocation", "decision_reason": "Repeated refusal."}
        payload.update(extra)
        with patch("disciplinary.mail.send_resend_email", return_value=(True, "")):
            decided = self.client.post(
                f"/api/disciplinary/cases/{case_id}/decision/",
                payload,
                format="json",
            )
        self.assertEqual(decided.status_code, 200, decided.data)
        return decided.data

    def test_open_ended_ban_blocks_a_new_license_and_does_not_expire(self):
        row = self._draft(revocation_ban_mode="open_ended")
        self.assertEqual(row["revocation_ban_mode"], "open_ended")
        self.assertNotIn(self.number, str(row))
        self._notify_and_close_defense(row["id"])
        decided = self._revoke(row["id"], revocation_ban_mode="open_ended")
        self.assertIsNone(decided["revocation_ban_until"])
        self.assertEqual(decided["revocation_ban_mode"], "open_ended")
        self.license.refresh_from_db()
        self.assertEqual(self.license.status, License.Status.REVOKED)
        block = member_hold_block(self.subject)
        self.assertIsNotNone(block)
        self.assertTrue(block["open_ended"])
        self.assertIsNone(block["until"])
        with self.assertRaises(Exception):
            validate_member_license_order(
                member=self.subject,
                license_type=self.license_type,
                target_year=timezone.localdate().year,
            )
        hold = LicenseHold.objects.get(case_id=row["id"], kind="revocation")
        hold.ends_on = timezone.localdate() - timedelta(days=400)
        hold.save(update_fields=["ends_on"])
        reactivate_ended_suspensions(timezone.localdate() + timedelta(days=800))
        hold.refresh_from_db()
        self.assertIsNone(hold.lifted_at)
        self.assertIsNotNone(member_hold_block(self.subject))

    def test_closing_an_open_ended_ban_needs_a_reason_and_is_audited(self):
        row = self._draft(revocation_ban_mode="open_ended")
        self._notify_and_close_defense(row["id"])
        self._revoke(row["id"], revocation_ban_mode="open_ended")
        missing = self.client.post(f"/api/disciplinary/cases/{row['id']}/lift/", {}, format="json")
        self.assertEqual(missing.status_code, 400)
        with patch("disciplinary.mail.send_resend_email", return_value=(True, "")):
            lifted = self.client.post(
                f"/api/disciplinary/cases/{row['id']}/lift/",
                {"lift_reason": "The committee closed the ban."},
                format="json",
            )
        self.assertEqual(lifted.status_code, 200, lifted.data)
        self.assertTrue(
            DisciplinaryCaseEvent.objects.filter(case_id=row["id"], action="ban_closed").exists()
        )
        audit = OpsAuditLog.objects.get(action="disciplinary.ban_closed", target_id=str(row["id"]))
        self.assertEqual(audit.actor_id, self.owner.id)
        self.assertNotIn(self.number, str(audit.metadata))
        self.assertIsNone(member_hold_block(self.subject))

    def test_dated_ban_lift_still_needs_a_reason(self):
        row = self._draft()
        self._notify_and_close_defense(row["id"])
        self._revoke(row["id"])
        missing = self.client.post(f"/api/disciplinary/cases/{row['id']}/lift/", {}, format="json")
        self.assertEqual(missing.status_code, 400)

    def test_draft_warns_when_the_subject_has_no_social_security_number(self):
        bare = Member.objects.create(
            club=self.club,
            first_name="Noa",
            last_name="Keller",
            date_of_birth=date(1998, 4, 4),
        )
        row = self._draft(subject_member=bare.id)
        self.assertTrue(row["subject_ssn_missing"])
        search = self.client.get(f"/api/disciplinary/members/?q=Keller&club={self.club.id}")
        self.assertEqual(search.status_code, 200)
        bare_row = next(item for item in search.data if item["id"] == bare.id)
        self.assertTrue(bare_row["ssn_missing"])
        self.assertNotIn("ssn_key", bare_row)
        self.assertNotIn(self.other_number, str(search.data))
        MemberRecord.objects.create(
            member=bare,
            social_security_country="LU",
            social_security_number=self.other_number,
        )
        self._auth_token(self.owner, "ltf_admin")
        detail = self.client.get(f"/api/disciplinary/cases/{row['id']}/")
        self.assertEqual(detail.status_code, 200)
        self.assertFalse(detail.data["subject_ssn_missing"])
        case = DisciplinaryCase.objects.get(pk=row["id"])
        self.assertEqual(case.subject_ssn_key, ssn_hmac("LU", self.other_number))
        self.assertNotIn(self.other_number, case.subject_ssn_key)

    def _second_member_after_ssn_change(self):
        row = self._draft(revocation_ban_mode="open_ended")
        self._notify_and_close_defense(row["id"])
        self._revoke(row["id"], revocation_ban_mode="open_ended")
        record = self.subject.club_record
        record.social_security_number = self.other_number
        record.social_security_country = "LU"
        record.save()
        twin = Member.objects.create(
            club=self.other_club,
            first_name="Lea",
            last_name="Keller",
            date_of_birth=date(1996, 3, 2),
        )
        MemberRecord.objects.create(
            member=twin,
            social_security_country="LU",
            social_security_number=self.number,
        )
        return row, twin

    def test_same_ssn_in_another_club_is_blocked_on_every_order_path(self):
        _row, twin = self._second_member_after_ssn_change()
        self.assertIsNotNone(member_hold_block(twin))
        with self.assertRaises(Exception):
            validate_member_license_order(
                member=twin,
                license_type=self.license_type,
                target_year=timezone.localdate().year,
            )
        self._auth_token(self.owner, "ltf_admin")
        created = self.client.post(
            "/api/licenses/",
            {
                "member": twin.id,
                "club": self.other_club.id,
                "license_type": self.license_type.id,
                "year": timezone.localdate().year,
                "status": "pending",
            },
            format="json",
        )
        self.assertEqual(created.status_code, 400, created.data)
        self.assertIn("cannot receive a new license", str(created.data).lower())
        self.assertNotIn("Repeated refusal", str(created.data))
        self.assertNotIn(self.number, str(created.data))
        pending = License.objects.create(
            member=twin,
            club=self.other_club,
            license_type=self.license_type,
            year=timezone.localdate().year,
            start_date=date(timezone.localdate().year, 1, 1),
            end_date=date(timezone.localdate().year, 12, 31),
            status=License.Status.PENDING,
        )
        self.assertTrue(license_activation_blocked(pending))

    def test_join_flow_refuses_a_sanctioned_social_security_number(self):
        import hashlib
        import json

        self._second_member_after_ssn_change()
        settings = ClubOnboardingSettings.objects.create(club=self.other_club, public_link_enabled=True)
        ClubRulesVersion.objects.create(
            club=self.other_club,
            version=1,
            effective_on=timezone.localdate(),
            url="https://example.test/rules",
            sha256="ab" * 32,
            is_current=True,
            created_by=self.owner,
        )
        proof = "proof-token-example"
        JoinEmailProof.objects.create(
            club=self.other_club,
            email="lea.keller@example.test",
            token_hash=hashlib.sha256(proof.encode("utf-8")).hexdigest(),
            expires_at=timezone.now() + timedelta(hours=2),
        )
        self.client.credentials()
        refused = self.client.post(
            f"/api/club-management/onboarding/public/{settings.link_token}/adult/",
            {
                "proof": proof,
                "last_name": "Keller",
                "first_name": "Lea",
                "date_of_birth": "1996-03-02",
                "sex": "F",
                "nationality": "LU",
                "ssn_country": "LU",
                "social_security_number": self.number,
                "address": json.dumps(
                    {
                        "postal_code": "1234",
                        "locality": "Exampleville",
                        "street": "Rue des Exemples",
                        "house_number": "12",
                        "country": "LU",
                    }
                ),
                "phone_mobile": "621000000",
                "emergency": "[]",
                "publication": json.dumps(
                    {"publish_social": False, "publish_webpage": True, "publish_print": False}
                ),
                "health_none": "true",
                "health_consent": "true",
                "rules_accepted": "true",
            },
            format="multipart",
        )
        self.assertEqual(refused.status_code, 400, refused.data)
        self.assertIn("ssn_unaccepted", str(refused.data))
        self.assertNotIn("Repeated refusal", str(refused.data))
        self.assertNotIn(self.number, str(refused.data))

    def test_creating_a_member_with_a_sanctioned_number_is_blocked(self):
        row = self._draft(revocation_ban_mode="open_ended")
        self._notify_and_close_defense(row["id"])
        self._revoke(row["id"], revocation_ban_mode="open_ended")
        record = self.subject.club_record
        record.social_security_number = self.other_number
        record.social_security_country = "LU"
        record.save()
        self._auth_token(self.other_admin, f"club_admin:{self.other_club.id}")
        created = self.client.post(
            "/api/members/",
            {
                "first_name": "Lea",
                "last_name": "Keller",
                "club": self.other_club.id,
                "date_of_birth": "1996-03-02",
                "sex": "F",
                "social_security_number": self.number,
                "social_security_country": "LU",
            },
            format="json",
        )
        self.assertEqual(created.status_code, 400, created.data)
        self.assertIn("license_hold_active", str(created.data))
        self.assertNotIn(self.number, str(created.data))
        self.assertNotIn("Repeated refusal", str(created.data))

    def test_child_join_refuses_a_sanctioned_social_security_number(self):
        from clubmgmt.onboarding_child import _unique_numbers
        from clubmgmt.onboarding_code import JoinCodeError

        self._second_member_after_ssn_change()
        with self.assertRaises(JoinCodeError) as caught:
            _unique_numbers([("LU", self.number)])
        self.assertEqual(caught.exception.code, "ssn_unaccepted")

    def test_transfer_keeps_the_block_on_the_destination_club(self):
        row = self._draft(revocation_ban_mode="open_ended")
        self._notify_and_close_defense(row["id"])
        self._revoke(row["id"], revocation_ban_mode="open_ended")
        with patch("members.transfers.send_member_transfer_request_email"), patch(
            "members.transfers.send_member_transfer_status_email"
        ):
            created = create_transfer(
                user=self.club_admin,
                member_id=self.subject.id,
                to_club_id=self.other_club.id,
                fee_amount="0",
                note="Move Lea.",
            )
            transfer = MemberTransfer.objects.get(pk=created["id"])
            accept_transfer(user=self.other_admin, transfer_id=transfer.id)
        self.subject.refresh_from_db()
        self.assertEqual(self.subject.club_id, self.other_club.id)
        self.assertIsNotNone(member_hold_block(self.subject))
        with self.assertRaises(Exception):
            validate_member_license_order(
                member=self.subject,
                license_type=self.license_type,
                target_year=timezone.localdate().year,
            )

    def test_import_refuses_a_sanctioned_social_security_number(self):
        self._second_member_after_ssn_change()
        raw = (
            "last_name,first_name,date_of_birth,social_security_number,social_security_country\n"
            f"KELLER,Lea,1996-03-02,{self.number},LU\n"
        ).encode()
        report = check_upload(parse_upload(raw, "csv"), self.other_club.id, {})
        row = report["rows"][0]
        self.assertIn("license_hold_active", row["codes"])
        self.assertNotIn(self.number, str(report))
        self.assertNotIn("Repeated refusal", str(report))

    def test_changing_the_ssn_keeps_the_old_key_blocked(self):
        row = self._draft(revocation_ban_mode="open_ended")
        self._notify_and_close_defense(row["id"])
        self._revoke(row["id"], revocation_ban_mode="open_ended")
        old_key = ssn_hmac("LU", self.number)
        record = self.subject.club_record
        record.social_security_number = self.other_number
        record.save()
        case = DisciplinaryCase.objects.get(pk=row["id"])
        self.assertEqual(case.subject_ssn_key, ssn_hmac("LU", self.other_number))
        self.assertIn(old_key, case.previous_ssn_keys)
        self.assertIsNotNone(member_hold_block(self.subject))
        twin = Member.objects.create(
            club=self.other_club,
            first_name="Lea",
            last_name="Keller",
            date_of_birth=date(1996, 3, 2),
        )
        MemberRecord.objects.create(
            member=twin,
            social_security_country="LU",
            social_security_number=self.number,
        )
        case.refresh_from_db()
        self.assertEqual(case.subject_ssn_key, ssn_hmac("LU", self.other_number))
        self.assertIn(old_key, case.previous_ssn_keys)
        self.assertIsNotNone(member_hold_block(twin))

    def test_lifting_clears_the_block_for_every_matching_record(self):
        row, twin = self._second_member_after_ssn_change()
        self.assertIsNotNone(member_hold_block(twin))
        with patch("disciplinary.mail.send_resend_email", return_value=(True, "")):
            lifted = self.client.post(
                f"/api/disciplinary/cases/{row['id']}/lift/",
                {"lift_reason": "Ban closed after review."},
                format="json",
            )
        self.assertEqual(lifted.status_code, 200, lifted.data)
        self.assertIsNone(member_hold_block(self.subject))
        self.assertIsNone(member_hold_block(twin))

    def test_same_ssn_account_cannot_see_the_case(self):
        twin_user = self.member_user
        row, twin = self._second_member_after_ssn_change()
        twin.user = twin_user
        # The original subject already owns this login. Link a second login instead.
        from accounts.models import User

        other_login = User.objects.create_user(
            username="twin-login",
            password="pass12345",
            role=User.Roles.MEMBER,
            email="twin.login@example.test",
        )
        twin.user = other_login
        twin.save(update_fields=["user"])
        self._auth_token(other_login, "member")
        hidden = self.client.get(f"/api/disciplinary/cases/{row['id']}/")
        self.assertEqual(hidden.status_code, 404)
        self._auth_token(self.owner, "ltf_admin")
        listed = self.client.get("/api/disciplinary/cases/")
        self.assertNotIn(self.number, str(listed.data))
        self.assertNotIn("social_security_number", str(listed.data))

    def test_member_search_filters_by_club(self):
        self._auth_token(self.owner, "ltf_admin")
        clubs = self.client.get("/api/disciplinary/clubs/")
        self.assertEqual(clubs.status_code, 200)
        self.assertTrue(any(item["name"] == "Other Dojang" for item in clubs.data))
        rows = self.client.get(f"/api/disciplinary/members/?club={self.other_club.id}")
        self.assertEqual(rows.status_code, 200)
        ids = [item["id"] for item in rows.data]
        self.assertIn(self.other_member.id, ids)
        self.assertNotIn(self.subject.id, ids)
        found = self.client.get("/api/disciplinary/members/?q=Keller")
        self.assertEqual(found.status_code, 200)
        subject_row = next(item for item in found.data if item["id"] == self.subject.id)
        self.assertFalse(subject_row["ssn_missing"])
        self.assertNotIn(self.number, str(found.data))

    def test_ssn_attach_receiver_stays_connected(self):
        import gc

        from django.db.models.signals import post_save

        gc.collect()
        uids = [item[0][0] if isinstance(item[0], tuple) else item[0] for item in post_save.receivers]
        self.assertIn("disciplinary_attach_ssn_key", uids)
