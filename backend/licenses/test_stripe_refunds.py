"""Card refunds call Stripe through the adapter. The webhook signature check is not changed."""

import hashlib
import hmac
import json
import time
from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch

import stripe
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from clubmgmt.models import Committee, CommitteeMandate
from clubs.models import Club
from licenses.models import CreditNote, FinanceAuditLog, Invoice, License, LicenseType, Order, Payment, Refund
from licenses.tasks import process_stripe_webhook_event
from members.models import Member
from modules.codes import build_payload, sign_payload
from modules.entitlements import install_id_str, redeem_product_code, set_club_assignment
from modules.registry import CLUB_MANAGEMENT_MODULE_ID

ISSUED_ON = timezone.make_aware(datetime(2026, 12, 8, 12, 0))


def _sign(payload: str, secret: str) -> str:
    timestamp = int(time.time())
    digest = hmac.new(secret.encode("utf-8"), f"{timestamp}.{payload}".encode("utf-8"), hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={digest}"


@override_settings(DEBUG=True, MODULE_CODE_PUBLIC_KEY="", MODULE_CODE_PRIVATE_KEY="")
class StripeCardRefundTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(
            username="card-refund-owner", password="pass12345", role=User.Roles.LTF_ADMIN
        )
        self.finance = User.objects.create_user(
            username="card-refund-finance", password="pass12345", role=User.Roles.LTF_FINANCE
        )
        self.club_admin = User.objects.create_user(
            username="card-refund-admin", password="pass12345", role=User.Roles.CLUB_ADMIN
        )
        self.club = Club.objects.create(name="Example Dojang", created_by=self.owner)
        self.club.admins.add(self.club_admin)
        today = date.today()
        self.member = Member.objects.create(
            club=self.club,
            user=self.club_admin,
            first_name="Lea",
            last_name="Keller",
            date_of_birth=date(today.year - 30, today.month, min(today.day, 28)),
        )
        self.child = Member.objects.create(
            club=self.club, first_name="Max", last_name="Keller", date_of_birth=date(2016, 3, 2)
        )
        token = sign_payload(build_payload(module_ids=[CLUB_MANAGEMENT_MODULE_ID], install_id=install_id_str()))
        redeem_product_code(token)
        set_club_assignment(club=self.club, module_id=CLUB_MANAGEMENT_MODULE_ID, enabled=True, user=self.owner)
        committee = Committee.objects.create(club=self.club, scope=Committee.Scope.CLUB, name="Board")
        CommitteeMandate.objects.create(
            committee=committee,
            role=CommitteeMandate.Role.TREASURER,
            member=self.member,
            started_on=date.today() - timedelta(days=10),
        )
        self.license_type = LicenseType.objects.create(name="Year licence", code="card-refund-licence")
        self.client.force_authenticate(self.club_admin)

    def _paid_by_card(self, *, amount="120.00", order_status=Order.Status.PAID):
        order = Order.objects.create(
            club=self.club,
            ledger=Order.Ledger.CLUB,
            status=order_status,
            currency="EUR",
            subtotal=Decimal(amount),
            tax_total=Decimal("0.00"),
            total=Decimal(amount),
            stripe_payment_intent_id="pi_test_refund",
        )
        invoice = Invoice.objects.create(
            order=order,
            club=self.club,
            member=self.child,
            status=Invoice.Status.PAID,
            currency="EUR",
            subtotal=Decimal(amount),
            tax_total=Decimal("0.00"),
            total=Decimal(amount),
            issued_at=ISSUED_ON,
            paid_at=ISSUED_ON,
            bill_to_name="KELLER Lea",
        )
        Payment.objects.create(
            invoice=invoice,
            order=order,
            amount=Decimal(amount),
            currency="EUR",
            status=Payment.Status.PAID,
            method=Payment.Method.CARD,
            provider=Payment.Provider.STRIPE,
            paid_at=ISSUED_ON,
        )
        CreditNote.objects.create(invoice=invoice, amount=Decimal(amount), reason="The family left")
        licence = License.objects.create(
            member=self.child,
            club=self.club,
            license_type=self.license_type,
            year=2026,
            status=License.Status.PENDING,
        )
        return invoice, licence

    def test_a_card_refund_is_pending_until_stripe_and_a_retry_does_not_send_a_second_one(self):
        invoice, licence = self._paid_by_card()
        too_much = self.client.post(
            f"/api/club-invoices/{invoice.id}/refunds/",
            {"amount": "200.00", "method": "card", "refunded_on": "2026-12-08"},
            format="json",
        )
        self.assertEqual(too_much.status_code, 400)
        self.assertEqual(too_much.data["detail"], "refund_exceeds_paid")

        stripe_refund = {"id": "re_test_refund", "status": "pending"}
        with patch("licenses.stripe_adapter.stripe.Refund.create", return_value=stripe_refund) as create:
            first = self.client.post(
                f"/api/club-invoices/{invoice.id}/refunds/",
                {"amount": "120.00", "method": "card", "refunded_on": "2026-12-08"},
                format="json",
            )
            second = self.client.post(
                f"/api/club-invoices/{invoice.id}/refunds/",
                {"amount": "50.00", "method": "card", "refunded_on": "2026-12-08"},
                format="json",
            )
        self.assertEqual(first.status_code, 200, getattr(first, "data", None))
        self.assertEqual(second.status_code, 400)
        self.assertEqual(second.data["detail"], "refund_pending")
        self.assertEqual(Refund.objects.filter(invoice=invoice).count(), 1)
        refund = Refund.objects.get(invoice=invoice)
        self.assertEqual(refund.status, Refund.Status.PENDING)
        self.assertEqual(refund.stripe_refund_id, "re_test_refund")
        self.assertEqual(first.data["refund_due"], "120.00")
        invoice.order.refresh_from_db()
        self.assertEqual(invoice.order.status, Order.Status.PAID)
        licence.refresh_from_db()
        self.assertEqual(licence.status, License.Status.PENDING)
        create.assert_called_once()
        kwargs = create.call_args.kwargs
        self.assertEqual(kwargs["payment_intent"], "pi_test_refund")
        self.assertEqual(kwargs["amount"], 12000)
        self.assertEqual(kwargs["idempotency_key"], f"invoice-refund-{refund.id}")
        self.assertEqual(kwargs["metadata"], {"refund_id": str(refund.id)})
        self.assertTrue(FinanceAuditLog.objects.filter(action="invoice.refund_recorded", invoice=invoice).exists())

    def test_a_stripe_error_marks_the_refund_failed_and_a_signed_event_completes_another(self):
        invoice, _licence = self._paid_by_card(amount="80.00", order_status=Order.Status.CANCELLED)

        with patch(
            "licenses.stripe_adapter.stripe.Refund.create",
            side_effect=stripe.CardError("no", "amount", "card_declined"),
        ):
            failed = self.client.post(
                f"/api/club-invoices/{invoice.id}/refunds/",
                {"amount": "80.00", "method": "card", "refunded_on": "2026-12-08"},
                format="json",
            )
        self.assertEqual(failed.status_code, 400)
        self.assertEqual(failed.data["detail"], "refund_stripe_failed")
        self.assertEqual(Refund.objects.get(invoice=invoice).status, Refund.Status.FAILED)

        with patch("licenses.stripe_adapter.stripe.Refund.create", return_value={"id": "re_ok", "status": "pending"}):
            started = self.client.post(
                f"/api/club-invoices/{invoice.id}/refunds/",
                {"amount": "30.00", "method": "card", "refunded_on": "2026-12-08"},
                format="json",
            )
        self.assertEqual(started.status_code, 200, getattr(started, "data", None))
        partial = Refund.objects.get(invoice=invoice, amount=Decimal("30.00"))
        process_stripe_webhook_event(
            {
                "event_type": "refund.updated",
                "id": "re_ok",
                "object": "refund",
                "status": "succeeded",
                "metadata": {"refund_id": str(partial.id)},
            }
        )
        partial.refresh_from_db()
        invoice.order.refresh_from_db()
        self.assertEqual(partial.status, Refund.Status.COMPLETED)
        self.assertEqual(invoice.order.status, Order.Status.CANCELLED)
        invoice.refresh_from_db()
        self.assertEqual(invoice.money_to_return(), Decimal("50.00"))

        with patch("licenses.stripe_adapter.stripe.Refund.create", return_value={"id": "re_rest", "status": "pending"}):
            rest = self.client.post(
                f"/api/club-invoices/{invoice.id}/refunds/",
                {"amount": "50.00", "method": "card", "refunded_on": "2026-12-09"},
                format="json",
            )
        self.assertEqual(rest.status_code, 200, getattr(rest, "data", None))
        final = Refund.objects.get(invoice=invoice, amount=Decimal("50.00"))
        process_stripe_webhook_event(
            {
                "event_type": "charge.refunded",
                "object": "charge",
                "refunds": {
                    "data": [
                        {
                            "id": "re_rest",
                            "object": "refund",
                            "status": "succeeded",
                            "metadata": {"refund_id": str(final.id)},
                        }
                    ]
                },
            }
        )
        invoice.order.refresh_from_db()
        self.assertEqual(invoice.order.status, Order.Status.REFUNDED)
        self.assertEqual(invoice.money_to_return(), Decimal("0.00"))

    @override_settings(STRIPE_WEBHOOK_SECRET="whsec_test")
    def test_an_unsigned_refund_event_does_not_complete_the_refund(self):
        invoice, _licence = self._paid_by_card(amount="10.00")
        refund = Refund.objects.create(
            invoice=invoice,
            credit_note=invoice.credit_notes.get(),
            amount=Decimal("10.00"),
            method=Payment.Method.CARD,
            provider=Payment.Provider.STRIPE,
            status=Refund.Status.PENDING,
            refunded_on=date(2026, 12, 8),
            stripe_refund_id="re_waiting",
        )
        payload = json.dumps(
            {
                "id": "evt_refund",
                "object": "event",
                "type": "refund.updated",
                "data": {
                    "object": {
                        "id": "re_waiting",
                        "object": "refund",
                        "status": "succeeded",
                        "metadata": {"refund_id": str(refund.id)},
                    }
                },
            }
        )
        refused = self.client.post(
            "/api/stripe/webhook/",
            data=payload,
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE="t=1,v1=invalid",
        )
        self.assertEqual(refused.status_code, 400)
        refund.refresh_from_db()
        self.assertEqual(refund.status, Refund.Status.PENDING)

        with patch("licenses.views.process_stripe_webhook_event.delay") as queued:
            accepted = self.client.post(
                "/api/stripe/webhook/",
                data=payload,
                content_type="application/json",
                HTTP_STRIPE_SIGNATURE=_sign(payload, "whsec_test"),
            )
        self.assertEqual(accepted.status_code, 200)
        queued.assert_called_once()
        self.assertEqual(queued.call_args.args[0]["event_type"], "refund.updated")
        self.assertEqual(queued.call_args.args[0]["status"], "succeeded")
        refund.refresh_from_db()
        self.assertEqual(refund.status, Refund.Status.PENDING)

    def test_an_uncertain_stripe_error_keeps_the_pending_row_and_the_retry_reuses_its_key(self):
        invoice, _licence = self._paid_by_card(amount="40.00")
        uncertain = [
            stripe.APIConnectionError("timeout"),
            stripe.APIError("upstream", http_status=500),
            stripe.RateLimitError("slow down", http_status=429),
            stripe.StripeError("unknown"),
        ]
        with patch("licenses.stripe_adapter.stripe.Refund.create", side_effect=uncertain):
            for _exc in uncertain:
                response = self.client.post(
                    f"/api/club-invoices/{invoice.id}/refunds/",
                    {"amount": "40.00", "method": "card", "refunded_on": "2026-12-08"},
                    format="json",
                )
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.data["detail"], "refund_stripe_unknown")
        self.assertEqual(Refund.objects.filter(invoice=invoice).count(), 1)
        refund = Refund.objects.get(invoice=invoice)
        self.assertEqual(refund.status, Refund.Status.PENDING)
        self.assertEqual(refund.stripe_refund_id, "")
        other_amount = self.client.post(
            f"/api/club-invoices/{invoice.id}/refunds/",
            {"amount": "10.00", "method": "card", "refunded_on": "2026-12-08"},
            format="json",
        )
        self.assertEqual(other_amount.status_code, 400)
        self.assertEqual(other_amount.data["detail"], "refund_stripe_unknown")
        self.assertEqual(Refund.objects.filter(invoice=invoice).count(), 1)

        with patch(
            "licenses.stripe_adapter.stripe.Refund.create",
            return_value={"id": "re_after_timeout", "status": "pending"},
        ) as retried:
            again = self.client.post(
                f"/api/club-invoices/{invoice.id}/refunds/",
                {"amount": "40.00", "method": "card", "refunded_on": "2026-12-08"},
                format="json",
            )
        self.assertEqual(again.status_code, 200, getattr(again, "data", None))
        self.assertEqual(Refund.objects.filter(invoice=invoice).count(), 1)
        refund.refresh_from_db()
        self.assertEqual(refund.stripe_refund_id, "re_after_timeout")
        self.assertEqual(retried.call_args.kwargs["idempotency_key"], f"invoice-refund-{refund.id}")
        self.assertEqual(retried.call_args.kwargs["amount"], 4000)

        process_stripe_webhook_event(
            {
                "event_type": "refund.updated",
                "id": "re_after_timeout",
                "object": "refund",
                "status": "succeeded",
                "metadata": {"refund_id": str(refund.id)},
            }
        )
        refund.refresh_from_db()
        self.assertEqual(refund.status, Refund.Status.COMPLETED)

    def test_only_a_definite_stripe_refusal_counts_as_failed(self):
        from licenses.collections import _card_refund_was_refused

        self.assertTrue(_card_refund_was_refused(stripe.CardError("no", "amount", "card_declined")))
        self.assertTrue(_card_refund_was_refused(stripe.InvalidRequestError("bad", "amount")))
        self.assertTrue(_card_refund_was_refused(stripe.AuthenticationError("key")))
        self.assertTrue(_card_refund_was_refused(stripe.PermissionError("no")))
        self.assertFalse(_card_refund_was_refused(stripe.APIConnectionError("timeout")))
        self.assertFalse(_card_refund_was_refused(stripe.APIError("upstream", http_status=500)))
        self.assertFalse(_card_refund_was_refused(stripe.RateLimitError("slow")))
        self.assertFalse(_card_refund_was_refused(stripe.StripeError("unknown")))
        self.assertFalse(_card_refund_was_refused(stripe.IdempotencyError("again")))
