"""Decide whether a member can be deleted, then delete the row.

An open invoice, an active licence, a pending transfer, or a print line still in progress blocks the delete.
Closed invoices stay, with the member link cleared and the bill-to snapshot kept.
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.db.models.deletion import ProtectedError

from licenses.models import CreditNote, Invoice, License, Payment, PrintJob, PrintJobItem, Refund
from members.models import GradePromotionHistory, Member, MemberTransfer

class MemberDeleteBlocked(Exception):
    def __init__(self, blocks: dict[str, int]):
        self.blocks = blocks
        super().__init__("member_delete_blocked")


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
    return {
        "licenses": License.objects.filter(member=member, status=License.Status.ACTIVE).count(),
        "invoices": len(open_invoices),
        "orders": len(order_ids),
        "payments": payments,
        "credit_notes": credit_notes,
        "refunds": refunds,
        "transfers": MemberTransfer.objects.filter(
            member=member, status=MemberTransfer.Status.PENDING
        ).count(),
        "print_jobs": PrintJobItem.objects.filter(
            member=member,
            status=PrintJobItem.Status.PENDING,
            print_job__status__in=[
                PrintJob.Status.DRAFT,
                PrintJob.Status.QUEUED,
                PrintJob.Status.RUNNING,
            ],
        ).count(),
        "grade_history": GradePromotionHistory.objects.filter(member=member).count(),
    }


def _blocked(blocks: dict[str, int]) -> bool:
    return any(blocks[key] for key in ("licenses", "invoices", "transfers", "print_jobs"))


def delete_member_if_allowed(member: Member) -> None:
    """Delete the member, or raise MemberDeleteBlocked. Grade rows go with the member."""
    blocks = member_delete_blocks(member)
    if _blocked(blocks):
        raise MemberDeleteBlocked(blocks)
    try:
        _delete_member_row(member)
    except ValidationError:
        try:
            _delete_member_row(member)
        except (ValidationError, ProtectedError) as exc:
            raise MemberDeleteBlocked(member_delete_blocks(member)) from exc
    except ProtectedError as exc:
        raise MemberDeleteBlocked(member_delete_blocks(member)) from exc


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


def _release_enrolment_ssn(member: Member) -> None:
    """Drop this member's social security key on every closed enrolment.

    Any club, whether or not the row was linked to this member. A pending
    application is left alone. The signed PDF, the status, the decision date,
    and the audit stay. The unique index ignores an empty key.
    """
    from clubmgmt.models import MemberRecord
    from clubmgmt.onboarding_models import OnboardingApplicant, OnboardingSubmission

    record = MemberRecord.objects.filter(member=member).only("ssn_key").first()
    key = record.ssn_key if record is not None else ""
    if not key:
        return
    OnboardingApplicant.objects.filter(ssn_key=key).exclude(
        submission__status=OnboardingSubmission.Status.PENDING
    ).update(ssn_key="", social_security_number="")
    OnboardingSubmission.objects.filter(ssn_key=key).exclude(
        status=OnboardingSubmission.Status.PENDING
    ).update(ssn_key="", social_security_number="")


def _collect_member_files(member: Member) -> list[str]:
    """Names to drop from storage after commit. The signed PDF stays."""
    from clubmgmt.onboarding_models import OnboardingApplicant, OnboardingSubmission

    names: list[str] = []
    for field_name in _PROFILE_FILES:
        _remember(names, getattr(member, field_name, None))

    applicants = list(OnboardingApplicant.objects.filter(member=member).select_related("submission"))
    submission_ids = {row.submission_id for row in applicants}
    shared_submissions = set(
        OnboardingApplicant.objects.filter(submission_id__in=submission_ids, member__isnull=False)
        .exclude(member=member)
        .values_list("submission_id", flat=True)
    )
    for applicant in applicants:
        _remember(names, applicant.medico_file)
    if applicants:
        OnboardingApplicant.objects.filter(pk__in=[row.pk for row in applicants]).update(medico_file="")
    solo_ids = [submission_id for submission_id in submission_ids if submission_id not in shared_submissions]
    for submission in OnboardingSubmission.objects.filter(pk__in=solo_ids):
        _remember(names, submission.medico_file)
        _remember(names, submission.photo_file)
    if solo_ids:
        OnboardingSubmission.objects.filter(pk__in=solo_ids).update(medico_file="", photo_file="")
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
        _release_enrolment_ssn(member)
        storage_names = _collect_member_files(member)
        # QuerySet.delete bypasses the append-only GradePromotionHistory.delete guard.
        GradePromotionHistory.objects.filter(member=member).delete()
        member.delete()
        _remove_empty_households(club_id, member_id, family_ids)
        _remove_orphan_contacts(person_ids)
        transaction.on_commit(lambda names=tuple(storage_names): _delete_storage_names(names))
