"""Invoice line labels for LTF modules, and number-only PDF filenames."""

from decimal import Decimal
from types import SimpleNamespace

from django.test import SimpleTestCase, TestCase

from accounts.models import User
from clubs.models import Club

from .models import ClubFeeType, ModuleBundle, Order, OrderItem
from .pdf_utils import (
    credit_note_download_filename,
    describe_module_invoice_line,
    invoice_download_filename,
    invoice_item_label,
)


def _line(**overrides):
    fields = {
        "bundle_id": None,
        "fee_type_id": None,
        "fee_type": None,
        "license_id": None,
        "license": None,
        "description": "",
        "billing_year": None,
        "active_member_count": None,
        "minimum_applied": False,
    }
    fields.update(overrides)
    return SimpleNamespace(**fields)


def _module(**overrides):
    return _line(
        fee_type_id=4,
        fee_type=SimpleNamespace(name="Competition", module_id="competition"),
        **overrides,
    )


class InvoiceModuleLabelTests(SimpleTestCase):
    def test_a_fixed_price_module_names_the_ltf_module_in_each_language(self):
        item = _module(description="Competition")
        expected = {
            "en": "LTF Module - Competition",
            "fr": "Module LTF - Competition",
            "de": "LTF-Modul - Competition",
            "lb": "LTF-Modul - Competition",
        }
        for language, label in expected.items():
            self.assertEqual(invoice_item_label(item, language), label)

    def test_a_per_member_module_keeps_the_count_after_the_prefix(self):
        item = _module(
            description="Competition: 12 active members × €2.00",
            active_member_count=12,
        )
        self.assertEqual(
            invoice_item_label(item, "en"),
            "LTF Module - Competition: 12 active members × €2.00",
        )
        self.assertEqual(
            invoice_item_label(item, "fr"),
            "Module LTF - Competition: 12 active members × €2.00",
        )
        self.assertEqual(
            invoice_item_label(item, "de"),
            "LTF-Modul - Competition: 12 active members × €2.00",
        )
        self.assertEqual(
            invoice_item_label(item, "lb"),
            "LTF-Modul - Competition: 12 active members × €2.00",
        )

    def test_a_bundle_names_the_pack_and_keeps_the_module_list(self):
        item = _line(bundle_id=9, description="Starter — Competition, Teams")
        expected = {
            "en": "LTF Module Bundle - Starter — Competition, Teams",
            "fr": "Pack de modules LTF - Starter — Competition, Teams",
            "de": "LTF-Modulpaket - Starter — Competition, Teams",
            "lb": "LTF-Modulpaket - Starter — Competition, Teams",
        }
        for language, label in expected.items():
            self.assertEqual(invoice_item_label(item, language), label)

    def test_a_billing_year_stays_on_the_line_after_the_prefix(self):
        item = _module(description="Competition", billing_year=2026)
        self.assertEqual(invoice_item_label(item, "en"), "LTF Module - Competition 2026")

    def test_an_already_prefixed_line_is_not_prefixed_again(self):
        stored = {
            "en": "LTF Module - Competition",
            "fr": "Module LTF - Compétition",
            "de": "LTF-Modul - Wettbewerb",
            "lb": "LTF-Modul - Concours",
        }
        for stored_language, description in stored.items():
            item = _module(description=description)
            for render_language in ("en", "fr", "de", "lb"):
                self.assertEqual(
                    invoice_item_label(item, render_language),
                    description,
                    f"stored {stored_language} rendered as {render_language}",
                )
        bundle = _line(
            bundle_id=9,
            description="LTF Module Bundle - Starter — Competition, Teams",
        )
        self.assertEqual(
            invoice_item_label(bundle, "fr"),
            "LTF Module Bundle - Starter — Competition, Teams",
        )
        pack = _line(bundle_id=9, description="LTF-Modulpaket - Starter — Competition, Teams")
        self.assertEqual(
            invoice_item_label(pack, "en"),
            "LTF-Modulpaket - Starter — Competition, Teams",
        )
        french_pack = _line(bundle_id=9, description="Pack de modules LTF - Starter — Competition, Teams")
        self.assertEqual(invoice_item_label(french_pack, "de"), french_pack.description)

    def test_a_prefixed_line_still_gains_a_missing_billing_year(self):
        item = _module(description="LTF Module - Competition", billing_year=2027)
        self.assertEqual(invoice_item_label(item, "fr"), "LTF Module - Competition 2027")

    def test_licenses_fees_and_shop_lines_stay_unchanged(self):
        license_row = SimpleNamespace(license_type=SimpleNamespace(name="Annual"), year=2026)
        license_item = _line(license_id=1, license=license_row, description="Competition")
        self.assertEqual(invoice_item_label(license_item, "fr"), "Annual 2026")

        fee = _line(
            fee_type_id=8,
            fee_type=SimpleNamespace(name="Affiliation", module_id=""),
            description="Affiliation",
            billing_year=2026,
        )
        self.assertEqual(invoice_item_label(fee, "de"), "Affiliation 2026")

        shop = _line(description="Dobok")
        self.assertEqual(invoice_item_label(shop, "lb"), "Dobok")

    def test_a_new_description_uses_the_club_language_once(self):
        club = SimpleNamespace(communication_language="de")
        self.assertEqual(
            describe_module_invoice_line("Competition", club),
            "LTF-Modul - Competition",
        )
        self.assertEqual(
            describe_module_invoice_line("Starter — Competition, Teams", club, bundle=True),
            "LTF-Modulpaket - Starter — Competition, Teams",
        )
        self.assertEqual(
            describe_module_invoice_line("LTF-Modul - Competition", club),
            "LTF-Modul - Competition",
        )


