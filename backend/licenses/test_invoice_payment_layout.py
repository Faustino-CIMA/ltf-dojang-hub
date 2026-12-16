"""The invoice header lists bank accounts and does not overlap the contact lines."""

from datetime import date
from decimal import Decimal
from io import BytesIO

from django.core.exceptions import ValidationError
from django.template.loader import render_to_string
from django.test import TestCase
from django.utils import timezone
from pypdf import PdfReader

from accounts.models import User
from clubs.models import Club, PaymentReception, load_federation_profile
from licenses.models import CreditNote, Invoice, License, LicenseType, Order, OrderItem, Payment
from licenses.pdf_utils import build_invoice_context, header_banks_for_invoice, render_credit_note_pdf, render_invoice_pdf
from licenses.serializers import ConfirmPaymentSerializer
from members.models import Member

_MM = 72 / 25.4
_ISSUER = "Luxembourg Taekwondo Federation"
_EMAIL = "secretariat@luxembourgtaekwondo.lu"
_WEBSITE = "https://www.luxembourgtaekwondo.lu"
_IBAN_MAIN = "LU860019755547772000"
_IBAN_SECOND = "LU280019400644750000"
_IBAN_EXTRA = "LU660194006447500000"
_MAIN = "Spuerkeess (BCEE) - BCEELULL"
_SECOND = "BGL BNP Paribas - BGLLLULL"
_GROUPED_MAIN = "LU86 0019 7555 4777 2000"


def _origin(cm, tm):
    a, b, c, d, e, f = cm
    _a2, _b2, _c2, _d2, e2, f2 = tm
    return (a * e2 + c * f2 + e, b * e2 + d * f2 + f)


def _runs(pdf: bytes) -> list[dict]:
    found = []
    for page in PdfReader(BytesIO(pdf)).pages:
        def visitor(text, cm, tm, font_dict, font_size, found=found):
            if not text or not str(text).strip():
                return
            x, y = _origin(cm, tm)
            found.append({"text": str(text), "x": x, "y": y, "size": float(font_size or 10)})

        page.extract_text(visitor_text=visitor)
    return found


def _box(run: dict) -> tuple[float, float, float, float]:
    width = max(run["size"] * 0.42 * len(run["text"].strip()), 4)
    return (run["x"], run["y"], run["x"] + width, run["y"] + run["size"] * 0.85)


def _overlaps(left: dict, right: dict) -> bool:
    ax0, ay0, ax1, ay1 = _box(left)
    bx0, by0, bx1, by1 = _box(right)
    return ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1


def _text(pdf: bytes) -> str:
    return "\n".join((page.extract_text() or "") for page in PdfReader(BytesIO(pdf)).pages)


class HeaderBankLineTests(TestCase):
    def test_a_missing_part_is_left_off_the_bank_line(self):
        admin = User.objects.create_user(username="bank-line-admin", password="pass12345", role=User.Roles.LTF_ADMIN)
        club = Club.objects.create(name="Line Club", created_by=admin)
        order = Order.objects.create(club=club, ledger=Order.Ledger.CLUB, status=Order.Status.PENDING)
        OrderItem.objects.create(order=order, description="Fee", price_snapshot=Decimal("10.00"), quantity=1)
        invoice = Invoice.objects.create(
            order=order,
            club=club,
            status=Invoice.Status.ISSUED,
            subtotal=Decimal("10.00"),
            total=Decimal("10.00"),
            issued_at=timezone.now(),
        )
        PaymentReception.objects.create(
            club=club,
            kind=PaymentReception.Kind.BANK_TRANSFER,
            name="No BIC",
            iban=_IBAN_MAIN,
            bank_name="Spuerkeess (BCEE)",
            enabled=True,
            show_on_invoices=True,
            is_default=True,
        )
        bic_only = PaymentReception.objects.create(
            club=club,
            kind=PaymentReception.Kind.BANK_TRANSFER,
            name="No bank name",
            iban=_IBAN_SECOND,
            bic="BGLLLULL",
            enabled=True,
            show_on_invoices=True,
            sort_order=1,
        )
        PaymentReception.objects.filter(pk=bic_only.pk).update(bank_name="")
        lines = header_banks_for_invoice(invoice)
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0]["lines"][0], "Spuerkeess (BCEE)")
        self.assertNotIn(" - ", lines[0]["lines"][0])
        PaymentReception.objects.filter(club=club, is_default=True).update(is_default=False)
        PaymentReception.objects.filter(pk=bic_only.pk).update(is_default=True)
        bic_lines = header_banks_for_invoice(invoice)
        self.assertEqual(bic_lines[0]["lines"][0], "BGLLLULL")


