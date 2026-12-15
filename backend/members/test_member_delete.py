"""Member delete is blocked only while an invoice, licence, transfer, or print job is still open."""

from datetime import date, datetime, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from clubs.models import Club
from licenses.models import (
    CardFormatPreset,
    CardTemplate,
    CardTemplateVersion,
    CreditNote,
    Invoice,
    License,
    LicenseType,
    Order,
    OrderItem,
    Payment,
    PrintJob,
    PrintJobItem,
)
from members.models import GradePromotionHistory, Member, MemberTransfer
from members.services import add_grade_promotion

ISSUED_ON = timezone.make_aware(datetime(2026, 12, 8, 12, 0))


@override_settings(DEBUG=True)
class MemberDeleteTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(
            username="delete-owner", password="pass12345", role=User.Roles.LTF_ADMIN
        )
        self.club_admin = User.objects.create_user(
            username="delete-admin", password="pass12345", role=User.Roles.CLUB_ADMIN
        )
        self.club = Club.objects.create(name="Example Dojang", created_by=self.owner)
        self.other = Club.objects.create(name="Other Dojang", created_by=self.owner)
        self.club.admins.add(self.club_admin)
        self.child = Member.objects.create(
            club=self.club, first_name="Max", last_name="Keller", date_of_birth=date(2016, 3, 2)
        )
        self.license_type = LicenseType.objects.create(name="Year licence", code="member-delete-licence")
        self.client.force_authenticate(self.club_admin)

    def _invoice(self, *, status, amount="120.00", paid="0.00"):
        order = Order.objects.create(
            club=self.club,
            member=self.child,
            ledger=Order.Ledger.CLUB,
            status=Order.Status.PAID if status == Invoice.Status.PAID else Order.Status.PENDING,
            currency="EUR",
            subtotal=Decimal(amount),
            tax_total=Decimal("0.00"),
            total=Decimal(amount),
        )
        invoice = Invoice.objects.create(
            order=order,
            club=self.club,
            member=self.child,
            status=status,
            currency="EUR",
            subtotal=Decimal(amount),
            tax_total=Decimal("0.00"),
            total=Decimal(amount),
            issued_at=ISSUED_ON if status != Invoice.Status.DRAFT else None,
            bill_to_name="KELLER Lea",
            bill_to_email="lea@example.test",
            bill_to_address="1 Example Street",
        )
        if Decimal(paid) > 0:
            Payment.objects.create(
                invoice=invoice,
                order=order,
                amount=Decimal(paid),
                currency="EUR",
                status=Payment.Status.PAID,
                method=Payment.Method.BANK_TRANSFER,
                provider=Payment.Provider.MANUAL,
                paid_at=ISSUED_ON,
            )
        return invoice

    def _delete(self):
        return self.client.delete(f"/api/members/{self.child.id}/")

    def test_an_open_invoice_blocks_and_the_body_has_counts_not_a_sentence(self):
        invoice = self._invoice(status=Invoice.Status.ISSUED, paid="40.00")
        response = self._delete()
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["code"], "member_delete_blocked")
        self.assertNotIn("detail", response.data)
        self.assertNotIn("Member has related licenses", str(response.data))
        blocks = response.data["blocks"]
        self.assertEqual(blocks["invoices"], 1)
        self.assertEqual(blocks["orders"], 1)
        self.assertEqual(blocks["payments"], 1)
        self.assertEqual(blocks["licenses"], 0)
        self.assertEqual(blocks["credit_notes"], 0)
        self.assertEqual(blocks["refunds"], 0)
        self.assertEqual(blocks["transfers"], 0)
        self.assertEqual(blocks["print_jobs"], 0)
        self.assertEqual(blocks["grade_history"], 0)
        self.assertEqual(blocks["order_lines"], [])
        invoice.refresh_from_db()
        self.assertEqual(
            blocks["open_invoices"],
            [
                {
                    "id": invoice.id,
                    "number": invoice.invoice_number,
                    "outstanding": "80.00",
                    "currency": "EUR",
                }
            ],
        )
        self.assertTrue(Member.objects.filter(id=self.child.id).exists())
        invoice.refresh_from_db()
        self.assertEqual(invoice.member_id, self.child.id)
        self.assertEqual(invoice.bill_to_name, "KELLER Lea")

    def test_a_draft_blocks_and_a_void_paid_or_credited_invoice_does_not(self):
        draft = self._invoice(status=Invoice.Status.DRAFT, amount="20.00")
        refused = self._delete()
        self.assertEqual(refused.status_code, 409)
        self.assertEqual(refused.data["blocks"]["invoices"], 1)
        draft.delete()

        voided = self._invoice(status=Invoice.Status.VOID, paid="0.00")
        voided.order.status = Order.Status.CANCELLED
        voided.order.save(update_fields=["status", "updated_at"])
        paid = self._invoice(status=Invoice.Status.PAID, amount="15.00", paid="15.00")
        credited = self._invoice(status=Invoice.Status.ISSUED, amount="30.00")
        CreditNote.objects.create(invoice=credited, amount=Decimal("30.00"), reason="Covered")
        active = License.objects.create(
            member=self.child,
            club=self.club,
            license_type=self.license_type,
            year=2026,
            status=License.Status.ACTIVE,
        )
        blocked = self._delete()
        self.assertEqual(blocked.status_code, 409)
        self.assertEqual(blocked.data["blocks"]["invoices"], 0)
        self.assertEqual(blocked.data["blocks"]["licenses"], 1)
        self.assertTrue(Member.objects.filter(id=self.child.id).exists())
        active.status = License.Status.EXPIRED
        active.save(update_fields=["status", "updated_at"])

        deleted = self._delete()
        self.assertEqual(deleted.status_code, 204, getattr(deleted, "data", None))
        self.assertFalse(Member.objects.filter(id=self.child.id).exists())
        voided.refresh_from_db()
        paid.refresh_from_db()
        credited.refresh_from_db()
        self.assertIsNone(voided.member_id)
        self.assertIsNone(paid.member_id)
        self.assertIsNone(credited.member_id)
        self.assertIsNone(voided.order.member_id)
        self.assertEqual(voided.bill_to_name, "KELLER Lea")
        self.assertEqual(paid.bill_to_name, "KELLER Lea")
        self.assertEqual(credited.bill_to_email, "lea@example.test")
        self.assertFalse(License.objects.filter(id=active.id).exists())

    def test_a_transfer_or_a_print_job_blocks_and_grade_history_does_not(self):
        transfer = MemberTransfer.objects.create(
            member=self.child,
            from_club=self.club,
            to_club=self.other,
            initiated_by=self.club_admin,
            status=MemberTransfer.Status.PENDING,
        )
        refused = self._delete()
        self.assertEqual(refused.status_code, 409)
        self.assertEqual(refused.data["blocks"]["transfers"], 1)
        transfer.status = MemberTransfer.Status.COMPLETED
        transfer.save(update_fields=["status", "updated_at"])
        rejected = MemberTransfer.objects.create(
            member=self.child,
            from_club=self.other,
            to_club=self.club,
            initiated_by=self.club_admin,
            status=MemberTransfer.Status.REJECTED,
        )
        cancelled = MemberTransfer.objects.create(
            member=self.child,
            from_club=self.club,
            to_club=self.other,
            initiated_by=self.owner,
            status=MemberTransfer.Status.CANCELLED,
        )

        card_format = CardFormatPreset.objects.create(
            code="member-delete-card",
            name="Member delete card",
            width_mm=Decimal("85.60"),
            height_mm=Decimal("53.98"),
        )
        template = CardTemplate.objects.create(name="Delete cards", created_by=self.owner)
        version = CardTemplateVersion.objects.create(
            template=template,
            version_number=1,
            status=CardTemplateVersion.Status.PUBLISHED,
            card_format=card_format,
            design_payload={"elements": []},
            created_by=self.owner,
            published_by=self.owner,
            published_at=timezone.now(),
        )
        licence = License.objects.create(
            member=self.child,
            club=self.club,
            license_type=self.license_type,
            year=2025,
            status=License.Status.EXPIRED,
        )
        job = PrintJob.objects.create(
            club=self.club,
            template_version=version,
            status=PrintJob.Status.QUEUED,
            total_items=1,
            requested_by=self.owner,
        )
        line = PrintJobItem.objects.create(print_job=job, member=self.child, license=licence)
        printed = self._delete()
        self.assertEqual(printed.status_code, 409)
        self.assertEqual(printed.data["blocks"]["print_jobs"], 1)
        self.assertEqual(printed.data["blocks"]["print_lines"], [{"id": line.id, "job_number": job.job_number}])
        self.assertEqual(printed.data["blocks"]["transfers"], 0)
        self.assertTrue(Member.objects.filter(id=self.child.id).exists())

        line.status = PrintJobItem.Status.PRINTED
        line.save(update_fields=["status", "updated_at"])
        job.status = PrintJob.Status.SUCCEEDED
        job.save(update_fields=["status", "updated_at"])
        failed_job = PrintJob.objects.create(
            club=self.club,
            template_version=version,
            status=PrintJob.Status.FAILED,
            total_items=1,
            requested_by=self.owner,
        )
        failed_line = PrintJobItem.objects.create(
            print_job=failed_job,
            member=self.child,
            status=PrintJobItem.Status.FAILED,
        )
        cancelled_job = PrintJob.objects.create(
            club=self.club,
            template_version=version,
            status=PrintJob.Status.CANCELLED,
            total_items=1,
            requested_by=self.owner,
        )
        cancelled_line = PrintJobItem.objects.create(
            print_job=cancelled_job,
            member=self.child,
            status=PrintJobItem.Status.PENDING,
        )

        history = add_grade_promotion(
            self.child,
            to_grade="9th Kup",
            actor=self.club_admin,
            promotion_date=date.today() - timedelta(days=1),
        )
        with self.assertRaises(ValidationError):
            history.delete()
        self.assertTrue(GradePromotionHistory.objects.filter(id=history.id).exists())
        deleted = self._delete()
        self.assertEqual(deleted.status_code, 204, getattr(deleted, "data", None))
        self.assertFalse(Member.objects.filter(id=self.child.id).exists())
        self.assertFalse(GradePromotionHistory.objects.filter(id=history.id).exists())
        for row in (transfer, rejected, cancelled):
            row.refresh_from_db()
            self.assertIsNone(row.member_id)
        for row in (line, failed_line, cancelled_line):
            row.refresh_from_db()
            self.assertIsNone(row.member_id)
        line.refresh_from_db()
        self.assertIsNone(line.license_id)
        self.assertTrue(PrintJob.objects.filter(id=job.id).exists())
        self.assertEqual(job.job_number, PrintJob.objects.get(id=job.id).job_number)

    def test_a_protected_order_line_is_named_when_the_counts_are_empty(self):
        licence = License.objects.create(
            member=self.child,
            club=self.club,
            license_type=self.license_type,
            year=2024,
            status=License.Status.EXPIRED,
        )
        order = Order.objects.create(
            club=self.club,
            member=self.child,
            ledger=Order.Ledger.CLUB,
            status=Order.Status.PAID,
            currency="EUR",
            subtotal=Decimal("0.00"),
            total=Decimal("0.00"),
        )
        OrderItem.objects.create(
            order=order,
            license=licence,
            description="Year licence 2024",
            price_snapshot=Decimal("0.00"),
        )
        response = self._delete()
        self.assertEqual(response.status_code, 409)
        blocks = response.data["blocks"]
        self.assertEqual(blocks["licenses"], 0)
        self.assertEqual(blocks["invoices"], 0)
        self.assertEqual(blocks["open_invoices"], [])
        self.assertEqual(
            blocks["order_lines"],
            [{"id": OrderItem.objects.get().id, "order_number": order.order_number, "description": "Year licence 2024"}],
        )
        self.assertTrue(Member.objects.filter(id=self.child.id).exists())