class InvoicePdfFilenameTests(SimpleTestCase):
    def test_invoice_and_credit_note_files_are_the_number_only(self):
        invoice = SimpleNamespace(invoice_number="INV-AAC5ACB98B90", pk=4, status="paid")
        self.assertEqual(invoice_download_filename(invoice), "INV-AAC5ACB98B90.pdf")
        self.assertEqual(invoice_download_filename(SimpleNamespace(invoice_number="")), "invoice.pdf")
        self.assertEqual(invoice_download_filename(SimpleNamespace(invoice_number="INV/AA 01")), "INV-AA-01.pdf")

        note = SimpleNamespace(credit_number="CN-AAC5ACB98B90", pk=9)
        self.assertEqual(credit_note_download_filename(note), "CN-AAC5ACB98B90.pdf")
        self.assertEqual(
            credit_note_download_filename(SimpleNamespace(credit_number="", pk=9)),
            "9.pdf",
        )
        self.assertEqual(
            credit_note_download_filename(SimpleNamespace(credit_number="", pk=None)),
            "credit-note.pdf",
        )
        self.assertEqual(
            credit_note_download_filename(SimpleNamespace(credit_number="CN/1", pk=3)),
            "CN-1.pdf",
        )


class StoredModuleLineLanguageTests(TestCase):
    def test_an_older_bare_module_line_uses_the_club_language_when_labelled(self):
        owner = User.objects.create_user(
            username="label-owner",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        club = Club.objects.create(name="Label Club", created_by=owner, communication_language="fr")
        fee = ClubFeeType.objects.create(
            name="Competition label",
            code="competition-label",
            module_id="competition",
        )
        order = Order.objects.create(club=club, ledger=Order.Ledger.FEDERATION)
        item = OrderItem.objects.create(
            order=order,
            fee_type=fee,
            description="Competition",
            billing_club=club,
            price_snapshot=Decimal("40.00"),
            quantity=1,
        )
        self.assertEqual(invoice_item_label(item), "Module LTF - Competition")

        bundle = ModuleBundle.objects.create(name="Starter", code="starter-label")
        packed = OrderItem.objects.create(
            order=order,
            bundle=bundle,
            description="Starter — Competition, Teams",
            price_snapshot=Decimal("100.00"),
            quantity=1,
        )
        self.assertEqual(
            invoice_item_label(packed),
            "Pack de modules LTF - Starter — Competition, Teams",
        )
        packed.description = "LTF Module Bundle - Starter — Competition, Teams"
        packed.save(update_fields=["description"])
        self.assertEqual(
            invoice_item_label(packed),
            "LTF Module Bundle - Starter — Competition, Teams",
        )
