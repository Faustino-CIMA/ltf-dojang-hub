"""Approve a join application and create the club member."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from members.models import Member
from members.ssn_identity import member_ssn_taken
from members.ssn_mask import MASKED_SOCIAL_SECURITY_NUMBER

from .billing import _line_payload, _pdf_name, create_membership_invoice, describe_bill_to, rebate_rule_for_rank
from .enrolment_pdf import EnrolmentPdfError
from .guardians import ordered_memberships
from .models import (
    Family,
    FamilyMember,
    FamilyRebateRule,
    MemberAddress,
    MemberContact,
    MemberPhone,
    MemberRecord,
    MembershipFee,
    Person,
    PersonEmail,
    PersonPhone,
)
from .onboarding_models import OnboardingApplicant, OnboardingSubmission

from .billing_reminder import ask_for_fee, fee_rows, open_reminder
from .publication import publication_social_allowed


def is_child_submission(submission: OnboardingSubmission) -> bool:
    application = submission.application if isinstance(submission.application, dict) else {}
    return application.get("kind") == "child"


def proposed_family_name(guardian: dict) -> str:
    name = str(guardian.get("last_name") or "").strip()
    if not name:
        name = "Family"
    return name[:150]


def child_pending_row(submission: OnboardingSubmission) -> dict:
    application = submission.application if isinstance(submission.application, dict) else {}
    guardian = application.get("guardian") if isinstance(application.get("guardian"), dict) else {}
    children = application.get("children") if isinstance(application.get("children"), list) else []
    email = str(application.get("email") or guardian.get("email") or "").strip()
    filed = submission.filed_at
    enrolled = timezone.localtime(filed).date().isoformat() if filed else ""
    suggested = _families_for_email(submission.club, email).values_list("id", flat=True).first()
    return {
        "id": submission.id,
        "kind": "child",
        "last_name": str(guardian.get("last_name") or "").strip(),
        "first_name": str(guardian.get("first_name") or "").strip(),
        "enrolled": enrolled,
        "also_joining": bool(guardian.get("also_joining")),
        "children": [
            {
                "last_name": str(child.get("last_name") or "").strip(),
                "first_name": str(child.get("first_name") or "").strip(),
                "date_of_birth": str(child.get("date_of_birth") or "")[:10],
                "social_security_number": MASKED_SOCIAL_SECURITY_NUMBER,
            }
            for child in children
            if isinstance(child, dict)
        ],
        "proposed_family_name": proposed_family_name(guardian),
        "suggested_family_id": suggested,
        "families": [
            {"id": family.id, "name": family.name}
            for family in Family.objects.filter(club=submission.club).order_by("name", "id")
        ],
        "fees": fee_rows(submission.club),
        "ask_fee": ask_for_fee(submission.club),
    }


def _family_choice(family_id, family_name):
    if family_id in (None, ""):
        chosen_id = None
    else:
        try:
            chosen_id = int(family_id)
        except (TypeError, ValueError) as exc:
            raise EnrolmentPdfError("family_invalid") from exc
    if chosen_id is not None and family_name is not None:
        raise EnrolmentPdfError("family_invalid")
    if family_name is None:
        return chosen_id, None
    name = str(family_name).strip()
    if not name:
        raise EnrolmentPdfError("family_name_required")
    if len(name) > 150:
        raise EnrolmentPdfError("family_name_invalid")
    return chosen_id, name


def approve_child_enrolment(
    submission: OnboardingSubmission,
    *,
    fee_id,
    family_id=None,
    family_name=None,
    actor=None,
    decide_later=False,
    reminder_date=None,
) -> OnboardingSubmission:
    from licenses.fields import MissingFernetKey, _get_fernets

    if not _get_fernets():
        raise MissingFernetKey()
    if submission.status != OnboardingSubmission.Status.PENDING:
        raise EnrolmentPdfError("not_pending")
    if not is_child_submission(submission):
        raise EnrolmentPdfError("not_adult")
    chosen_id, chosen_name = _family_choice(family_id, family_name)
    from .billing_reminder import read_fee_choice

    fee, later, due = read_fee_choice(
        submission.club,
        {"fee_id": fee_id, "decide_later": decide_later, "reminder_date": reminder_date},
    )
    family_label = ""
    family_created = False
    with transaction.atomic():
        locked = OnboardingSubmission.objects.select_for_update().get(pk=submission.pk)
        if locked.status != OnboardingSubmission.Status.PENDING:
            raise EnrolmentPdfError("not_pending")
        _approve_locked(
            locked,
            fee=fee,
            family_id=chosen_id,
            family_name=chosen_name,
            actor=actor,
            reminder_due=due if later else None,
        )
        family_label = locked.approved_family_name
        family_created = locked.approved_family_created
        pdfs = list(getattr(locked, "_enrolment_pdfs", []))
        emailed = str((locked.application or {}).get("email") or "")
    submission.refresh_from_db()
    submission.approved_family_name = family_label
    submission.approved_family_created = family_created
    _email_child_pdfs(emailed, pdfs, submission)
    return submission


def _approve_locked(submission: OnboardingSubmission, *, fee, family_id, family_name, actor, reminder_due=None) -> None:
    application = submission.application if isinstance(submission.application, dict) else {}
    guardian = application.get("guardian") if isinstance(application.get("guardian"), dict) else {}
    children = [row for row in application.get("children") or [] if isinstance(row, dict)]
    child_rows = list(submission.applicants.filter(role=OnboardingApplicant.Role.CHILD).order_by("position", "id"))
    if not children or len(child_rows) != len(children):
        raise EnrolmentPdfError("child_invalid")
    joining = submission.applicants.filter(role=OnboardingApplicant.Role.GUARDIAN).first()
    if bool(guardian.get("also_joining")) != (joining is not None):
        raise EnrolmentPdfError("child_invalid")
    club = submission.club
    email = str(application.get("email") or "").strip()
    address = application.get("address") if isinstance(application.get("address"), dict) else {}
    contacts = application.get("emergency_contacts") if isinstance(application.get("emergency_contacts"), list) else []
    _refuse_taken(child_rows)
    if joining is not None:
        _refuse_taken([joining])
    language = str(application.get("communication_language") or "")
    child_members = [
        _create_member(club, child, applicant, email, address, language)
        for child, applicant in zip(children, child_rows, strict=True)
    ]
    guardian_member = None
    if joining is not None:
        guardian_member = _create_member(club, guardian, joining, email, address, language)
    mobile = str(guardian.get("mobile") or "").strip()
    if mobile:
        for member in [*child_members, *([guardian_member] if guardian_member is not None else [])]:
            if not member.club_phones.exists():
                MemberPhone.objects.create(member=member, number=mobile, label="mobile")
    person = _guardian_person(club, guardian, email, guardian_member)
    emergency = [_emergency_person(club, row) for row in contacts if isinstance(row, dict)]
    family, created = _family(club, guardian, person, guardian_member, family_id, family_name)
    submission.approved_family_name = family.name
    submission.approved_family_created = created
    for index, member in enumerate(child_members):
        FamilyMember.objects.create(family=family, member=member, sort_order=index + 1)
        _link_contacts(member, person, str(guardian.get("relation") or "guardian"), emergency, primary_guardian=not emergency)
    if guardian_member is not None:
        FamilyMember.objects.create(family=family, member=guardian_member, sort_order=len(child_members) + 1)
        _link_contacts(guardian_member, person, str(guardian.get("relation") or "guardian"), emergency, primary_guardian=not emergency)
    billed = list(child_members)
    if guardian_member is not None:
        billed.append(guardian_member)
    if fee is not None:
        _invoice(club, fee, family, actor, billed)
    elif reminder_due is not None:
        open_reminder(club=club, due_on=reminder_due, family=family)
    pdfs = _store_pdfs(
        submission,
        [(child, applicant, member) for child, applicant, member in zip(children, child_rows, child_members, strict=True)]
        + ([(guardian, joining, guardian_member)] if joining is not None and guardian_member is not None else []),
    )
    submission.status = OnboardingSubmission.Status.APPROVED
    submission.decided_at = timezone.now()
    submission.save(update_fields=["status", "decided_at"])
    submission._enrolment_pdfs = [item for item in pdfs if item["role"] == OnboardingApplicant.Role.CHILD]


def _store_pdfs(submission, people) -> list[dict]:
    import hashlib

    from licenses.weasyprint_adapter import write_pdf

    from .enrolment_pdf import enrolment_pdf_html

    stored = []
    for details, applicant, member in people:
        html = enrolment_pdf_html(submission, details)
        first = write_pdf(html)
        if not first:
            raise EnrolmentPdfError("pdf_unavailable", 503)
        html = enrolment_pdf_html(submission, details, pdf_sha=hashlib.sha256(first).hexdigest())
        pdf = write_pdf(html)
        if not pdf:
            raise EnrolmentPdfError("pdf_unavailable", 503)
        applicant.member = member
        applicant.pdf_sha256 = hashlib.sha256(pdf).hexdigest()
        applicant.store_pdf(pdf, "enrolment.pdf")
        applicant.save()
        stored.append(
            {
                "role": applicant.role,
                "filename": f"{member.last_name}-{member.first_name}.pdf",
                "content": pdf,
            }
        )
    return stored


def _email_child_pdfs(email: str, pdfs: list[dict], submission: OnboardingSubmission) -> None:
    if not str(email or "").strip() or not pdfs:
        return
    from accounts.email_utils import send_resend_email

    copies = {
        "en": ("Your enrolment forms", "The signed enrolment forms are attached. The club keeps a copy."),
        "fr": ("Vos fiches d'adhésion", "Les fiches d'adhésion signées sont jointes. Le club en garde une copie."),
        "de": ("Ihre Aufnahmeformulare", "Die unterschriebenen Aufnahmeformulare sind beigefügt. Der Verein behält eine Kopie."),
        "lb": ("Är Opnamformulaire", "Déi ënnerschriwwen Opnamformulaire sinn dobäi. De Veräin behält eng Kopie."),
    }
    from accounts.email_layout import STACK_LANGUAGES, render_system_email

    sections = [
        {"language": code, "subject": copies[code][0], "paragraphs": [copies[code][1]]}
        for code in STACK_LANGUAGES
    ]
    html, text = render_system_email(
        language="lb",
        club=submission.club,
        subject=sections[0]["subject"],
        why="club",
        kind="enrolment",
        sections=sections,
    )
    send_resend_email(
        email,
        sections[0]["subject"],
        html,
        text,
        attachments=[
            {"filename": item["filename"], "content": item["content"], "mimetype": "application/pdf"}
            for item in pdfs
        ],
    )


def _refuse_taken(applicants) -> None:
    for applicant in applicants:
        if member_ssn_taken(applicant.ssn_country, applicant.social_security_number):
            raise EnrolmentPdfError("ssn_taken")
        from disciplinary.identity import ssn_key_under_open_sanction
        from members.ssn_identity import ssn_hmac

        if ssn_key_under_open_sanction(ssn_hmac(applicant.ssn_country, applicant.social_security_number)):
            raise EnrolmentPdfError("license_hold_active")


def _create_member(club, details: dict, applicant: OnboardingApplicant, email: str, address: dict, language: str = "") -> Member:
    from members.member_language import clean_language

    born = _born(details.get("date_of_birth"))
    member = Member.objects.create(
        club=club,
        first_name=str(details.get("first_name") or ""),
        last_name=str(details.get("last_name") or ""),
        date_of_birth=born,
        sex=str(details.get("sex") or ""),
        email=email,
        communication_language=clean_language(language),
        belt_rank="10th Kup",
        is_active=True,
    )
    ticks = details.get("publication") if isinstance(details.get("publication"), dict) else {}
    consent_at = parse_datetime(str(ticks.get("photo_consent_at") or "")) if ticks.get("photo_consent_at") else None
    if consent_at is not None and timezone.is_naive(consent_at):
        consent_at = timezone.make_aware(consent_at, timezone.get_current_timezone())
    record = MemberRecord(
        member=member,
        social_security_country=applicant.ssn_country,
        social_security_number=applicant.social_security_number,
        nationality_1=str(details.get("nationality") or ""),
        joined_at=timezone.localdate(),
        invoice_delivery=MemberRecord.InvoiceDelivery.HAND,
        publish_social=publication_social_allowed(ticks),
        publish_webpage=bool(ticks.get("publish_webpage")),
        publish_print=bool(ticks.get("publish_print")),
        photo_consent_at=consent_at,
        photo_consent_version=str(ticks.get("photo_consent_version") or "") if consent_at else "",
    )
    try:
        record.save()
    except Exception as exc:
        from django.core.exceptions import ValidationError

        from licenses.fields import MissingFernetKey
        from members.ssn_countries import SsnError
        from members.ssn_identity import SsnTaken

        if isinstance(exc, SsnTaken):
            raise EnrolmentPdfError("ssn_taken") from exc
        if isinstance(exc, MissingFernetKey):
            raise
        if isinstance(exc, (SsnError, ValidationError)):
            raise EnrolmentPdfError("ssn_invalid") from exc
        raise
    if any(address.get(key) for key in ("street", "house_number", "postal_code", "locality")):
        MemberAddress.objects.create(
            member=member,
            street=str(address.get("street") or ""),
            house_number=str(address.get("house_number") or ""),
            line2=str(address.get("line2") or ""),
            postal_code=str(address.get("postal_code") or ""),
            locality=str(address.get("locality") or ""),
            country=str(address.get("country") or "LU"),
            use_for_invoice=True,
        )
    return member


def create_approved_adult(submission: OnboardingSubmission) -> Member:
    """Create the member for an approved adult form.

    A child approval builds a household, a guardian, and a membership invoice.
    An adult form has none of those choices, so this adult is not placed in a family.
    Emergency contacts are people linked to the member, the same way a child's emergency list is.
    """
    application = submission.application if isinstance(submission.application, dict) else {}
    applicant = OnboardingApplicant(
        submission=submission,
        role=OnboardingApplicant.Role.ADULT,
        position=0,
        ssn_country=submission.ssn_country,
        social_security_number=submission.social_security_number,
        ssn_key=submission.ssn_key,
    )
    applicant.save()
    _refuse_taken([applicant])
    address = application.get("address") if isinstance(application.get("address"), dict) else {}
    member = _create_member(
        submission.club,
        application,
        applicant,
        str(application.get("email") or "").strip(),
        address,
        str(application.get("communication_language") or ""),
    )
    for phone in application.get("phones") or []:
        if not isinstance(phone, dict):
            continue
        number = str(phone.get("number") or "").strip()
        if not number:
            continue
        MemberPhone.objects.create(
            member=member,
            number=number,
            label=str(phone.get("label") or "")[:40],
        )
    contacts = application.get("emergency_contacts") if isinstance(application.get("emergency_contacts"), list) else []
    known = {choice for choice, _label in MemberContact.Relation.choices}
    for index, row in enumerate(contact for contact in contacts if isinstance(contact, dict)):
        person, relation = _emergency_person(submission.club, row)
        if relation not in known:
            relation = MemberContact.Relation.OTHER
        MemberContact.objects.create(
            member=member,
            person=person,
            relation=relation,
            is_emergency=True,
            is_primary=bool(row.get("is_primary")) if "is_primary" in row else index == 0,
        )
    applicant.member = member
    applicant.save(update_fields=["member"])
    return member


def _guardian_person(club, guardian: dict, email: str, member: Member | None) -> Person:
    person = Person(
        club=club,
        first_name=str(guardian.get("first_name") or ""),
        last_name=str(guardian.get("last_name") or ""),
        sex=str(guardian.get("sex") or Person.Sex.FEMALE),
    )
    if member is not None:
        person.converted_member = member
    person.save()
    if email:
        PersonEmail.objects.create(person=person, email=email, use_for_invoice=member is None)
    mobile = str(guardian.get("mobile") or "").strip()
    if mobile:
        PersonPhone.objects.create(person=person, number=mobile, label="mobile")
    return person


def _emergency_person(club, row: dict) -> tuple[Person, str]:
    person = Person.objects.create(
        club=club,
        first_name=str(row.get("first_name") or ""),
        last_name=str(row.get("last_name") or ""),
    )
    phone = str(row.get("phone") or "").strip()
    if phone:
        PersonPhone.objects.create(person=person, number=phone, label="mobile")
    return person, str(row.get("relation") or "other")


def _link_contacts(member, guardian: Person, relation: str, emergency: list[tuple[Person, str]], *, primary_guardian: bool) -> None:
    if relation not in {choice for choice, _label in MemberContact.Relation.choices}:
        relation = MemberContact.Relation.GUARDIAN
    MemberContact.objects.create(
        member=member,
        person=guardian,
        relation=relation,
        is_emergency=False,
        is_primary=primary_guardian,
    )
    for index, (person, contact_relation) in enumerate(emergency):
        if contact_relation not in {choice for choice, _label in MemberContact.Relation.choices}:
            contact_relation = MemberContact.Relation.OTHER
        MemberContact.objects.create(
            member=member,
            person=person,
            relation=contact_relation,
            is_emergency=True,
            is_primary=index == 0,
        )


def _family(club, guardian: dict, person: Person, guardian_member: Member | None, family_id, family_name) -> tuple[Family, bool]:
    if family_id:
        family = Family.objects.filter(pk=family_id, club=club).first()
        if family is None:
            raise EnrolmentPdfError("family_invalid")
        if guardian_member is None and family.bill_to_person_id is None:
            family.bill_to_person = person
            family.bill_to_delivery = MemberRecord.InvoiceDelivery.HAND
            family.save(update_fields=["bill_to_person", "bill_to_delivery"])
        elif guardian_member is not None and family.invoice_member_id is None and family.bill_to_person_id is None:
            family.invoice_member = guardian_member
            family.save(update_fields=["invoice_member"])
        return family, False
    return Family.objects.create(
        club=club,
        name=family_name if family_name is not None else proposed_family_name(guardian),
        bill_to_person=None if guardian_member is not None else person,
        invoice_member=guardian_member,
        bill_to_delivery=MemberRecord.InvoiceDelivery.HAND,
    ), True


def _families_for_email(club, email: str):
    if not email:
        return Family.objects.none()
    return (
        Family.objects.filter(club=club)
        .filter(bill_to_person__emails__email__iexact=email)
        .distinct()
        .order_by("name")
    )


def _fee_on_the_line(club, member: Member, selected: MembershipFee) -> MembershipFee:
    record = getattr(member, "club_record", None)
    assigned = getattr(record, "membership_fee", None) if record is not None else None
    if assigned is not None and assigned.is_active and assigned.club_id == club.id:
        return assigned
    return selected


def _invoice(club, fee: MembershipFee, family: Family, actor, billed_members: list[Member]) -> None:
    """One membership line per person who joined. The guardian is the addressee when they did not."""
    if not billed_members:
        return
    year = timezone.localdate().year
    memberships = ordered_memberships(family)
    if not memberships:
        raise EnrolmentPdfError("child_invalid")
    recipient = describe_bill_to(family, memberships)
    rules = {row.member_rank: row for row in FamilyRebateRule.objects.filter(club=club)}
    rank_of = {link.member_id: index for index, link in enumerate(memberships, start=1)}
    lines = []
    total = Decimal("0.00")
    for member in billed_members:
        rank = rank_of.get(member.id) or (len(rank_of) + 1)
        line = _line_payload(
            member=member,
            fee=_fee_on_the_line(club, member, fee),
            year=year,
            rank=rank,
            rule=rebate_rule_for_rank(rules, rank),
        )
        line["member_name"] = _pdf_name(member.first_name, member.last_name)
        lines.append(line)
        total += Decimal(line["amount"])
    create_membership_invoice(
        club=club,
        year=year,
        payer=recipient["ledger_member"],
        lines=lines,
        total=total,
        actor=actor,
        recipient=recipient,
    )


def _born(value) -> date:
    try:
        return date.fromisoformat(str(value or "")[:10])
    except ValueError as exc:
        raise EnrolmentPdfError("dob_invalid") from exc