class InvoiceHeaderLayoutTests(TestCase):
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
        self._banks(federation=True)
        self._banks(club=self.club)
        PaymentReception.objects.create(
            federation=True,
            kind=PaymentReception.Kind.WERO,
            name="Wero desk",
            alias="+352621000000",
            enabled=True,
            show_on_invoices=True,
            sort_order=9,
        )

    def _banks(self, *, federation=False, club=None):
        PaymentReception.objects.create(
            federation=federation,
            club=club,
            kind=PaymentReception.Kind.BANK_TRANSFER,
            name="Main account",
            account_holder=_ISSUER if federation else club.name,
            iban=_IBAN_MAIN,
            bic="BCEELULL",
            bank_name="Spuerkeess (BCEE)",
            enabled=True,
            show_on_invoices=True,
            is_default=True,
            sort_order=2,
        )
        PaymentReception.objects.create(
            federation=federation,
            club=club,
            kind=PaymentReception.Kind.BANK_TRANSFER,
            name="Second account",
            account_holder="Desk treasurer",
            iban=_IBAN_SECOND,
            bic="BGLLLULL",
            bank_name="BGL BNP Paribas",
            enabled=True,
            show_on_invoices=True,
            sort_order=0,
        )
        PaymentReception.objects.create(
            federation=federation,
            club=club,
            kind=PaymentReception.Kind.BANK_TRANSFER,
            name="Extra account",
            iban=_IBAN_EXTRA,
            bic="CCRALULL",
            bank_name="Raiffeisen",
            enabled=True,
            show_on_invoices=True,
            sort_order=1,
        )

    def _license_invoice(self, status):
        person = Member.objects.create(club=self.club, first_name="Lea", last_name="Keller")
        license_type = LicenseType.objects.create(name="Annual Standard", code=f"layout-{status}-{person.id}")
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

    def _assert_header_does_not_overlap(self, pdf: bytes, email: str):
        runs = _runs(pdf)
        contact = [run for run in runs if email in run["text"] or _WEBSITE in run["text"] or "vichten.lu" in run["text"]]
        banks = [run for run in runs if "Spuerkeess" in run["text"] or "BGL" in run["text"] or "LU86" in run["text"] or "LU28" in run["text"]]
        self.assertTrue(contact)
        self.assertTrue(banks)
        for bank in banks:
            for line in contact:
                self.assertFalse(_overlaps(bank, line), (bank["text"], line["text"]))
            self.assertLess(bank["y"], min(line["y"] for line in contact if line["text"].strip()))
        recipient = [run for run in runs if "KELLER" in run["text"] or "Taekwondo Vichten" in run["text"]]
        for bank in banks:
            for line in recipient:
                self.assertFalse(_overlaps(bank, line), (bank["text"], line["text"]))

    def test_an_open_invoice_puts_two_bank_accounts_under_the_contact_lines(self):
        invoice = self._license_invoice(Invoice.Status.ISSUED)
        context = build_invoice_context(invoice)
        self.assertEqual(
            [bank["lines"][0] for bank in context["header_banks"]],
            [_MAIN],
        )
        self.assertIn(_GROUPED_MAIN, context["header_banks"][0]["lines"])
        self.assertIn("Wero desk", [method["name"] for method in context["payment_methods"]])
        pdf = render_invoice_pdf(invoice, base_url="http://localhost")
        text = _text(pdf)
        self.assertIn(_MAIN, text)
        self.assertNotIn(_SECOND, text)
        self.assertIn(_GROUPED_MAIN, text)
        self.assertIn(_EMAIL, text)
        self.assertIn(_WEBSITE, text)
        self.assertNotIn("Raiffeisen", text)
        self.assertNotIn("Wero desk", text)
        self.assertNotIn("Payment details", text)
        self.assertNotIn("Amount due", text)
        self.assertNotIn("Amount paid", text)
        self.assertIn("Total", text)
        html = render_to_string("finance/ltf_license_invoice_pdf.html", context)
        self.assertIn("font-weight: 700", html)
        self.assertIn('class="name"', html)
        self._assert_header_does_not_overlap(pdf, _EMAIL)

    def test_a_paid_invoice_keeps_amount_paid_and_the_bank_lines(self):
        invoice = self._license_invoice(Invoice.Status.PAID)
        text = _text(render_invoice_pdf(invoice, base_url="http://localhost"))
        self.assertIn("Amount paid", text)
        self.assertIn(_MAIN, text)
        self.assertNotIn("Amount due", text)
        self.assertNotIn("Payment details", text)

    def test_a_club_invoice_and_a_credit_note_use_the_same_header(self):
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
        pdf = render_invoice_pdf(invoice, base_url="http://localhost")
        text = _text(pdf)
        self.assertIn(_MAIN, text)
        self.assertNotIn(_SECOND, text)
        self.assertIn("club@vichten.lu", text)
        self.assertNotIn("Raiffeisen", text)
        self.assertNotIn("Amount due", text)
        self._assert_header_does_not_overlap(pdf, "club@vichten.lu")
        note = CreditNote(invoice=invoice, amount=Decimal("5.00"), reason="Correction", credit_number="CN-2026-0004")
        note.created_at = timezone.now()
        note_text = _text(render_credit_note_pdf(note, base_url="http://localhost"))
        self.assertIn("Credit note", note_text)
        self.assertIn(_MAIN, note_text)
        self.assertNotIn(_SECOND, note_text)
        self.assertIn("club@vichten.lu", note_text)
        self.assertNotIn("Payment details", note_text)
        self.assertNotIn("Raiffeisen", note_text)

    def test_payconiq_cannot_be_added_and_old_payments_keep_the_label(self):
        with self.assertRaises(ValidationError):
            PaymentReception(
                federation=True,
                kind="payconiq",
                name="Payconiq",
                link="https://pay.example.test/ltf",
            ).save()
        invoice = self._license_invoice(Invoice.Status.PAID)
        payment = Payment.objects.create(
            invoice=invoice,
            order=invoice.order,
            amount=Decimal("30.00"),
            method=Payment.Method.OTHER,
            provider=Payment.Provider.PAYCONIQ,
            status=Payment.Status.PAID,
        )
        payment.refresh_from_db()
        self.assertEqual(payment.provider, Payment.Provider.PAYCONIQ)
        self.assertEqual(payment.get_provider_display(), "Payconiq")
        refused = ConfirmPaymentSerializer(data={"payment_provider": "payconiq"})
        self.assertFalse(refused.is_valid())
