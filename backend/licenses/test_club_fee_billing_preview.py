from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import User
from clubs.models import Club

from .models import ClubFeeBillingSchedule, ClubFeeType, Invoice, Order


class ClubFeeBillingPreviewTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.finance = User.objects.create_user(
            username="preview-finance",
            password="pass12345",
            role=User.Roles.LTF_FINANCE,
        )
        self.club_admin = User.objects.create_user(
            username="preview-club",
            password="pass12345",
            role=User.Roles.CLUB_ADMIN,
        )
        self.active = Club.objects.create(name="Example Dojang", created_by=self.finance, is_active=True)
        self.inactive = Club.objects.create(name="Closed Dojang", created_by=self.finance, is_active=False)
        self.client.force_authenticate(user=self.finance)
        created = self.client.post(
            "/api/club-fee-types/",
            {"name": "Affiliation", "cadence": "annual", "initial_amount": "100.00"},
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.content)
        self.fee_id = created.data["id"]
        self.payload = {
            "fee_type_ids": [self.fee_id],
            "club_ids": [self.active.id, self.inactive.id],
            "billed_on": str(timezone.localdate()),
            "period_year": timezone.localdate().year,
        }

    def test_preview_matches_create_and_writes_nothing(self):
        before_invoices = Invoice.objects.count()
        before_orders = Order.objects.count()
        before_schedules = ClubFeeBillingSchedule.objects.count()
        with patch("licenses.tasks.send_invoice_email.delay") as queued:
            preview = self.client.post("/api/club-fee-billings/preview/", self.payload, format="json")
            queued.assert_not_called()
        self.assertEqual(preview.status_code, status.HTTP_200_OK, preview.content)
        self.assertEqual(preview.data["invoice_count"], 1)
        self.assertEqual(preview.data["email_count"], 1)
        self.assertEqual(preview.data["total"], "100.00")
        self.assertEqual(preview.data["currency"], "EUR")
        self.assertEqual(preview.data["invoices"][0]["club_name"], "Example Dojang")
        self.assertEqual(preview.data["invoices"][0]["fees"][0]["fee_name"], "Affiliation")
        inactive = [row for row in preview.data["skipped"] if row["reason"] == "inactive"]
        self.assertEqual(len(inactive), 1)
        self.assertEqual(inactive[0]["club_name"], "Closed Dojang")
        self.assertEqual(Invoice.objects.count(), before_invoices)
        self.assertEqual(Order.objects.count(), before_orders)
        self.assertEqual(ClubFeeBillingSchedule.objects.count(), before_schedules)

        with patch("licenses.tasks.send_invoice_email.delay") as queued:
            created = self.client.post("/api/club-fee-billings/", self.payload, format="json")
            self.assertEqual(queued.call_count, preview.data["email_count"])
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.content)
        self.assertEqual(created.data["invoice_count"], preview.data["invoice_count"])
        invoice = Invoice.objects.get(club=self.active)
        self.assertEqual(str(invoice.total), preview.data["invoices"][0]["amount"])
        status_response = self.client.get("/api/club-fee-billings/", {"year": timezone.localdate().year})
        self.assertEqual(status_response.data["charges"][0]["invoice_id"], invoice.id)
        self.assertEqual(Invoice.objects.filter(club=self.inactive).count(), 0)

    def test_preview_names_unpaid_invoices_bill_again_would_void(self):
        with patch("licenses.tasks.send_invoice_email.delay"):
            first = self.client.post("/api/club-fee-billings/", self.payload, format="json")
        self.assertEqual(first.status_code, status.HTTP_201_CREATED, first.content)
        issued = Invoice.objects.get(club=self.active, status=Invoice.Status.ISSUED)
        preview = self.client.post(
            "/api/club-fee-billings/preview/",
            {**self.payload, "rebill": True},
            format="json",
        )
        self.assertEqual(preview.status_code, status.HTTP_200_OK, preview.content)
        self.assertEqual(preview.data["void_count"], 1)
        self.assertEqual(preview.data["voids"][0]["invoice_number"], issued.invoice_number)
        self.assertEqual(preview.data["invoice_count"], 1)
        issued.refresh_from_db()
        self.assertEqual(issued.status, Invoice.Status.ISSUED)

    def test_preview_uses_the_same_permission_as_create(self):
        self.client.force_authenticate(user=self.club_admin)
        preview = self.client.post("/api/club-fee-billings/preview/", self.payload, format="json")
        create = self.client.post("/api/club-fee-billings/", self.payload, format="json")
        self.assertEqual(preview.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(create.status_code, preview.status_code)
        self.assertEqual(Invoice.objects.count(), 0)
