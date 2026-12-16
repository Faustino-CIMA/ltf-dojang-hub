import importlib
from decimal import Decimal

from django.apps import apps
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import User
from clubs.models import Club, FederationProfile, PaymentReception
from licenses.models import Invoice, Order
from licenses.payment_channels import invoice_payment_methods
from modules.codes import build_payload, sign_payload
from modules.entitlements import install_id_str, redeem_product_code, set_club_assignment
from modules.registry import CLUB_MANAGEMENT_MODULE_ID

VALID_IBAN = "LU860019755547772000"


@override_settings(DEBUG=True, MODULE_CODE_PUBLIC_KEY="", MODULE_CODE_PRIVATE_KEY="")
class PaymentReceptionApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(username="reception-owner", password="pass12345", role=User.Roles.LTF_ADMIN)
        self.admin = User.objects.create_user(username="reception-admin", password="pass12345", role=User.Roles.CLUB_ADMIN)
        self.other = User.objects.create_user(username="reception-other", password="pass12345", role=User.Roles.CLUB_ADMIN)
        self.club = Club.objects.create(name="Example Dojang", created_by=self.owner, iban=VALID_IBAN)
        self.elsewhere = Club.objects.create(name="Other Dojang", created_by=self.owner)
        self.club.admins.add(self.admin)
        self.elsewhere.admins.add(self.other)
        token = sign_payload(build_payload(module_ids=[CLUB_MANAGEMENT_MODULE_ID], install_id=install_id_str()))
        redeem_product_code(token)
        set_club_assignment(club=self.club, module_id=CLUB_MANAGEMENT_MODULE_ID, enabled=True, user=self.owner)
        set_club_assignment(club=self.elsewhere, module_id=CLUB_MANAGEMENT_MODULE_ID, enabled=True, user=self.owner)

    def test_a_club_admin_edits_only_their_club_and_a_bad_iban_is_refused(self):
        self.client.force_authenticate(self.admin)
        refused = self.client.post(
            f"/api/clubs/{self.elsewhere.id}/payment-receptions/",
            {"kind": "cash", "name": "Desk cash", "enabled": True, "show_on_invoices": False},
            format="json",
        )
        self.assertEqual(refused.status_code, 403)
        bad = self.client.post(
            f"/api/clubs/{self.club.id}/payment-receptions/",
            {"kind": "bank_transfer", "name": "Wrong account", "iban": "LU00"},
            format="json",
        )
        self.assertEqual(bad.status_code, 400)
        self.assertIn("iban", bad.data)
        created = self.client.post(
            f"/api/clubs/{self.club.id}/payment-receptions/",
            {
                "kind": "bank_transfer",
                "name": "Main account",
                "iban": VALID_IBAN,
                "account_holder": "Example Dojang",
                "enabled": True,
                "show_on_invoices": True,
                "is_default": True,
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.data)
        self.club.refresh_from_db()
        self.assertEqual(self.club.iban, VALID_IBAN)
        self.client.force_authenticate(self.other)
        stolen = self.client.patch(
            f"/api/clubs/{self.club.id}/payment-receptions/{created.data['id']}/",
            {"name": "Taken"},
            format="json",
        )
        self.assertEqual(stolen.status_code, 403)

    def test_an_invoice_lists_only_enabled_methods_that_are_shown(self):
        PaymentReception.objects.create(
            club=self.club,
            kind=PaymentReception.Kind.BANK_TRANSFER,
            name="Main account",
            iban=VALID_IBAN,
            account_holder="Example Dojang",
            enabled=True,
            show_on_invoices=True,
            is_default=True,
            sort_order=1,
        )
        PaymentReception.objects.create(
            club=self.club,
            kind=PaymentReception.Kind.CASH,
            name="Cash desk",
            enabled=True,
            show_on_invoices=False,
            sort_order=0,
        )
        PaymentReception.objects.create(
            club=self.club,
            kind=PaymentReception.Kind.WERO,
            name="Wero desk",
            alias="+352621000000",
            enabled=False,
            show_on_invoices=True,
            sort_order=2,
        )
        order = Order.objects.create(
            club=self.club,
            ledger=Order.Ledger.CLUB,
            status=Order.Status.PENDING,
            currency="EUR",
            subtotal=Decimal("10.00"),
            tax_total=Decimal("0.00"),
            total=Decimal("10.00"),
        )
        invoice = Invoice.objects.create(
            order=order,
            club=self.club,
            status=Invoice.Status.ISSUED,
            currency="EUR",
            subtotal=Decimal("10.00"),
            tax_total=Decimal("0.00"),
            total=Decimal("10.00"),
            invoice_number="INV-2026-0042",
            number_scope=f"club-{self.club.id}",
        )
        invoice.refresh_from_db()
        shown = invoice_payment_methods(invoice)
        self.assertEqual([row["name"] for row in shown], ["Main account"])
        self.assertIn(invoice.invoice_number, shown[0]["lines"])
        self.assertTrue(shown[0]["iban"].replace(" ", "").startswith("LU86"))

    def test_existing_ibans_become_bank_methods(self):
        bare = Club.objects.create(name="Bare Dojang", created_by=self.owner, iban="LU280019400644750000")
        FederationProfile.objects.update_or_create(pk=1, defaults={"name": "Example Federation", "iban": ""})
        PaymentReception.objects.filter(federation=True).delete()
        migration = importlib.import_module("clubs.migrations.0026_payment_reception_iban")
        migration.copy_existing_ibans(apps, None)
        copied = PaymentReception.objects.get(club=bare, kind=PaymentReception.Kind.BANK_TRANSFER)
        self.assertTrue(copied.enabled)
        self.assertTrue(copied.show_on_invoices)
        self.assertEqual(copied.iban, "LU280019400644750000")
        federation = PaymentReception.objects.get(federation=True, kind=PaymentReception.Kind.BANK_TRANSFER)
        self.assertEqual(federation.iban, "LU860019755547772000")
        self.assertEqual(federation.account_holder, "Example Federation")
