"""Payment details sit below the totals. The letterhead keeps logo, address, and contact."""

from datetime import date
from decimal import Decimal
from io import BytesIO

from django.test import TestCase
from django.utils import timezone
from pypdf import PdfReader

from accounts.models import User
from clubs.models import Club, PaymentReception, load_federation_profile
from licenses.models import CreditNote, Invoice, License, LicenseType, ModulePurchase, Order, OrderItem
from members.models import Member
from licenses.pdf_utils import _payment_lines_for_pdf, build_invoice_context, render_credit_note_pdf, render_invoice_pdf

_MM = 72 / 25.4
_HEADER_MM = 50
_BANK_IBAN = "LU860019755547772000"
_BANK_NAME = "Spuerkeess (BCEE)"
_BIC = "BCEELULL"
_PAYCONIQ = "https://pay.example.test/ltf"
_ISSUER = "Luxembourg Taekwondo Federation"
_EMAIL = "secretariat@luxembourgtaekwondo.lu"
_WEBSITE = "https://www.luxembourgtaekwondo.lu"


def _origin(cm, tm):
    a, b, c, d, e, f = cm
    _a2, _b2, _c2, _d2, e2, f2 = tm
    return (a * e2 + c * f2 + e, b * e2 + d * f2 + f)


def _runs(pdf: bytes) -> list[list[dict]]:
    pages = []
    for page in PdfReader(BytesIO(pdf)).pages:
        found = []

        def visitor(text, cm, tm, font_dict, font_size):
            if not text or not str(text).strip():
                return
            x, y = _origin(cm, tm)
            found.append({"text": str(text), "x": x, "y": y, "size": float(font_size or 10)})

        page.extract_text(visitor_text=visitor)
        height = float(page.mediabox.height)
        for run in found:
            run["header"] = run["y"] > height - _HEADER_MM * _MM
        pages.append(found)
    return pages


def _text(pdf: bytes) -> str:
    return "\n".join((page.extract_text() or "") for page in PdfReader(BytesIO(pdf)).pages)


def _header_hits(pages, needle: str) -> list[dict]:
    return [run for page in pages for run in page if run["header"] and needle in run["text"]]


class PaymentDetailLinesTests(TestCase):
    def test_the_holder_line_is_dropped_only_when_it_repeats_the_issuer(self):
        methods = [
            {
                "account_holder": _ISSUER,
                "lines": [_ISSUER, "LU86 0019 7555 4777 2000", "INV-2026-0004"],
            },
            {"account_holder": "Desk treasurer", "lines": ["Desk treasurer", "INV-2026-0004"]},
        ]
        prepared = _payment_lines_for_pdf(methods, _ISSUER)
        self.assertEqual(prepared[0]["lines"], ["LU86 0019 7555 4777 2000", "INV-2026-0004"])
        self.assertEqual(prepared[1]["lines"], ["Desk treasurer", "INV-2026-0004"])
        self.assertEqual(_payment_lines_for_pdf(methods, "  ")[0]["lines"][0], _ISSUER)


class InvoicePaymentLayoutTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(username="layout-admin", password="pass12345", role=User.Roles.LTF_ADMIN)
        profile = load_federation_profile()
        profile.name = _ISSUER
        profile.address_line1 = "3, Route d'Arlon"
        profile.postal_code = "8009"
        profile.locality = "Strassen"
        profile.country = "LU"
        profile.email = _EMAIL
        profile.website = _WEBSITE
        profile.save()
        PaymentReception.objects.filter(federation=True).delete()
        self.club = Club.objects.create(
            name="Taekwondo Vichten",
            address_line1="52b Rue Principale",
            postal_code="9190",
            locality="Vichten",
            email="club@vichten.lu",
            website="https://www.vichten.lu",
            created_by=self.admin,
        )
        PaymentReception.objects.create(
            federation=True,
            kind=PaymentReception.Kind.BANK_TRANSFER,
            name="Bank transfer",
            account_holder=_ISSUER,
            iban=_BANK_IBAN,
            bic=_BIC,
            bank_name=_BANK_NAME,
            enabled=True,
            show_on_invoices=True,
            is_default=True,
            sort_order=0,
        )
        PaymentReception.objects.create(
            federation=True,
            kind=PaymentReception.Kind.PAYCONIQ,
            name="Payconiq",
            link=_PAYCONIQ,
            enabled=True,
            show_on_invoices=True,
            sort_order=1,
        )
        PaymentReception.objects.create(
            club=self.club,
            kind=PaymentReception.Kind.BANK_TRANSFER,
            name="Bank transfer",
            account_holder=self.club.name,
            iban=_BANK_IBAN,
            bic=_BIC,
            bank_name=_BANK_NAME,
            enabled=True,
            show_on_invoices=True,
            is_default=True,
            sort_order=0,
        )
        PaymentReception.objects.create(
            club=self.club,
            kind=PaymentReception.Kind.PAYCONIQ,
            name="Payconiq",
            link=_PAYCONIQ,
            enabled=True,
            show_on_invoices=True,
            sort_order=1,
        )

    def _license_invoice(self, status):
        person = Member.objects.create(club=self.club, first_name="Lea", last_name="Keller")
        license_type = LicenseType.objects.create(name="Annual Standard", code=f"layout-{status}")
        license_row = License.objects.create(
            member=person,
            club=self.club,
            license_type=license_type,
            year=2026,
            status=License.Status.ACTIVE,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
        )
        order = Order.objects.create(club=self.club, ledger=Order.Ledger.FEDERATION, status=Order.Status.PAID)
        OrderItem.objects.create(order=order, license=license_row, price_snapshot=Decimal("30.00"), quantity=1)
        return Invoice.objects.create(
            order=order,
            club=self.club,
            status=status,
            subtotal=Decimal("30.00"),
            total=Decimal("30.00"),
            issued_at=timezone.now(),
            paid_at=timezone.now() if status == Invoice.Status.PAID else None,
        )

    def test_open_letterhead_invoices_keep_payment_details_below_the_header(self):
        invoice = self._license_invoice(Invoice.Status.ISSUED)
        context = build_invoice_context(invoice)
        self.assertTrue(context["license_invoice"])
        self.assertTrue(context["show_payment_details"])
        bank = context["payment_detail_methods"][0]
        self.assertEqual(bank["name"], "Bank transfer")
        self.assertNotIn(_ISSUER, bank["lines"])
        self.assertIn(_ISSUER, context["payment_methods"][0]["lines"])
        self.assertTrue(any("LU86" in line for line in bank["lines"]))
        self.assertIn(_BIC, bank["lines"])
        self.assertIn(_BANK_NAME, bank["lines"])

        pdf = render_invoice_pdf(invoice, base_url="http://localhost")
        self.assertIsNotNone(pdf)
        self.assertEqual(len(PdfReader(BytesIO(pdf)).pages), 1)
        pages = _runs(pdf)
        text = _text(pdf)
        self.assertIn("Payment details", text)
        self.assertIn("Bank transfer", text)
        self.assertIn("Payconiq", text)
        self.assertIn(_PAYCONIQ, text)
        self.assertIn(_EMAIL, text)
        self.assertIn(_WEBSITE, text)
        for needle in ("Bank transfer", "Payconiq", "Spuerkeess", _BIC, "LU86", "pay.example.test"):
            self.assertEqual(_header_hits(pages, needle), [], needle)
        email = [run for run in pages[0] if _EMAIL in run["text"]]
        self.assertTrue(email)
        self.assertTrue(all(run["header"] and run["x"] > 300 for run in email))
        issuer_lines = [run for run in pages[0] if _ISSUER in run["text"]]
        self.assertTrue(issuer_lines)
        self.assertTrue(all(run["x"] < 300 for run in issuer_lines))
        bank_lines = [run for run in pages[0] if "Spuerkeess" in run["text"]]
        self.assertTrue(bank_lines)
        self.assertLess(max(run["y"] for run in bank_lines), min(run["y"] for run in email) - 40)

    def test_a_paid_invoice_leaves_the_payment_list_off(self):
        invoice = self._license_invoice(Invoice.Status.PAID)
        context = build_invoice_context(invoice)
        self.assertFalse(context["show_payment_details"])
        pdf = render_invoice_pdf(invoice, base_url="http://localhost")
        text = _text(pdf)
        pages = _runs(pdf)
        self.assertIn(_EMAIL, text)
        self.assertIn(_WEBSITE, text)
        self.assertNotIn("Payment details", text)
        self.assertNotIn("Bank transfer", text)
        self.assertNotIn("Spuerkeess", text)
        self.assertNotIn("LU86", text)
        self.assertEqual(_header_hits(pages, "Payconiq"), [])

    def test_a_club_invoice_uses_the_same_split(self):
        member = Member.objects.create(club=self.club, first_name="Lea", last_name="Keller")
        order = Order.objects.create(
            club=self.club,
            member=member,
            ledger=Order.Ledger.CLUB,
            status=Order.Status.PENDING,
            subtotal=Decimal("40.00"),
            total=Decimal("40.00"),
        )
        OrderItem.objects.create(order=order, description="Dobok", price_snapshot=Decimal("40.00"), quantity=1)
        invoice = Invoice.objects.create(
            order=order,
            club=self.club,
            member=member,
            status=Invoice.Status.ISSUED,
            subtotal=Decimal("40.00"),
            total=Decimal("40.00"),
            issued_at=timezone.now(),
        )
        context = build_invoice_context(invoice)
        self.assertTrue(context["club_invoice"])
        self.assertNotIn(self.club.name, context["payment_detail_methods"][0]["lines"])
        pdf = render_invoice_pdf(invoice, base_url="http://localhost")
        self.assertEqual(len(PdfReader(BytesIO(pdf)).pages), 1)
        pages = _runs(pdf)
        text = _text(pdf)
        self.assertIn("Payment details", text)
        self.assertIn("club@vichten.lu", text)
        self.assertIn("https://www.vichten.lu", text)
        for needle in ("Bank transfer", "Payconiq", "Spuerkeess", _BIC, "LU86"):
            self.assertEqual(_header_hits(pages, needle), [], needle)
        email = [run for run in pages[0] if "club@vichten.lu" in run["text"]]
        self.assertTrue(all(run["header"] and run["x"] > 280 for run in email))

    def test_a_module_invoice_and_the_plain_invoice_list_methods_below(self):
        module_order = Order.objects.create(
            club=self.club, ledger=Order.Ledger.FEDERATION, status=Order.Status.PENDING
        )
        module_item = OrderItem.objects.create(
            order=module_order,
            description="Club management",
            price_snapshot=Decimal("80.00"),
            quantity=1,
        )
        ModulePurchase.objects.create(
            club=self.club,
            description="Club management",
            price_snapshot=Decimal("80.00"),
            source=ModulePurchase.Source.LEGACY,
            order_item=module_item,
            module_ids=["club-management"],
        )
        module_invoice = Invoice.objects.create(
            order=module_order,
            club=self.club,
            status=Invoice.Status.ISSUED,
            subtotal=Decimal("80.00"),
            total=Decimal("80.00"),
            issued_at=timezone.now(),
        )
        module_context = build_invoice_context(module_invoice)
        self.assertTrue(module_context["module_invoice"])
        module_pdf = render_invoice_pdf(module_invoice, base_url="http://localhost")
        module_pages = _runs(module_pdf)
        self.assertIn("Payment details", _text(module_pdf))
        self.assertEqual(_header_hits(module_pages, "Bank transfer"), [])
        self.assertEqual(_header_hits(module_pages, "Spuerkeess"), [])

        plain_order = Order.objects.create(
            club=self.club, ledger=Order.Ledger.FEDERATION, status=Order.Status.PENDING
        )
        OrderItem.objects.create(
            order=plain_order, description="Hall hire", price_snapshot=Decimal("15.00"), quantity=1
        )
        plain = Invoice.objects.create(
            order=plain_order,
            club=self.club,
            status=Invoice.Status.ISSUED,
            subtotal=Decimal("15.00"),
            total=Decimal("15.00"),
            issued_at=timezone.now(),
        )
        plain_context = build_invoice_context(plain)
        self.assertFalse(plain_context["license_invoice"])
        self.assertFalse(plain_context["module_invoice"])
        self.assertFalse(plain_context["club_invoice"])
        self.assertTrue(plain_context["show_payment_details"])
        plain_pdf = render_invoice_pdf(plain, base_url="http://localhost")
        plain_text = _text(plain_pdf)
        self.assertIn("Payment details", plain_text)
        self.assertIn("Bank transfer", plain_text)
        self.assertLess(plain_text.index("LTF Dojang Hub"), plain_text.index("Payment details"))

    def test_a_credit_note_has_no_payment_block(self):
        invoice = self._license_invoice(Invoice.Status.ISSUED)
        note = CreditNote(invoice=invoice, amount=Decimal("5.00"), reason="Correction", credit_number="CN-2026-0004")
        note.created_at = timezone.now()
        pdf = render_credit_note_pdf(note, base_url="http://localhost")
        text = _text(pdf)
        self.assertIn("Credit note", text)
        self.assertIn(_EMAIL, text)
        self.assertNotIn("Payment details", text)
        self.assertNotIn("Bank transfer", text)
        self.assertNotIn("Spuerkeess", text)
        self.assertNotIn("LU86", text)
