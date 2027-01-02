"""Yearly invoice and credit-note numbers. Fake club Example Dojang, no real people."""

from datetime import date, datetime, timedelta
from decimal import Decimal
from threading import Barrier, Thread

from django.db import connection, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from clubmgmt.models import Committee, CommitteeMandate
from clubs.models import Club
from licenses.document_numbers import _YEARLY_NUMBER, is_unissued_draft
from licenses.models import CreditNote, DocumentNumberSequence, Invoice, Order
from members.models import Member
from modules.codes import build_payload, sign_payload
from modules.entitlements import install_id_str, redeem_product_code, set_club_assignment
from modules.registry import CLUB_MANAGEMENT_MODULE_ID

ISSUED_ON = timezone.make_aware(datetime(2026, 12, 8, 12, 0))


def _invoice_year():
    """Invoice numbers use the Luxembourg year of issued_at."""
    return timezone.localtime(ISSUED_ON).year


def _order_year():
    """Order numbers use the current Luxembourg year."""
    return timezone.localdate().year


def _order(club, ledger):
    return Order.objects.create(
        club=club,
        ledger=ledger,
        status=Order.Status.PENDING,
        currency="EUR",
        subtotal=Decimal("120.00"),
        tax_total=Decimal("0.00"),
        total=Decimal("120.00"),
    )


def _invoice(club, ledger, *, status=Invoice.Status.ISSUED, issued_at=ISSUED_ON, number=""):
    order = _order(club, ledger)
    return Invoice.objects.create(
        order=order,
        club=club,
        status=status,
        currency="EUR",
        subtotal=Decimal("120.00"),
        tax_total=Decimal("0.00"),
        total=Decimal("120.00"),
        issued_at=issued_at,
        invoice_number=number,
    )


class YearlyNumberTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="numbers-owner", password="pass12345", role=User.Roles.LTF_ADMIN
        )
        self.club = Club.objects.create(name="Example Dojang", created_by=self.owner)
        self.other = Club.objects.create(name="Other Dojang", created_by=self.owner)

    def test_new_invoices_are_yearly_and_old_tokens_stay(self):
        kept = _invoice(
            self.club,
            Order.Ledger.CLUB,
            number="INV-AB12CD34EF56",
        )
        kept.save()
        kept.refresh_from_db()
        self.assertEqual(kept.invoice_number, "INV-AB12CD34EF56")

        first = _invoice(self.club, Order.Ledger.CLUB)
        second = _invoice(self.club, Order.Ledger.CLUB)
        invoice_year = _invoice_year()
        self.assertEqual(first.invoice_number, f"INV-{self.club.code}-{invoice_year}-001")
        self.assertEqual(second.invoice_number, f"INV-{self.club.code}-{invoice_year}-002")
        self.assertEqual(first.order.order_number, f"ORD-{self.club.code}-{_order_year()}-002")

    def test_each_issuer_has_its_own_sequence(self):
        club_invoice = _invoice(self.club, Order.Ledger.CLUB)
        other_invoice = _invoice(self.other, Order.Ledger.CLUB)
        federation = _invoice(self.club, Order.Ledger.FEDERATION)
        invoice_year = _invoice_year()
        self.assertEqual(club_invoice.invoice_number, f"INV-{self.club.code}-{invoice_year}-001")
        self.assertEqual(other_invoice.invoice_number, f"INV-{self.other.code}-{invoice_year}-001")
        self.assertEqual(federation.invoice_number, f"INV-LTF-{invoice_year}-001")

    def test_a_draft_takes_no_number_and_deleting_it_leaves_no_gap(self):
        draft = _invoice(self.club, Order.Ledger.CLUB, status=Invoice.Status.DRAFT, issued_at=None)
        self.assertEqual(draft.invoice_number, "")
        draft.delete()
        issued = _invoice(self.club, Order.Ledger.CLUB)
        self.assertEqual(issued.invoice_number, f"INV-{self.club.code}-{_invoice_year()}-001")

    def test_a_rolled_back_issue_does_not_consume_a_number(self):
        with self.assertRaises(RuntimeError):
            with transaction.atomic():
                _invoice(self.club, Order.Ledger.CLUB)
                raise RuntimeError("rollback")
        issued = _invoice(self.club, Order.Ledger.CLUB)
        invoice_year = _invoice_year()
        self.assertEqual(issued.invoice_number, f"INV-{self.club.code}-{invoice_year}-001")
        self.assertFalse(
            Invoice.objects.filter(invoice_number=f"INV-{self.club.code}-{invoice_year}-002").exists()
        )

    def test_credit_notes_use_their_own_yearly_sequence(self):
        invoice = _invoice(self.club, Order.Ledger.CLUB)
        kept = CreditNote.objects.create(
            invoice=invoice,
            amount=Decimal("1.00"),
            reason="Already on file",
            credit_number="CN-AB12CD34EF56",
        )
        self.assertEqual(kept.credit_number, "CN-AB12CD34EF56")
        first = CreditNote.objects.create(invoice=invoice, amount=Decimal("10.00"), reason="Family left")
        second = CreditNote.objects.create(invoice=invoice, amount=Decimal("5.00"), reason="Partial")
        year = timezone.localdate().year
        self.assertEqual(first.credit_number, f"CN-{self.club.code}-{year}-001")
        self.assertEqual(second.credit_number, f"CN-{self.club.code}-{year}-002")
        federation = _invoice(self.club, Order.Ledger.FEDERATION)
        federation_note = CreditNote.objects.create(
            invoice=federation, amount=Decimal("1.00"), reason="Federation waiver"
        )
        self.assertEqual(federation_note.credit_number, f"CN-LTF-{year}-001")

    def test_the_next_number_continues_the_stored_counter(self):
        invoice_year = _invoice_year()
        DocumentNumberSequence.objects.create(
            kind=DocumentNumberSequence.Kind.INVOICE,
            year=invoice_year,
            club=self.club,
            last_value=7,
        )
        kept = _invoice(self.club, Order.Ledger.CLUB, number="INV-2026-0004")
        self.assertEqual(kept.invoice_number, "INV-2026-0004")
        issued = _invoice(self.club, Order.Ledger.CLUB)
        self.assertEqual(issued.invoice_number, f"INV-{self.club.code}-{invoice_year}-008")
        self.assertEqual(issued.order.order_number, f"ORD-{self.club.code}-{_order_year()}-002")

    def test_yearly_drafts_keep_legacy_and_prefixed_numbers(self):
        self.assertIsNotNone(_YEARLY_NUMBER.match("INV-2026-0001"))
        self.assertIsNotNone(_YEARLY_NUMBER.match("CN-2026-0001"))
        self.assertIsNotNone(_YEARLY_NUMBER.match("INV-LTF-2026-001"))
        self.assertIsNotNone(_YEARLY_NUMBER.match("INV-C01-2026-001"))
        self.assertIsNotNone(_YEARLY_NUMBER.match("CN-C11-2026-1000"))
        self.assertIsNone(_YEARLY_NUMBER.match("INV-AB12CD34EF56"))
        draft = _invoice(self.club, Order.Ledger.CLUB, status=Invoice.Status.DRAFT, issued_at=None)
        draft.invoice_number = f"INV-{self.club.code}-2026-001"
        draft.save(update_fields=["invoice_number"])
        self.assertFalse(is_unissued_draft(draft))
        draft.invoice_number = "INV-2026-0001"
        draft.save(update_fields=["invoice_number"])
        self.assertFalse(is_unissued_draft(draft))
        draft.invoice_number = "INV-AB12CD34EF56"
        draft.save(update_fields=["invoice_number"])
        self.assertTrue(is_unissued_draft(draft))


class YearlyNumberConcurrencyTests(TransactionTestCase):
    def test_parallel_issues_get_distinct_numbers(self):
        owner = User.objects.create_user(
            username="numbers-race", password="pass12345", role=User.Roles.LTF_ADMIN
        )
        club = Club.objects.create(name="Example Dojang", created_by=owner)
        barrier = Barrier(2)
        numbers = []
        errors = []

        def issue_one():
            try:
                barrier.wait(timeout=10)
                _invoice(club, Order.Ledger.CLUB)
            except Exception as exc:  # pragma: no cover - asserted below
                errors.append(exc)
            finally:
                connection.close()

        workers = [Thread(target=issue_one) for _ in range(2)]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(timeout=20)
        self.assertEqual(errors, [])
        numbers = list(
            Invoice.objects.filter(club=club, order__ledger=Order.Ledger.CLUB).values_list(
                "invoice_number", flat=True
            )
        )
        code = club.code
        invoice_year = _invoice_year()
        self.assertEqual(
            sorted(numbers),
            [f"INV-{code}-{invoice_year}-001", f"INV-{code}-{invoice_year}-002"],
        )


