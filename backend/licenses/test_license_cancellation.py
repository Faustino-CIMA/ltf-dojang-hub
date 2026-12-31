from datetime import timedelta
from decimal import Decimal

from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework.authtoken.models import Token

from accounts.models import DeskGrant, User
from clubs.models import Club
from licenses.models import (
    CreditNote,
    CreditNoteLine,
    Invoice,
    License,
    LicenseCancellationRequest,
    LicenseHistoryEvent,
    LicenseType,
    Order,
    OrderItem,
    Payment,
)
from members.models import AdminNotice, Member


class LicenseCancellationTests(APITestCase):
    def setUp(self):
        self.ltf = User.objects.create_user(
            username="cancel-ltf",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.finance = User.objects.create_user(
            username="cancel-finance",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
            first_name="Lea",
            last_name="Finance",
        )
        self.club_admin = User.objects.create_user(
            username="cancel-club",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.other_admin = User.objects.create_user(
            username="cancel-other",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.dual = User.objects.create_user(
            username="cancel-dual",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        today = timezone.localdate()
        DeskGrant.objects.create(
            user=self.dual,
            desk=DeskGrant.Desk.LTF_FINANCE,
            level=DeskGrant.Level.FULL,
            source=DeskGrant.Source.MANUAL,
            valid_from=today - timedelta(days=1),
        )
        self.club = Club.objects.create(name="Cancel Club", created_by=self.ltf)
        self.other_club = Club.objects.create(name="Other Cancel Club", created_by=self.ltf)
        self.club.admins.add(self.club_admin)
        self.other_club.admins.add(self.other_admin)
        self.license_type = LicenseType.objects.create(name="Cancel Annual", code="cancel-annual")
        self.member_a = Member.objects.create(club=self.club, first_name="Ada", last_name="Sample")
        self.member_b = Member.objects.create(club=self.club, first_name="Bea", last_name="Sample")
        self.member_c = Member.objects.create(club=self.other_club, first_name="Cara", last_name="Sample")

    def _auth(self, user, desk):
        token, _created = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}", HTTP_X_DESK=desk)

    def _license(self, member, club, status=License.Status.ACTIVE):
        return License.objects.create(
            member=member,
            club=club,
            license_type=self.license_type,
            year=2026,
            status=status,
        )

    def _billed(self, licenses, *, invoice_status, paid=False, club=None):
        club = club or self.club
        total = Decimal("30.00") * len(licenses)
        order = Order.objects.create(
            club=club,
            ledger=Order.Ledger.FEDERATION,
            status=Order.Status.PAID if paid else Order.Status.PENDING,
            currency="EUR",
            subtotal=total,
            tax_total=Decimal("0.00"),
            total=total,
        )
        items = []
        for license_record in licenses:
            items.append(
                OrderItem.objects.create(
                    order=order,
                    license=license_record,
                    description="Annual license",
                    price_snapshot=Decimal("30.00"),
                    quantity=1,
                )
            )
        invoice = Invoice.objects.create(
            order=order,
            club=club,
            status=invoice_status,
            currency="EUR",
            subtotal=total,
            tax_total=Decimal("0.00"),
            total=total,
            issued_at=timezone.now(),
            paid_at=timezone.now() if paid else None,
        )
        if paid:
            Payment.objects.create(
                invoice=invoice,
                order=order,
                amount=total,
                currency="EUR",
                status=Payment.Status.PAID,
                paid_at=timezone.now(),
            )
        return invoice, items

    def test_manual_license_stays_deletable_and_billed_license_is_not(self):
        manual = self._license(self.member_a, self.club)
        billed = self._license(self.member_b, self.club)
        self._billed([billed], invoice_status=Invoice.Status.PAID, paid=True)
        self._auth(self.ltf, "ltf_admin")
        manual_row = self.client.get(f"/api/licenses/{manual.id}/")
        billed_row = self.client.get(f"/api/licenses/{billed.id}/")
        self.assertEqual(manual_row.status_code, 200)
        self.assertTrue(manual_row.data["can_delete"])
        self.assertFalse(manual_row.data["can_request_cancellation"])
        self.assertFalse(billed_row.data["can_delete"])
        self.assertTrue(billed_row.data["can_request_cancellation"])
        blocked = self.client.delete(f"/api/licenses/{billed.id}/")
        self.assertEqual(blocked.status_code, 409)
        self.assertEqual(blocked.data["detail"], "license_in_use")

    def test_fourteen_licenses_on_one_invoice_become_one_grouped_request(self):
        licenses = [
            self._license(
                Member.objects.create(club=self.club, first_name=f"Member{chr(65 + index)}", last_name="Sample"),
                self.club,
            )
            for index in range(14)
        ]
        invoice, _items = self._billed(licenses, invoice_status=Invoice.Status.PAID, paid=True)
        self._auth(self.ltf, "ltf_admin")
        preview = self.client.post(
            "/api/license-cancellations/preview/",
            {"license_ids": [row.id for row in licenses]},
            format="json",
        )
        self.assertEqual(preview.status_code, 200, preview.data)
        self.assertEqual(len(preview.data["groups"]), 1)
        self.assertEqual(preview.data["groups"][0]["invoice_number"], invoice.invoice_number)
        self.assertEqual(preview.data["groups"][0]["total"], "420.00")
        created = self.client.post(
            "/api/license-cancellations/",
            {"license_ids": [row.id for row in licenses], "reason": "Duplicate annual licenses"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(len(created.data["requests"]), 1)
        self.assertEqual(created.data["requests"][0]["total"], "420.00")
        self.assertEqual(LicenseCancellationRequest.objects.count(), 1)
        listed = self.client.get(f"/api/licenses/{licenses[0].id}/")
        self.assertEqual(listed.data["cancellation_status"], "requested")
        self.assertFalse(listed.data["can_request_cancellation"])

    def test_selection_across_two_invoices_creates_one_request_per_invoice(self):
        first = self._license(self.member_a, self.club)
        second = self._license(self.member_b, self.club)
        invoice_a, _ = self._billed([first], invoice_status=Invoice.Status.ISSUED)
        invoice_b, _ = self._billed([second], invoice_status=Invoice.Status.PAID, paid=True)
        self._auth(self.ltf, "ltf_admin")
        created = self.client.post(
            "/api/license-cancellations/",
            {"license_ids": [first.id, second.id], "reason": "Two invoices"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.data)
        numbers = {row["invoice_number"] for row in created.data["requests"]}
        self.assertEqual(numbers, {invoice_a.invoice_number, invoice_b.invoice_number})

    def test_club_admin_can_request_only_own_club_and_cannot_approve(self):
        own = self._license(self.member_a, self.club)
        other = self._license(self.member_c, self.other_club)
        self._billed([own], invoice_status=Invoice.Status.PAID, paid=True)
        self._billed([other], invoice_status=Invoice.Status.PAID, paid=True, club=self.other_club)
        self._auth(self.club_admin, f"club_admin:{self.club.id}")
        refused = self.client.post(
            "/api/license-cancellations/",
            {"license_ids": [other.id], "reason": "Not my club"},
            format="json",
        )
        self.assertEqual(refused.status_code, 400)
        created = self.client.post(
            "/api/license-cancellations/",
            {"license_ids": [own.id], "reason": "Club duplicate"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.data)
        request_id = created.data["requests"][0]["id"]
        approve = self.client.post(f"/api/license-cancellations/{request_id}/approve/", {}, format="json")
        self.assertEqual(approve.status_code, 403)
        decline = self.client.post(
            f"/api/license-cancellations/{request_id}/decline/",
            {"reason": "No"},
            format="json",
        )
        self.assertEqual(decline.status_code, 403)
        listed = self.client.get("/api/license-cancellations/")
        self.assertEqual(listed.status_code, 403)

    def test_ltf_admin_cannot_approve_without_finance_desk(self):
        license_record = self._license(self.member_a, self.club)
        self._billed([license_record], invoice_status=Invoice.Status.ISSUED)
        self._auth(self.ltf, "ltf_admin")
        created = self.client.post(
            "/api/license-cancellations/",
            {"license_ids": [license_record.id], "reason": "Need credit"},
            format="json",
        )
        request_id = created.data["requests"][0]["id"]
        approve = self.client.post(f"/api/license-cancellations/{request_id}/approve/", {}, format="json")
        self.assertEqual(approve.status_code, 403)

    def test_pending_request_blocks_activation_and_a_second_request(self):
        license_record = self._license(self.member_a, self.club, status=License.Status.PENDING)
        self._billed([license_record], invoice_status=Invoice.Status.PAID, paid=True)
        self._auth(self.ltf, "ltf_admin")
        created = self.client.post(
            "/api/license-cancellations/",
            {"license_ids": [license_record.id], "reason": "Hold activation"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.data)
        again = self.client.post(
            "/api/license-cancellations/",
            {"license_ids": [license_record.id], "reason": "Again"},
            format="json",
        )
        self.assertEqual(again.status_code, 400)
        self.assertEqual(again.data["detail"], "cancellation_already_pending")
        activated = self.client.patch(
            f"/api/licenses/{license_record.id}/",
            {"status": "active"},
            format="json",
        )
        self.assertEqual(activated.status_code, 400)
        license_record.refresh_from_db()
        self.assertEqual(license_record.status, License.Status.PENDING)

    def test_finance_approve_on_paid_invoice_credits_once_and_revokes(self):
        first = self._license(self.member_a, self.club)
        second = self._license(self.member_b, self.club)
        invoice, items = self._billed([first, second], invoice_status=Invoice.Status.PAID, paid=True)
        self._auth(self.ltf, "ltf_admin")
        created = self.client.post(
            "/api/license-cancellations/",
            {"license_ids": [first.id, second.id], "reason": "Duplicates"},
            format="json",
        )
        request_id = created.data["requests"][0]["id"]
        self._auth(self.finance, "ltf_finance")
        notices = self.client.get("/api/notices/")
        self.assertEqual(notices.status_code, 200)
        cancellation_notices = [row for row in notices.data if row.get("key") == "license_cancellation"]
        self.assertEqual(len(cancellation_notices), 1)
        self.assertEqual(cancellation_notices[0]["amount"], "60.00")
        approved = self.client.post(f"/api/license-cancellations/{request_id}/approve/", {}, format="json")
        self.assertEqual(approved.status_code, 200, approved.data)
        invoice.refresh_from_db()
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(first.status, License.Status.REVOKED)
        self.assertEqual(second.status, License.Status.REVOKED)
        self.assertEqual(invoice.credited_total(), Decimal("60.00"))
        self.assertEqual(invoice.money_to_return(), Decimal("60.00"))
        self.assertEqual(CreditNote.objects.filter(invoice=invoice).count(), 1)
        self.assertEqual(CreditNoteLine.objects.filter(order_item__in=items).count(), 2)
        history = LicenseHistoryEvent.objects.filter(license=first, event_type=LicenseHistoryEvent.EventType.REVOKED)
        self.assertTrue(history.exists())
        self.assertIn(approved.data["credit_number"], history.first().reason)
        again = self.client.post(f"/api/license-cancellations/{request_id}/approve/", {}, format="json")
        self.assertEqual(again.status_code, 400)
        self._auth(self.ltf, "ltf_admin")
        repeat = self.client.post(
            "/api/license-cancellations/",
            {"license_ids": [first.id], "reason": "Again"},
            format="json",
        )
        self.assertEqual(repeat.status_code, 400)
        self.assertEqual(repeat.data["detail"], "license_already_revoked")

    def test_finance_approve_on_issued_unpaid_invoice_lowers_outstanding(self):
        license_record = self._license(self.member_a, self.club, status=License.Status.PENDING)
        invoice, _items = self._billed([license_record], invoice_status=Invoice.Status.ISSUED)
        self._auth(self.club_admin, f"club_admin:{self.club.id}")
        created = self.client.post(
            "/api/license-cancellations/",
            {"license_ids": [license_record.id], "reason": "Unpaid duplicate"},
            format="json",
        )
        request_id = created.data["requests"][0]["id"]
        self._auth(self.finance, "ltf_finance")
        approved = self.client.post(f"/api/license-cancellations/{request_id}/approve/", {}, format="json")
        self.assertEqual(approved.status_code, 200, approved.data)
        invoice.refresh_from_db()
        license_record.refresh_from_db()
        self.assertEqual(license_record.status, License.Status.REVOKED)
        self.assertEqual(invoice.status, Invoice.Status.PAID)
        self.assertEqual(invoice.outstanding(), Decimal("0.00"))
        self.assertEqual(invoice.credited_total(), Decimal("30.00"))
        self.assertEqual(invoice.money_to_return(), Decimal("0.00"))

    def test_finance_can_exclude_a_line_before_approving(self):
        first = self._license(self.member_a, self.club)
        second = self._license(self.member_b, self.club)
        invoice, _items = self._billed([first, second], invoice_status=Invoice.Status.PAID, paid=True)
        self._auth(self.ltf, "ltf_admin")
        created = self.client.post(
            "/api/license-cancellations/",
            {"license_ids": [first.id, second.id], "reason": "Partial batch"},
            format="json",
        )
        request_id = created.data["requests"][0]["id"]
        keep_line = created.data["requests"][0]["lines"][0]["id"]
        self._auth(self.finance, "ltf_finance")
        approved = self.client.post(
            f"/api/license-cancellations/{request_id}/approve/",
            {"line_ids": [keep_line]},
            format="json",
        )
        self.assertEqual(approved.status_code, 200, approved.data)
        invoice.refresh_from_db()
        self.assertEqual(invoice.credited_total(), Decimal("30.00"))
        first.refresh_from_db()
        second.refresh_from_db()
        statuses = {first.status, second.status}
        self.assertEqual(statuses, {License.Status.REVOKED, License.Status.ACTIVE})

    def test_decline_leaves_licenses_and_invoice_untouched(self):
        license_record = self._license(self.member_a, self.club)
        invoice, _items = self._billed([license_record], invoice_status=Invoice.Status.PAID, paid=True)
        self._auth(self.ltf, "ltf_admin")
        created = self.client.post(
            "/api/license-cancellations/",
            {"license_ids": [license_record.id], "reason": "Please credit"},
            format="json",
        )
        request_id = created.data["requests"][0]["id"]
        self._auth(self.finance, "ltf_finance")
        declined = self.client.post(
            f"/api/license-cancellations/{request_id}/decline/",
            {"reason": "Keep the license"},
            format="json",
        )
        self.assertEqual(declined.status_code, 200, declined.data)
        license_record.refresh_from_db()
        invoice.refresh_from_db()
        self.assertEqual(license_record.status, License.Status.ACTIVE)
        self.assertEqual(invoice.credited_total(), Decimal("0.00"))
        self.assertEqual(CreditNote.objects.filter(invoice=invoice).count(), 0)
        self.assertTrue(
            AdminNotice.objects.filter(
                kind=AdminNotice.Kind.LICENSE_CANCELLATION_DECLINED,
                club=self.club,
            ).exists()
        )

    def test_dual_role_can_approve_now_without_skipping_the_credit_note(self):
        license_record = self._license(self.member_a, self.club)
        invoice, _items = self._billed([license_record], invoice_status=Invoice.Status.PAID, paid=True)
        self._auth(self.dual, "ltf_admin")
        preview = self.client.post(
            "/api/license-cancellations/preview/",
            {"license_ids": [license_record.id]},
            format="json",
        )
        self.assertTrue(preview.data["can_approve_now"])
        created = self.client.post(
            "/api/license-cancellations/",
            {
                "license_ids": [license_record.id],
                "reason": "Approve immediately",
                "approve_now": True,
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data["requests"][0]["status"], "approved")
        invoice.refresh_from_db()
        license_record.refresh_from_db()
        self.assertEqual(license_record.status, License.Status.REVOKED)
        self.assertEqual(CreditNote.objects.filter(invoice=invoice).count(), 1)
        self.assertTrue(created.data["requests"][0]["credit_number"].startswith("CN-"))

    def test_ltf_admin_without_finance_cannot_approve_now(self):
        license_record = self._license(self.member_a, self.club)
        self._billed([license_record], invoice_status=Invoice.Status.PAID, paid=True)
        self._auth(self.ltf, "ltf_admin")
        created = self.client.post(
            "/api/license-cancellations/",
            {
                "license_ids": [license_record.id],
                "reason": "Should queue",
                "approve_now": True,
            },
            format="json",
        )
        self.assertEqual(created.status_code, 403)

    def test_finance_list_defaults_to_pending_and_history_keeps_closed_requests(self):
        pending_license = self._license(self.member_a, self.club)
        approved_license = self._license(self.member_b, self.club)
        declined_license = self._license(
            Member.objects.create(club=self.club, first_name="Cora", last_name="Sample"),
            self.club,
        )
        self._billed([pending_license], invoice_status=Invoice.Status.PAID, paid=True)
        self._billed([approved_license], invoice_status=Invoice.Status.PAID, paid=True)
        self._billed([declined_license], invoice_status=Invoice.Status.PAID, paid=True)
        self._auth(self.ltf, "ltf_admin")
        pending_id = self.client.post(
            "/api/license-cancellations/",
            {"license_ids": [pending_license.id], "reason": "Still open"},
            format="json",
        ).data["requests"][0]["id"]
        approved_id = self.client.post(
            "/api/license-cancellations/",
            {"license_ids": [approved_license.id], "reason": "Credit this"},
            format="json",
        ).data["requests"][0]["id"]
        declined_id = self.client.post(
            "/api/license-cancellations/",
            {"license_ids": [declined_license.id], "reason": "Please decline"},
            format="json",
        ).data["requests"][0]["id"]
        self._auth(self.finance, "ltf_finance")
        approved = self.client.post(f"/api/license-cancellations/{approved_id}/approve/", {}, format="json")
        declined = self.client.post(
            f"/api/license-cancellations/{declined_id}/decline/",
            {"reason": "Keep the license"},
            format="json",
        )
        self.assertEqual(approved.status_code, 200, approved.data)
        self.assertEqual(declined.status_code, 200, declined.data)
        self.assertEqual(approved.data["resolved_by_name"], "Finance Lea")
        self.assertEqual(declined.data["resolved_by_name"], "Finance Lea")

        default_list = self.client.get("/api/license-cancellations/")
        self.assertEqual(default_list.status_code, 200)
        self.assertEqual([row["id"] for row in default_list.data], [pending_id])

        approved_list = self.client.get("/api/license-cancellations/?status=approved")
        self.assertEqual([row["id"] for row in approved_list.data], [approved_id])
        self.assertEqual(approved_list.data[0]["resolved_by_name"], "Finance Lea")
        self.assertTrue(approved_list.data[0]["credit_number"].startswith("CN-"))
        self.assertIsNotNone(approved_list.data[0]["resolved_at"])

        declined_list = self.client.get("/api/license-cancellations/?status=declined")
        self.assertEqual([row["id"] for row in declined_list.data], [declined_id])
        self.assertEqual(declined_list.data[0]["decline_reason"], "Keep the license")
        self.assertEqual(declined_list.data[0]["resolved_by_name"], "Finance Lea")

        all_list = self.client.get("/api/license-cancellations/?status=all")
        self.assertEqual({row["id"] for row in all_list.data}, {pending_id, approved_id, declined_id})

        counts = self.client.get("/api/license-cancellations/counts/")
        self.assertEqual(counts.status_code, 200)
        self.assertEqual(counts.data, {"pending": 1, "approved": 1, "declined": 1, "all": 3})

        closed = self.client.get(f"/api/license-cancellations/{approved_id}/")
        self.assertEqual(closed.status_code, 200)
        self.assertEqual(closed.data["status"], "approved")
        self.assertEqual(closed.data["resolved_by_name"], "Finance Lea")

        self._auth(self.club_admin, f"club_admin:{self.club.id}")
        self.assertEqual(self.client.get("/api/license-cancellations/?status=all").status_code, 403)
        self.assertEqual(self.client.get("/api/license-cancellations/counts/").status_code, 403)
