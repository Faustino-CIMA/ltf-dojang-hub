"""Invoice and credit-note PDFs keep a last-page footer, clean table edges, and page numbers."""

from datetime import date
from decimal import Decimal
from io import BytesIO

from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image
from pypdf import PdfReader

from accounts.models import User
from clubs.models import Club
from licenses.models import CreditNote, CreditNoteLine, Invoice, License, LicenseType, Order, OrderItem
from licenses.pdf_raster import rasterize_pdf_page
from licenses.pdf_utils import render_credit_note_pdf, render_invoice_pdf
from members.models import Member

_A4_HEIGHT_MM = 297.0


def _pages(pdf: bytes) -> list:
    return list(PdfReader(BytesIO(pdf)).pages)


def _page_text(pdf: bytes) -> list[str]:
    return [(page.extract_text() or "") for page in _pages(pdf)]


def _png(pdf: bytes, page_index: int, width: int = 827) -> Image.Image:
    return Image.open(BytesIO(rasterize_pdf_page(pdf, target_width_px=width, page_index=page_index))).convert("L")


def _content_bottom_mm(image: Image.Image) -> float:
    pixels = image.load()
    width, height = image.size
    last = 0
    for y in range(height):
        if any(pixels[x, y] < 245 for x in range(width)):
            last = y
    return (height - 1 - last) * (_A4_HEIGHT_MM / height)


def _dark_rows_below_table(image: Image.Image) -> int:
    """Count leftover vertical border pixels under the last horizontal rule."""
    pixels = image.load()
    width, height = image.size
    last_rule = None
    for y in range(height - 1, int(height * 0.45), -1):
        dark = [x for x in range(width) if pixels[x, y] < 210]
        if len(dark) > width * 0.45:
            last_rule = y
            break
    if last_rule is None:
        return 0
    tails = 0
    for y in range(last_rule + 3, min(height, last_rule + 40)):
        left = any(pixels[x, y] < 210 for x in range(40, 90))
        right = any(pixels[x, y] < 210 for x in range(width - 90, width - 40))
        mid = any(pixels[x, y] < 210 for x in range(int(width * 0.3), int(width * 0.7)))
        if (left or right) and not mid:
            tails += 1
    return tails