@override_settings(DEBUG=True, MODULE_CODE_PUBLIC_KEY="", MODULE_CODE_PRIVATE_KEY="")
class DraftDeleteTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(
            username="draft-owner", password="pass12345", role=User.Roles.LTF_ADMIN
        )
        self.finance = User.objects.create_user(
            username="draft-finance", password="pass12345", role=User.Roles.LTF_FINANCE
        )
        self.club_admin = User.objects.create_user(
            username="draft-admin", password="pass12345", role=User.Roles.CLUB_ADMIN
        )
        self.club = Club.objects.create(name="Example Dojang", created_by=self.owner)
        self.club.admins.add(self.club_admin)
        today = date.today()
        self.member = Member.objects.create(
            club=self.club,
            user=self.club_admin,
            first_name="Lea",
            last_name="Keller",
            date_of_birth=date(today.year - 30, today.month, min(today.day, 28)),
        )
        token = sign_payload(
            build_payload(module_ids=[CLUB_MANAGEMENT_MODULE_ID], install_id=install_id_str())
        )
        redeem_product_code(token)
        set_club_assignment(
            club=self.club, module_id=CLUB_MANAGEMENT_MODULE_ID, enabled=True, user=self.owner
        )

    def _mandate(self, role):
        committee = Committee.objects.create(club=self.club, scope=Committee.Scope.CLUB, name="Board")
        CommitteeMandate.objects.create(
            committee=committee,
            role=role,
            member=self.member,
            started_on=date.today() - timedelta(days=10),
        )

    def test_only_the_named_desks_can_delete_a_draft(self):
        club_draft = _invoice(self.club, Order.Ledger.CLUB, status=Invoice.Status.DRAFT, issued_at=None)
        issued = _invoice(self.club, Order.Ledger.CLUB)
        self.client.force_authenticate(self.club_admin)
        refused = self.client.delete(f"/api/club-invoices/{club_draft.id}/")
        self.assertEqual(refused.status_code, 403)
        self.assertTrue(Invoice.objects.filter(pk=club_draft.id).exists())

        self._mandate(CommitteeMandate.Role.COMMITTEE_MEMBER)
        still_refused = self.client.delete(f"/api/club-invoices/{club_draft.id}/")
        self.assertEqual(still_refused.status_code, 403)

        CommitteeMandate.objects.all().delete()
        self._mandate(CommitteeMandate.Role.TREASURER)
        issued_delete = self.client.delete(f"/api/club-invoices/{issued.id}/")
        self.assertEqual(issued_delete.status_code, 400, getattr(issued_delete, "data", None))
        self.assertEqual(issued_delete.data["detail"], "invoice_not_draft")
        issued.refresh_from_db()
        invoice_year = _invoice_year()
        self.assertEqual(issued.invoice_number, f"INV-{self.club.code}-{invoice_year}-001")

        self.client.force_authenticate(self.finance)
        finance_on_club = self.client.delete(f"/api/club-invoices/{club_draft.id}/")
        self.assertEqual(finance_on_club.status_code, 403)

        self.client.force_authenticate(self.club_admin)
        deleted = self.client.delete(f"/api/club-invoices/{club_draft.id}/")
        self.assertEqual(deleted.status_code, 204)
        self.assertFalse(Invoice.objects.filter(pk=club_draft.id).exists())
        nxt = _invoice(self.club, Order.Ledger.CLUB)
        self.assertEqual(nxt.invoice_number, f"INV-{self.club.code}-{invoice_year}-002")

        federation_draft = _invoice(
            self.club, Order.Ledger.FEDERATION, status=Invoice.Status.DRAFT, issued_at=None
        )
        self.client.force_authenticate(self.club_admin)
        club_on_federation = self.client.delete(f"/api/invoices/{federation_draft.id}/")
        self.assertEqual(club_on_federation.status_code, 403)
        self.client.force_authenticate(self.finance)
        removed = self.client.delete(f"/api/invoices/{federation_draft.id}/")
        self.assertEqual(removed.status_code, 204)
        self.assertFalse(Invoice.objects.filter(pk=federation_draft.id).exists())
