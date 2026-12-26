from decimal import Decimal
from unittest.mock import patch

from django.template.loader import render_to_string
from django.test import TestCase

from accounts.models import User
from clubs.models import Club, PaymentReception
from members.models import Member

from .finance_mail import send_credit_note_email, send_order_confirmation
from .models import CreditNote, CreditNoteLine, Invoice, License, LicenseType, Order, OrderItem, Payment
from .pdf_utils import build_invoice_context
from .tasks import send_invoice_email, send_invoice_reminder_email


class InvoiceEmailAmountTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="invoice-mail-admin",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.club = Club.objects.create(
            name="North Crane Club",
            created_by=self.admin,
            email="office@northcrane.example",
        )
        self.member = Member.objects.create(
            club=self.club,
            first_name="Nora",
            last_name="Keller",
            email="nora@example.com",
        )

    def _invoice(self, *, total, ledger=Order.Ledger.FEDERATION, status=Invoice.Status.ISSUED, **extra):
        order = Order.objects.create(
            club=self.club,
            member=self.member,
            ledger=ledger,
            status=Order.Status.PENDING,
            subtotal=total,
            tax_total=Decimal("0.00"),
            total=total,
        )
        return Invoice.objects.create(
            order=order,
            club=self.club,
            member=self.member,
            status=status,
            subtotal=total,
            tax_total=Decimal("0.00"),
            total=total,
            **extra,
        )

    def _sent_text(self, send):
        self.assertTrue(send.called)
        return send.call_args.args[3]

    @patch("licenses.tasks.render_invoice_pdf", return_value=b"%PDF-test")
    @patch("licenses.tasks.send_resend_email", return_value=(True, ""))
    def test_paid_license_invoice_email_matches_the_pdf_total(self, send, _pdf):
        invoice = self._invoice(total=Decimal("80.00"), status=Invoice.Status.PAID)
        Payment.objects.create(
            invoice=invoice,
            order=invoice.order,
            amount=Decimal("80.00"),
            status=Payment.Status.PAID,
        )
        self.assertEqual(invoice.outstanding(), Decimal("0.00"))
        context = build_invoice_context(invoice)
        printed = context["total_amount"]
        self.assertEqual(context["settlement_label"], "Amount paid")
        self.assertEqual(context["settlement_amount"], printed)

        send_invoice_email(invoice.id)

        text = self._sent_text(send)
        self.assertIn(f"Amount paid: {printed}", text)
        self.assertIn("80,00 €", text)
        self.assertNotIn("Amount due:", text)
        self.assertNotIn("Total due: 0,00 €", text)
        self.assertNotIn("0.00", text)

    @patch("licenses.tasks.render_invoice_pdf", return_value=b"%PDF-test")
    @patch("licenses.tasks.send_resend_email", return_value=(True, ""))
    def test_club_invoice_email_matches_the_pdf_total(self, send, _pdf):
        invoice = self._invoice(
            total=Decimal("45.50"),
            ledger=Order.Ledger.CLUB,
            delivery_method=Invoice.DeliveryMethod.EMAIL,
            bill_to_email="payer@example.com",
        )
        context = build_invoice_context(invoice)
        printed = context["total_amount"]
        self.assertEqual(context["settlement_label"], "Amount due")

        send_invoice_email(invoice.id, ["payer@example.com"])

        text = self._sent_text(send)
        self.assertIn(f"Amount due: {printed}", text)
        self.assertIn("45,50 €", text)
        self.assertNotIn("Amount paid:", text)
        self.assertEqual(send.call_args.args[0], "payer@example.com")
        for language, pdf_label in (("fr", "Montant dû"), ("de", "Fälliger Betrag"), ("lb", "Ze bezuelen")):
            Club.objects.filter(pk=self.club.pk).update(communication_language=language)
            invoice.club.refresh_from_db()
            self.assertEqual(build_invoice_context(invoice)["settlement_label"], pdf_label)

    @patch("licenses.tasks.render_invoice_pdf", return_value=b"%PDF-test")
    @patch("licenses.tasks.send_resend_email", return_value=(True, ""))
    def test_reminder_uses_the_balance_after_payments_and_credits(self, send, _pdf):
        invoice = self._invoice(total=Decimal("100.00"))
        Payment.objects.create(
            invoice=invoice,
            order=invoice.order,
            amount=Decimal("40.00"),
            status=Payment.Status.PAID,
        )
        CreditNote.objects.create(invoice=invoice, amount=Decimal("10.00"), reason="Goodwill")

        send_invoice_reminder_email(invoice.id)

        text = self._sent_text(send)
        self.assertIn("Amount still due: 50,00 €", text)
        self.assertNotIn("100,00 €", text)
        self.assertNotIn("Amount still due: 0,00 €", text)

    @patch("licenses.tasks.render_invoice_pdf", return_value=b"%PDF-test")
    @patch("licenses.tasks.send_resend_email", return_value=(True, ""))
    def test_amount_is_translated_and_keeps_the_pdf_format(self, send, _pdf):
        invoice = self._invoice(total=Decimal("80.00"), status=Invoice.Status.PAID)
        Payment.objects.create(
            invoice=invoice,
            order=invoice.order,
            amount=Decimal("80.00"),
            status=Payment.Status.PAID,
        )
        expected = (
            ("lb", "Bezuelt: 80,00 €", "Bezuelt", "Lizenz-ID"),
            ("fr", "Montant payé : 80,00 €", "Montant payé", "N° de licence"),
            ("de", "Bezahlter Betrag: 80,00 €", "Bezahlter Betrag", "Lizenz-ID"),
        )
        for language, email_line, pdf_label, column in expected:
            Club.objects.filter(pk=self.club.pk).update(communication_language=language)
            invoice.club.refresh_from_db()
            send.reset_mock()
            send_invoice_email(invoice.id)
            self.assertIn(email_line, self._sent_text(send))
            context = build_invoice_context(invoice)
            self.assertEqual(context["settlement_label"], pdf_label)
            html = render_to_string("finance/ltf_license_invoice_pdf.html", context)
            self.assertIn(pdf_label, html)
            self.assertIn(column, html)
            self.assertIn(context["labels"]["total"], html)


class BillingEmailTableTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="billing-mail-admin",
            password="pass12345",
            role=User.Roles.LTF_ADMIN,
        )
        self.club = Club.objects.create(
            name="South Crane Club",
            created_by=self.admin,
            email="office@southcrane.example",
        )
        self.license_type = LicenseType.objects.create(name="Annual", code="annual-mail")
        PaymentReception.objects.create(
            federation=True,
            kind=PaymentReception.Kind.BANK_TRANSFER,
            name="Bank transfer",
            account_holder="Luxembourg Taekwondo Federation",
            iban="LU860019755547772000",
            bic="BCEELULL",
            enabled=True,
            show_on_invoices=True,
            is_default=True,
        )

    def _member(self, first_name: str) -> Member:
        return Member.objects.create(
            club=self.club,
            first_name=first_name,
            last_name="Keller",
            email=f"{first_name.lower()}@example.com",
        )

    def _license_invoice(self, *, count: int, unit: Decimal, status=Invoice.Status.ISSUED):
        total = unit * count
        holder = self._member("Nora")
        order = Order.objects.create(
            club=self.club,
            member=holder,
            ledger=Order.Ledger.FEDERATION,
            status=Order.Status.PENDING,
            subtotal=total,
            tax_total=Decimal("0.00"),
            total=total,
        )
        items = []
        for index in range(count):
            member = holder if index == 0 else self._member(f"Lea{chr(64 + index)}")
            license_record = License.objects.create(
                member=member,
                club=self.club,
                license_type=self.license_type,
                year=2026,
                status=License.Status.PENDING,
            )
            items.append(
                OrderItem.objects.create(
                    order=order,
                    license=license_record,
                    description="",
                    price_snapshot=unit,
                    quantity=1,
                )
            )
        invoice = Invoice.objects.create(
            order=order,
            club=self.club,
            member=holder,
            status=status,
            subtotal=total,
            tax_total=Decimal("0.00"),
            total=total,
        )
        return invoice, items

    def _html(self, send):
        self.assertTrue(send.called)
        return send.call_args.args[2]

    @patch("licenses.tasks.render_invoice_pdf", return_value=b"%PDF-test")
    @patch("licenses.tasks.send_resend_email", return_value=(True, ""))
    def test_identical_license_rows_group_with_qty_and_headings(self, send, _pdf):
        invoice, _items = self._license_invoice(count=5, unit=Decimal("30.00"))
        send_invoice_email(invoice.id)
        html = self._html(send)
        self.assertEqual(html.count("Annual 2026"), 4)
        self.assertNotIn("Lizenz [Lizenz]", html)
        self.assertNotIn("License [License]", html)
        for heading in (
            "Item",
            "Qty",
            "Unit price",
            "Article",
            "Qté",
            "Prix unitaire",
            "Posten",
            "Menge",
            "Einzelpreis",
            "Zuel",
            "Eenzelpräis",
        ):
            self.assertIn(heading, html)
        self.assertIn(">5</td>", html)
        self.assertIn("30.00 EUR", html)
        self.assertIn("150.00 EUR", html)
        self.assertIn("margin:0 0 20px 0", html)
        self.assertIn("<thead>", html)

    @patch("licenses.tasks.render_invoice_pdf", return_value=b"%PDF-test")
    @patch("licenses.tasks.send_resend_email", return_value=(True, ""))
    def test_paid_invoice_email_hides_amount_due_and_bank_transfer(self, send, _pdf):
        invoice, _items = self._license_invoice(count=1, unit=Decimal("80.00"), status=Invoice.Status.PAID)
        Payment.objects.create(
            invoice=invoice,
            order=invoice.order,
            amount=Decimal("80.00"),
            status=Payment.Status.PAID,
        )
        send_invoice_email(invoice.id)
        html = self._html(send)
        self.assertIn("Paid", html)
        self.assertIn("80.00 EUR", html)
        self.assertNotIn("Amount due", html)
        self.assertNotIn("Montant dû", html)
        self.assertNotIn("Fälliger Betrag", html)
        self.assertNotIn("Ze bezuelen", html)
        self.assertNotIn("LU86 0019 7555 4777 2000", html)
        self.assertNotIn("Bank transfer", html)

    @patch("licenses.tasks.render_invoice_pdf", return_value=b"%PDF-test")
    @patch("licenses.tasks.send_resend_email", return_value=(True, ""))
    def test_unpaid_invoice_and_reminder_keep_amount_due_and_bank_transfer(self, send, _pdf):
        invoice, _items = self._license_invoice(count=1, unit=Decimal("45.00"))
        send_invoice_email(invoice.id)
        html = self._html(send)
        self.assertIn("Amount due", html)
        self.assertIn("LU86 0019 7555 4777 2000", html)
        self.assertIn("Bank transfer", html)

        send.reset_mock()
        send_invoice_reminder_email(invoice.id)
        reminder = self._html(send)
        self.assertIn("Amount due", reminder)
        self.assertIn("LU86 0019 7555 4777 2000", reminder)
        self.assertIn("Bank transfer", reminder)

    @patch("licenses.finance_mail.send_resend_email", return_value=(True, ""))
    def test_credit_note_email_lists_credited_lines_not_the_original_invoice(self, send):
        invoice, items = self._license_invoice(count=5, unit=Decimal("30.00"))
        note = CreditNote.objects.create(invoice=invoice, amount=Decimal("60.00"), reason="Two licenses cancelled")
        for item in items[:2]:
            CreditNoteLine.objects.create(
                credit_note=note,
                order_item=item,
                license=item.license,
                amount=Decimal("30.00"),
                member_name_snapshot="Keller Lea",
                license_label_snapshot="Annual 2026",
            )
        send_credit_note_email(note.id)
        html = self._html(send)
        self.assertEqual(html.count("Annual 2026"), 4)
        self.assertIn(">2</td>", html)
        self.assertIn("60.00 EUR", html)
        self.assertNotIn("150.00 EUR", html)
        self.assertIn(invoice.invoice_number, html)
        self.assertNotIn("LU86 0019 7555 4777 2000", html)
        self.assertNotIn("Bank transfer", html)
        self.assertIn("Credited", html)

    @patch("licenses.finance_mail.send_resend_email", return_value=(True, ""))
    def test_manual_credit_note_email_uses_one_summary_row(self, send):
        invoice, _items = self._license_invoice(count=5, unit=Decimal("30.00"))
        note = CreditNote.objects.create(invoice=invoice, amount=Decimal("40.00"), reason="Goodwill gesture")
        send_credit_note_email(note.id)
        html = self._html(send)
        self.assertEqual(html.count("Goodwill gesture"), 4)
        self.assertIn("40.00 EUR", html)
        self.assertNotIn("150.00 EUR", html)
        self.assertNotIn("Annual 2026", html)
        self.assertNotIn("LU86 0019 7555 4777 2000", html)

    @patch("licenses.finance_mail.send_resend_email", return_value=(True, ""))
    def test_order_confirmation_email_uses_the_grouped_table(self, send):
        invoice, _items = self._license_invoice(count=3, unit=Decimal("30.00"))
        self.assertTrue(send_order_confirmation(invoice.order_id))
        html = self._html(send)
        self.assertEqual(html.count("Annual 2026"), 4)
        self.assertIn(">3</td>", html)
        self.assertIn("90.00 EUR", html)
        self.assertIn("Unit price", html)
        self.assertIn("Confirmed", html)
        self.assertNotIn("Bank transfer", html)

    def test_a_category_pill_is_omitted_when_it_repeats_the_item_label(self):
        from accounts.email_layout import invoice_email_payload

        holder = self._member("Mira")
        order = Order.objects.create(
            club=self.club,
            member=holder,
            ledger=Order.Ledger.CLUB,
            status=Order.Status.PENDING,
            subtotal=Decimal("12.00"),
            tax_total=Decimal("0.00"),
            total=Decimal("12.00"),
        )
        OrderItem.objects.create(
            order=order,
            description="License fee",
            is_license_fee=True,
            price_snapshot=Decimal("12.00"),
            quantity=1,
        )
        invoice = Invoice.objects.create(
            order=order,
            club=self.club,
            member=holder,
            status=Invoice.Status.ISSUED,
            subtotal=Decimal("12.00"),
            tax_total=Decimal("0.00"),
            total=Decimal("12.00"),
        )
        payload = invoice_email_payload(invoice, language="en", amount="12.00 EUR", status_key="open")
        self.assertEqual(payload["lines"][0]["label"], "License fee")
        self.assertEqual(payload["lines"][0]["category"], "")
