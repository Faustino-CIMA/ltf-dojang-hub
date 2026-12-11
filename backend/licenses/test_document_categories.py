"""Category badges for federation and club documents. Fake club Example Dojang."""

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from accounts.models import User
from clubs.models import Club
from licenses.bank_recon import _score
from licenses.document_categories import categories_for_items, order_categories, order_items_prefetch
from licenses.models import ClubFeeType, Invoice, Order, OrderItem


class Line:
    def __init__(self, **kwargs):
        self.license_id = kwargs.get("license_id")
        self.fee_type_id = kwargs.get("fee_type_id")
        self.is_license_fee = kwargs.get("is_license_fee", False)
        self.is_module = kwargs.get("is_module", False)


class DocumentCategoryTests(TestCase):
    def test_federation_and_club_lines_keep_every_matching_category(self):
        self.assertEqual(categories_for_items("federation", [Line(license_id=1)]), ["license"])
        self.assertEqual(categories_for_items("federation", [Line(is_module=True)]), ["module"])
        self.assertEqual(categories_for_items("federation", [Line(fee_type_id=4)]), ["club_fee"])
        self.assertEqual(
            categories_for_items(
                "federation",
                [Line(license_id=1), Line(is_module=True), Line(fee_type_id=4)],
            ),
            ["license", "module", "club_fee"],
        )
        self.assertEqual(
            categories_for_items(
                "club",
                [Line(fee_type_id=4, is_license_fee=True), Line(fee_type_id=5)],
            ),
            ["license_fee", "membership_fee"],
        )

    def test_saved_rows_use_one_item_query_for_the_whole_list(self):
        owner = User.objects.create_user(username="cat-owner", password="pass12345", role=User.Roles.LTF_ADMIN)
        club = Club.objects.create(name="Example Dojang", created_by=owner)
        fee = ClubFeeType.objects.create(name="Example fee", code="example-fee")
        license_fee = ClubFeeType.objects.create(name="Example license fee", code="example-license-fee")
        invoices = []
        for offset in (1, 2):
            order = Order.objects.create(
                club=club,
                ledger=Order.Ledger.CLUB,
                status=Order.Status.PENDING,
                currency="EUR",
                subtotal=Decimal("10.00"),
                total=Decimal("10.00"),
            )
            OrderItem.objects.create(
                order=order,
                fee_type=fee,
                description="Membership",
                price_snapshot=Decimal("10.00"),
            )
            OrderItem.objects.create(
                order=order,
                fee_type=license_fee,
                description="License fee",
                is_license_fee=True,
                price_snapshot=Decimal("5.00"),
            )
            invoices.append(
                Invoice.objects.create(
                    order=order,
                    club=club,
                    status=Invoice.Status.ISSUED,
                    currency="EUR",
                    subtotal=Decimal("15.00"),
                    total=Decimal("15.00"),
                    invoice_number=f"INV-{club.code}-2026-00{offset}",
                )
            )

        def listed(rows):
            queryset = Invoice.objects.filter(pk__in=[row.pk for row in rows]).select_related("order").prefetch_related(
                order_items_prefetch("order__items")
            )
            with CaptureQueriesContext(connection) as captured:
                loaded = list(queryset)
                categories = [order_categories(row.order) for row in loaded]
            return len(captured), categories

        one_count, one_categories = listed(invoices[:1])
        two_count, two_categories = listed(invoices)
        self.assertEqual(one_count, two_count)
        self.assertEqual(one_categories, [["license_fee", "membership_fee"]])
        self.assertEqual(two_categories[1], ["license_fee", "membership_fee"])

    def test_a_bank_line_matches_legacy_and_prefixed_invoice_numbers(self):
        booked = date(2026, 12, 11)
        earlier = date(2026, 12, 9)
        for number in (
            "INV-2026-0001",
            "INV-AB12CD34EF56",
            "INV-LTF-2026-001",
            "INV-C01-2026-001",
            "INV-C11-2026-001",
            "INV-C11-2026-1000",
        ):
            line = SimpleNamespace(
                booked_on=booked,
                description=f"Transfer {number}",
                reference="",
                counterparty="",
            )
            matched = _score(line, earlier, "", number)
            missed = _score(line, earlier, "", "INV-OTHER")
            self.assertGreater(matched, missed, number)
