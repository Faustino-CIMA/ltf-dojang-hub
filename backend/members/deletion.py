"""Decide whether a member can be deleted, then delete the row.

An open invoice, an active licence, a pending transfer, or a print line still in progress blocks the delete.
Closed invoices stay, with the member link cleared and the bill-to snapshot kept.
"""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.db.models.deletion import ProtectedError

from licenses.models import CreditNote, Invoice, License, OrderItem, Payment, PrintJob, PrintJobItem, Refund
from members.models import GradePromotionHistory, Member, MemberTransfer

class MemberDeleteBlocked(Exception):
    def __init__(self, blocks: dict[str, int]):
        self.blocks = blocks
        super().__init__("member_delete_blocked")


def _money(value) -> str:
    return f"{Decimal(value).quantize(Decimal('0.01'))}"


def invoice_blocks_member_delete(invoice: Invoice) -> bool:
    """Open means draft or issued, still unpaid or partly paid, and not covered by credit notes."""
    if invoice.status not in {Invoice.Status.DRAFT, Invoice.Status.ISSUED}:
        return False
    return invoice.outstanding() > 0


def member_delete_blocks(member: Member) -> dict[str, int]:
    open_invoices = [
        invoice
        for invoice in Invoice.objects.filter(member=member).select_related("order")
        if invoice_blocks_member_delete(invoice)
    ]
    invoice_ids = [invoice.id for invoice in open_invoices]
    order_ids = list({invoice.order_id for invoice in open_invoices})
    if invoice_ids:
        payments = Payment.objects.filter(Q(invoice_id__in=invoice_ids) | Q(order_id__in=order_ids)).distinct().count()
        credit_notes = CreditNote.objects.filter(invoice_id__in=invoice_ids).count()
        refunds = Refund.objects.filter(invoice_id__in=invoice_ids).count()
    else:
        payments = 0
        credit_notes = 0
        refunds = 0
    pending_transfers = MemberTransfer.objects.filter(
        member=member, status=MemberTransfer.Status.PENDING
    ).select_related("from_club", "to_club")
    print_lines = PrintJobItem.objects.filter(
        member=member,
        status=PrintJobItem.Status.PENDING,
        print_job__status__in=[
            PrintJob.Status.DRAFT,
            PrintJob.Status.QUEUED,
            PrintJob.Status.RUNNING,
        ],
    ).select_related("print_job")
    return {
        "licenses": License.objects.filter(member=member, status=License.Status.ACTIVE).count(),
        "invoices": len(open_invoices),
        "open_invoices": [
            {
                "id": invoice.id,
                "number": invoice.invoice_number or "",
                "outstanding": _money(invoice.outstanding()),
                "currency": invoice.currency or "EUR",
            }
            for invoice in open_invoices
        ],
        "orders": len(order_ids),
        "payments": payments,
        "credit_notes": credit_notes,
        "refunds": refunds,
        "transfers": pending_transfers.count(),
        "pending_transfers": [
            {"id": transfer.id, "from_club": transfer.from_club.name, "to_club": transfer.to_club.name}
            for transfer in pending_transfers
        ],
        "print_jobs": print_lines.count(),
        "print_lines": [
            {"id": line.id, "job_number": line.print_job.job_number}
            for line in print_lines
        ],
        "grade_history": GradePromotionHistory.objects.filter(member=member).count(),
        "order_lines": [],
    }


def _blocked(blocks: dict[str, int]) -> bool:
    return any(blocks[key] for key in ("licenses", "invoices", "transfers", "print_jobs"))


def _order_lines(member: Member) -> list[dict]:
    """Order lines that protect a licence, so a refused delete can name them."""
    return [
        {
            "id": item.id,
            "order_number": item.order.order_number,
            "description": item.description,
        }
        for item in OrderItem.objects.filter(license__member=member).select_related("order")
    ]


def _blocked_payload(member: Member, *, include_order_lines: bool) -> dict:
    blocks = member_delete_blocks(member)
    if include_order_lines:
        blocks["order_lines"] = _order_lines(member)
    return blocks