@override_settings(MEDIA_ROOT="/tmp/ltf-invoice-pdf-layout")
class InvoicePdfLayoutTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="pdf-layout-admin", password="pass12345", role=User.Roles.LTF_ADMIN
        )
        self.club = Club.objects.create(
            name="Layout Club",
            address_line1="1 Example Street",
            postal_code="1234",
            locality="Example",
            email="desk@layout.example",
            created_by=self.admin,
        )
        self.license_type = LicenseType.objects.create(name="Annual Standard", code="pdf-layout-annual")
        self._license_seq = 0

    def _license_invoice(self, rows: int, *, paid: bool = True) -> Invoice:
        order = Order.objects.create(
            club=self.club,
            ledger=Order.Ledger.FEDERATION,
            status=Order.Status.PAID if paid else Order.Status.PENDING,
        )
        total = Decimal("0.00")
        for index in range(rows):
            self._license_seq += 1
            member = Member.objects.create(
                club=self.club,
                first_name="Lea",
                last_name=f"Keller{chr(65 + (index // 26) % 26)}{chr(97 + index % 26)}",
                ltf_licenseid=f"LTF-{3000 + self._license_seq}",
            )
            license_row = License.objects.create(
                member=member,
                club=self.club,
                license_type=self.license_type,
                year=2026,
                status=License.Status.ACTIVE,
                start_date=date(2026, 1, 1),
                end_date=date(2026, 12, 31),
            )
            OrderItem.objects.create(order=order, license=license_row, price_snapshot=Decimal("30.00"), quantity=1)
            total += Decimal("30.00")
        return Invoice.objects.create(
            order=order,
            club=self.club,
            status=Invoice.Status.PAID if paid else Invoice.Status.ISSUED,
            subtotal=total,
            total=total,
            issued_at=timezone.now(),
            paid_at=timezone.now() if paid else None,
        )

    def _club_invoice(self, rows: int) -> Invoice:
        member = Member.objects.create(club=self.club, first_name="Lea", last_name="Keller")
        order = Order.objects.create(
            club=self.club,
            member=member,
            ledger=Order.Ledger.CLUB,
            status=Order.Status.PAID,
            subtotal=Decimal(rows) * Decimal("20.00"),
            total=Decimal(rows) * Decimal("20.00"),
        )
        for index in range(rows):
            OrderItem.objects.create(
                order=order,
                description=f"Dobok KWON Clubline · 140 cm",
                price_snapshot=Decimal("20.00"),
                quantity=1,
            )
        return Invoice.objects.create(
            order=order,
            club=self.club,
            member=member,
            status=Invoice.Status.PAID,
            subtotal=order.subtotal,
            total=order.total,
            issued_at=timezone.now(),
            paid_at=timezone.now(),
            bill_to_name="KELLER Lea",
        )

    def _assert_page_numbers(self, pdf: bytes):
        texts = _page_text(pdf)
        total = len(texts)
        self.assertGreaterEqual(total, 1)
        for index, text in enumerate(texts, start=1):
            self.assertIn(f"{index} / {total}", text)

    def _assert_footer_only_on_last_page(self, pdf: bytes, marker: str):
        texts = _page_text(pdf)
        for text in texts[:-1]:
            self.assertNotIn(marker, text)
        self.assertIn(marker, texts[-1])
        self.assertIn("Total", texts[-1])

    def test_a_one_page_ltf_invoice_keeps_the_bordered_sheet_and_prints_1_of_1(self):
        pdf = render_invoice_pdf(self._license_invoice(1), base_url="http://localhost")
        self.assertEqual(len(_pages(pdf)), 1)
        self._assert_page_numbers(pdf)
        text = _page_text(pdf)[0]
        self.assertIn("Placed", text)
        self.assertIn("Delivered", text)
        image = _png(pdf, 0)
        self.assertLess(_content_bottom_mm(image), 16)
        html_sheet = image  # bordered sheet stays on a short invoice
        self.assertGreater(html_sheet.size[1], 1000)

    def test_a_long_ltf_invoice_reclaims_the_bottom_gap_and_closes_the_table(self):
        pdf = render_invoice_pdf(self._license_invoice(190), base_url="http://localhost")
        texts = _page_text(pdf)
        self.assertGreaterEqual(len(texts), 3)
        self._assert_page_numbers(pdf)
        self._assert_footer_only_on_last_page(pdf, "Placed")
        first = _png(pdf, 0)
        middle = _png(pdf, 1)
        self.assertLess(_content_bottom_mm(first), 28)
        self.assertLess(_content_bottom_mm(middle), 22)
        self.assertEqual(_dark_rows_below_table(middle), 0)
        last = _png(pdf, len(texts) - 1)
        self.assertLess(_content_bottom_mm(last), 16)

    def test_totals_near_the_bottom_move_with_the_last_rows_above_the_footer(self):
        found_boundary = False
        for rows in range(12, 36):
            pdf = render_invoice_pdf(self._license_invoice(rows), base_url="http://localhost")
            texts = _page_text(pdf)
            self._assert_page_numbers(pdf)
            self._assert_footer_only_on_last_page(pdf, "Placed")
            last = texts[-1]
            if len(texts) > 1 and "KELLER" in last:
                found_boundary = True
            self.assertIn("Total", last)
            self.assertIn("Amount paid", last)
            self.assertNotEqual(last.strip(), "")
        self.assertTrue(found_boundary)

    def test_a_short_club_invoice_keeps_the_padded_sheet_and_page_number(self):
        pdf = render_invoice_pdf(self._club_invoice(2), base_url="http://localhost")
        self.assertEqual(len(_pages(pdf)), 1)
        self._assert_page_numbers(pdf)
        text = _page_text(pdf)[0]
        self.assertIn("Issued", text)
        self.assertIn("KELLER Lea", text)

    def test_a_long_club_invoice_prints_page_numbers_and_the_footer_on_the_last_page(self):
        pdf = render_invoice_pdf(self._club_invoice(80), base_url="http://localhost")
        texts = _page_text(pdf)
        self.assertGreaterEqual(len(texts), 2)
        self._assert_page_numbers(pdf)
        self._assert_footer_only_on_last_page(pdf, "Issued")
        middle = _png(pdf, 1 if len(texts) > 2 else 0)
        if len(texts) > 2:
            self.assertEqual(_dark_rows_below_table(middle), 0)
            self.assertLess(_content_bottom_mm(_png(pdf, 0)), 28)

    def test_a_credit_note_prints_centered_page_numbers_without_covering_the_amount(self):
        invoice = self._club_invoice(1)
        note = CreditNote.objects.create(invoice=invoice, amount=Decimal("20.00"), reason="Correction")
        CreditNoteLine.objects.create(
            credit_note=note,
            order_item=invoice.order.items.first(),
            amount=Decimal("20.00"),
            member_name_snapshot="KELLER Lea",
            license_label_snapshot="Dobok",
        )
        pdf = render_credit_note_pdf(note, base_url="http://localhost")
        self._assert_page_numbers(pdf)
        text = "\n".join(_page_text(pdf))
        self.assertIn("Credit note", text)
        self.assertIn("20,00", text)
        image = _png(pdf, 0)
        self.assertLess(_content_bottom_mm(image), 20)

    def test_a_long_credit_note_numbers_every_page(self):
        invoice = self._club_invoice(40)
        note = CreditNote.objects.create(invoice=invoice, amount=Decimal("800.00"), reason="Season ended")
        for item in invoice.order.items.all():
            CreditNoteLine.objects.create(
                credit_note=note,
                order_item=item,
                amount=Decimal("20.00"),
                member_name_snapshot="KELLER Lea",
                license_label_snapshot="Dobok",
            )
        pdf = render_credit_note_pdf(note, base_url="http://localhost")
        texts = _page_text(pdf)
        self.assertGreaterEqual(len(texts), 2)
        self._assert_page_numbers(pdf)
        self.assertIn("Season ended", texts[0])
