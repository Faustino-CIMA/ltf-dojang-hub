"""Module invoice labels and number-only PDF filenames."""

from types import SimpleNamespace

from django.test import SimpleTestCase

from clubs.document_copy import DOCUMENT_LANGUAGES
from licenses.module_invoice_labels import prefix_module_invoice_label
from licenses.pdf_utils import (
    credit_note_download_filename,
    invoice_download_filename,
    invoice_item_label,
)


class _Fee:
    def __init__(self, name, module_id=""):
        self.name = name
        self.module_id = module_id


def _item(**overrides):
    values = {
        "description": "",
        "billing_year": None,
        "license_id": None,
        "license": None,
        "fee_type_id": None,
        "fee_type": None,
        "bundle_id": None,
        "active_member_count": None,
        "minimum_applied": False,
        "order": None,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


class ModuleInvoiceLabelTests(SimpleTestCase):
    def test_prefixes_follow_the_document_language(self):
        expected = {
            "en": ("LTF Module", "LTF Module Bundle"),
            "fr": ("Module LTF", "Pack de modules LTF"),
            "de": ("LTF-Modul", "LTF-Modulpaket"),
            "lb": ("LTF-Modul", "LTF-Modulpaket"),
        }
        self.assertEqual(set(expected), set(DOCUMENT_LANGUAGES))
        for language, (module_prefix, bundle_prefix) in expected.items():
            single = _item(
                description="Competition",
                fee_type_id=1,
                fee_type=_Fee("Competition", "competition"),
            )
            per_member = _item(
                description="Competition: 12 active members × €2.00",
                fee_type_id=1,
                fee_type=_Fee("Competition", "competition"),
                active_member_count=12,
            )
            bundle = _item(
                description="Starter — Competition, Teams",
                bundle_id=4,
            )
            self.assertEqual(invoice_item_label(single, language), f"{module_prefix} - Competition")
            self.assertEqual(
                invoice_item_label(per_member, language),
                f"{module_prefix} - Competition: 12 active members × €2.00",
            )
            self.assertEqual(
                invoice_item_label(bundle, language),
                f"{bundle_prefix} - Starter — Competition, Teams",
            )

    def test_an_old_bare_description_is_prefixed_and_a_prefixed_one_is_not(self):
        old = _item(
            description="Competition",
            fee_type_id=1,
            fee_type=_Fee("Competition", "competition"),
        )
        self.assertEqual(invoice_item_label(old, "en"), "LTF Module - Competition")
        already = _item(
            description="Module LTF - Competition",
            fee_type_id=1,
            fee_type=_Fee("Competition", "competition"),
        )
        self.assertEqual(invoice_item_label(already, "en"), "Module LTF - Competition")
        self.assertEqual(
            prefix_module_invoice_label("LTF Module - Competition", bundle=False, language="fr"),
            "LTF Module - Competition",
        )

    def test_non_module_lines_stay_unchanged(self):
        license_type = SimpleNamespace(name="Competition licence")
        license_row = SimpleNamespace(license_type=license_type, year=2027)
        license_item = _item(license_id=9, license=license_row, description="Competition licence")
        fee = _item(description="Affiliation", billing_year=2026, fee_type_id=2, fee_type=_Fee("Affiliation"))
        shop = _item(description="Dobok · 160")
        self.assertEqual(invoice_item_label(license_item, "fr"), "Competition licence 2027")
        self.assertEqual(invoice_item_label(fee, "de"), "Affiliation 2026")
        self.assertEqual(invoice_item_label(shop, "lb"), "Dobok · 160")

    def test_filenames_are_the_document_number(self):
        invoice = SimpleNamespace(invoice_number="INV-AAC5ACB98B90")
        note = SimpleNamespace(credit_number="CN-AAC5ACB98B90")
        self.assertEqual(invoice_download_filename(invoice), "INV-AAC5ACB98B90.pdf")
        self.assertEqual(credit_note_download_filename(note), "CN-AAC5ACB98B90.pdf")
        self.assertEqual(invoice_download_filename(SimpleNamespace(invoice_number="")), "invoice.pdf")
        self.assertEqual(invoice_download_filename(SimpleNamespace(invoice_number="INV 1/2")), "INV-1-2.pdf")