def delete_member_if_allowed(member: Member) -> None:
    """Delete the member, or raise MemberDeleteBlocked. Grade rows go with the member."""
    blocks = _blocked_payload(member, include_order_lines=False)
    if _blocked(blocks):
        raise MemberDeleteBlocked(blocks)
    try:
        _delete_member_row(member)
    except ProtectedError as exc:
        raise MemberDeleteBlocked(_blocked_payload(member, include_order_lines=True)) from exc
    except ValidationError:
        try:
            _delete_member_row(member)
        except ProtectedError as exc:
            raise MemberDeleteBlocked(_blocked_payload(member, include_order_lines=True)) from exc
        except (ValidationError, ProtectedError) as exc:
            raise MemberDeleteBlocked(_blocked_payload(member, include_order_lines=False)) from exc


_PROFILE_FILES = (
    "profile_picture_original",
    "profile_picture_processed",
    "profile_picture_thumbnail",
    "profile_picture_pending_processed",
    "profile_picture_pending_thumbnail",
)


def _file_name(field) -> str:
    name = getattr(field, "name", "") if field else ""
    return str(name or "")


def _remember(names: list[str], field) -> None:
    name = _file_name(field)
    if name:
        names.append(name)


def _delete_storage_names(names: tuple[str, ...]) -> None:
    from django.core.files.storage import default_storage

    for name in names:
        if name:
            default_storage.delete(name)


_APPLICANT_FILES = ("medico_file", "pdf_file")
_SUBMISSION_FILES = ("medico_file", "signature_file", "photo_file", "pdf_file")


def _remember_many(names: list[str], row, fields: tuple[str, ...]) -> None:
    for field_name in fields:
        _remember(names, getattr(row, field_name, None))


def _other_member_remains(submission_id: int, member_id: int) -> bool:
    """True when another applicant on this form still points at a living member."""
    from clubmgmt.onboarding_models import OnboardingApplicant

    return (
        OnboardingApplicant.objects.filter(submission_id=submission_id, member__isnull=False)
        .exclude(member_id=member_id)
        .exists()
    )


def _clear_kept_ssn(submission_id: int, key: str) -> None:
    """A shared form stays. The deleted member's number on that form does not."""
    from clubmgmt.onboarding_models import OnboardingSubmission

    if not key:
        return
    OnboardingSubmission.objects.filter(pk=submission_id, ssn_key=key).update(
        ssn_key="", social_security_number=""
    )


def _delete_closed_enrolments(member: Member) -> list[str]:
    """Delete this member's closed enrolments, in any club, and their files.

    A form that still has another member keeps that form and its shared PDF,
    signature, photo, and médico file. The deleted member's own row and files
    go, and any copy of their number left on the kept form is cleared.
    A pending application is left as it is.
    """
    from django.db.models import Q

    from clubmgmt.models import MemberRecord
    from clubmgmt.onboarding_models import OnboardingApplicant, OnboardingSubmission

    record = MemberRecord.objects.filter(member=member).only("ssn_key").first()
    key = record.ssn_key if record is not None else ""
    linked = Q(member=member)
    matched = Q(ssn_key=key) if key else Q(pk__in=[])
    applicants = list(
        OnboardingApplicant.objects.filter(linked | matched)
        .exclude(submission__status=OnboardingSubmission.Status.PENDING)
        .select_related("submission")
    )
    by_submission: dict[int, list] = {}
    for applicant in applicants:
        by_submission.setdefault(applicant.submission_id, []).append(applicant)
    extra_ids = []
    if key:
        extra_ids = list(
            OnboardingSubmission.objects.filter(ssn_key=key)
            .exclude(status=OnboardingSubmission.Status.PENDING)
            .exclude(pk__in=by_submission)
            .values_list("pk", flat=True)
        )
    names: list[str] = []
    for submission_id, rows in by_submission.items():
        submission = rows[0].submission
        for applicant in rows:
            _remember_many(names, applicant, _APPLICANT_FILES)
        if _other_member_remains(submission_id, member.pk):
            OnboardingApplicant.objects.filter(pk__in=[row.pk for row in rows]).delete()
            _clear_kept_ssn(submission_id, key)
            continue
        _remember_many(names, submission, _SUBMISSION_FILES)
        for applicant in submission.applicants.exclude(pk__in=[row.pk for row in rows]):
            _remember_many(names, applicant, _APPLICANT_FILES)
        submission.delete()
    for submission in OnboardingSubmission.objects.filter(pk__in=extra_ids):
        if _other_member_remains(submission.pk, member.pk):
            _clear_kept_ssn(submission.pk, key)
            continue
        _remember_many(names, submission, _SUBMISSION_FILES)
        for applicant in submission.applicants.all():
            _remember_many(names, applicant, _APPLICANT_FILES)
        submission.delete()
    return names


def _clear_pending_enrolment_files(member: Member) -> list[str]:
    """A form still being filled keeps its PDF. Loose photos and médico files do not."""
    from clubmgmt.onboarding_models import OnboardingApplicant, OnboardingSubmission

    names: list[str] = []
    applicants = list(
        OnboardingApplicant.objects.filter(
            member=member, submission__status=OnboardingSubmission.Status.PENDING
        ).select_related("submission")
    )
    submission_ids = {row.submission_id for row in applicants}
    shared = set(
        OnboardingApplicant.objects.filter(submission_id__in=submission_ids, member__isnull=False)
        .exclude(member=member)
        .values_list("submission_id", flat=True)
    )
    for applicant in applicants:
        _remember(names, applicant.medico_file)
    if applicants:
        OnboardingApplicant.objects.filter(pk__in=[row.pk for row in applicants]).update(medico_file="")
    solo_ids = [submission_id for submission_id in submission_ids if submission_id not in shared]
    for submission in OnboardingSubmission.objects.filter(pk__in=solo_ids):
        _remember(names, submission.medico_file)
        _remember(names, submission.photo_file)
    if solo_ids:
        OnboardingSubmission.objects.filter(pk__in=solo_ids).update(medico_file="", photo_file="")
    return names


def _collect_member_files(member: Member) -> list[str]:
    """Names to drop from storage after commit."""
    names: list[str] = []
    for field_name in _PROFILE_FILES:
        _remember(names, getattr(member, field_name, None))
    names.extend(_delete_closed_enrolments(member))
    names.extend(_clear_pending_enrolment_files(member))
    return names


def _remove_empty_households(club_id: int | None, member_id: int, family_ids: list[int]) -> None:
    from clubmgmt.models import Family, MembershipYearConfirmation

    if not family_ids:
        if club_id:
            MembershipYearConfirmation.objects.filter(
                club_id=club_id, household_key=f"member-{member_id}"
            ).delete()
        return
    for family in Family.objects.filter(pk__in=family_ids):
        if family.memberships.exists():
            continue
        MembershipYearConfirmation.objects.filter(
            club_id=family.club_id, household_key=f"family-{family.pk}"
        ).delete()
        family.delete()


def _person_still_needed(person) -> bool:
    from clubmgmt.models import Family

    if person.member_links.exists():
        return True
    if Family.objects.filter(bill_to_person=person, memberships__isnull=False).exists():
        return True
    if person.committee_mandates.exists():
        return True
    if person.user_id or person.converted_member_id:
        return True
    return False


def _remove_orphan_contacts(person_ids: list[int]) -> None:
    from clubmgmt.models import Person

    for person in Person.objects.filter(pk__in=person_ids):
        if _person_still_needed(person):
            continue
        person.delete()


def _delete_member_row(member: Member) -> None:
    from clubmgmt.models import FamilyMember, MemberContact

    with transaction.atomic():
        person_ids = list(
            MemberContact.objects.filter(member=member).values_list("person_id", flat=True).distinct()
        )
        family_ids = list(FamilyMember.objects.filter(member=member).values_list("family_id", flat=True).distinct())
        member_id = member.pk
        club_id = member.club_id
        storage_names = _collect_member_files(member)
        # QuerySet.delete bypasses the append-only GradePromotionHistory.delete guard.
        GradePromotionHistory.objects.filter(member=member).delete()
        member.delete()
        _remove_empty_households(club_id, member_id, family_ids)
        _remove_orphan_contacts(person_ids)
        transaction.on_commit(lambda names=tuple(storage_names): _delete_storage_names(names))
