"""Membership fee left for later. The club is reminded once when the date arrives."""

from __future__ import annotations

from datetime import date

from django.utils import timezone
from django.utils.dateparse import parse_date

from .enrolment_pdf import EnrolmentPdfError
from .models import BillingReminder, FamilyMember, MemberRecord, MembershipFee


def one_month_after(day: date) -> date:
    month = day.month + 1
    year = day.year
    if month == 13:
        month = 1
        year += 1
    for candidate in range(day.day, 0, -1):
        try:
            return date(year, month, candidate)
        except ValueError:
            continue
    return date(year, month, 1)


def finance_open(club) -> bool:
    from modules.entitlements import is_club_assigned
    from modules.registry import CLUB_MANAGEMENT_MODULE_ID

    return is_club_assigned(CLUB_MANAGEMENT_MODULE_ID, club.id)


def active_fees(club):
    return MembershipFee.objects.filter(club=club, is_active=True).order_by("name")


def ask_for_fee(club) -> bool:
    return finance_open(club) and active_fees(club).exists()


def fee_rows(club) -> list[dict]:
    return [{"id": fee.id, "name": fee.name, "amount": f"{fee.amount:.2f}"} for fee in active_fees(club)]


def read_fee_choice(club, data) -> tuple[MembershipFee | None, bool, date | None]:
    """Return the chosen fee, or a reminder date when the club decides later.

    A missing fee is allowed when Finance is off or the club has no active plan.
    An explicit fee is still accepted, so an approval that names a plan keeps working.
    """
    raw_fee = data.get("fee_id") if isinstance(data, dict) else None
    if raw_fee not in (None, ""):
        fee = MembershipFee.objects.filter(pk=raw_fee, club_id=club.id, is_active=True).first()
        if fee is None:
            raise EnrolmentPdfError("fee_required")
        return fee, False, None
    decide_later = bool(isinstance(data, dict) and data.get("decide_later"))
    if not ask_for_fee(club):
        return None, False, None
    if not decide_later:
        raise EnrolmentPdfError("fee_required")
    raw_date = data.get("reminder_date") if isinstance(data, dict) else None
    if raw_date in (None, ""):
        return None, True, one_month_after(timezone.localdate())
    due = parse_date(str(raw_date)[:10])
    if due is None:
        raise EnrolmentPdfError("reminder_invalid")
    return None, True, due


def sync_fee_notices_for(request) -> None:
    """Open or clear the envelope notice so it matches pending fee reminders."""
    from django.db.models import Q

    from clubs.models import Club
    from members.models import AdminNotice
    from members.notices import _club_ids, reviewer_mode

    mode = reviewer_mode(request)
    if mode == "decide_all":
        clubs = Club.objects.filter(
            Q(billing_reminders__status=BillingReminder.Status.PENDING)
            | Q(
                admin_notices__kind=AdminNotice.Kind.FEE_REMINDER,
                admin_notices__resolved_at__isnull=True,
            )
        ).distinct()
    elif mode == "decide_clubs":
        user = getattr(request, "user", None)
        if user is None:
            return
        clubs = Club.objects.filter(pk__in=_club_ids(request, user))
    else:
        return
    for club in clubs:
        sync_fee_notice(club)


def sync_fee_notice(club) -> None:
    """Keep one open envelope notice while the club still has a pending fee reminder."""
    from members.models import AdminNotice

    pending = BillingReminder.objects.filter(club=club, status=BillingReminder.Status.PENDING).exists()
    open_notices = AdminNotice.objects.filter(
        club=club,
        kind=AdminNotice.Kind.FEE_REMINDER,
        resolved_at__isnull=True,
    )
    if pending and not open_notices.exists():
        AdminNotice.objects.create(kind=AdminNotice.Kind.FEE_REMINDER, club=club)
    elif not pending:
        open_notices.update(resolved_at=timezone.now())


def open_reminder(*, club, due_on: date, member=None, family=None) -> BillingReminder:
    row = BillingReminder.objects.create(
        club=club,
        member=member,
        family=family,
        due_on=due_on,
        status=BillingReminder.Status.PENDING,
    )
    sync_fee_notice(club)
    return row


def resolve_for_member(member) -> int:
    if member is None:
        return 0
    family_ids = list(FamilyMember.objects.filter(member=member).values_list("family_id", flat=True))
    pending = BillingReminder.objects.filter(club_id=member.club_id, status=BillingReminder.Status.PENDING)
    matched = pending.filter(member=member)
    if family_ids:
        matched = pending.filter(member=member) | pending.filter(family_id__in=family_ids)
    updated = matched.update(status=BillingReminder.Status.RESOLVED)
    from clubs.models import Club

    club = Club.objects.filter(pk=member.club_id).first()
    if club is not None:
        sync_fee_notice(club)
    return updated


def reminder_payload(row: BillingReminder) -> dict:
    name = ""
    member_ids: list[int] = []
    if row.family_id:
        name = row.family.name
        member_ids = list(row.family.memberships.values_list("member_id", flat=True))
    elif row.member_id:
        name = f"{row.member.last_name} {row.member.first_name}".strip()
        member_ids = [row.member_id]
    return {
        "id": row.id,
        "name": name,
        "due_on": row.due_on.isoformat(),
        "status": row.status,
        "family_id": row.family_id,
        "member_id": row.member_id,
        "member_ids": member_ids,
        "due": row.due_on <= timezone.localdate(),
    }


def pending_reminders(club):
    return (
        BillingReminder.objects.filter(club=club, status=BillingReminder.Status.PENDING)
        .select_related("family", "member")
        .order_by("due_on", "id")
    )


def assign_member_fee(member, fee: MembershipFee) -> None:
    record, _created = MemberRecord.objects.get_or_create(member=member)
    record.membership_fee = fee
    record.save(update_fields=["membership_fee"])
    resolve_for_member(member)


_COPY = {
    "en": (
        "A membership fee is still open",
        "A membership fee was left for later. Open Finance and set the fee, or dismiss the reminder.",
    ),
    "fr": (
        "Une cotisation est encore ouverte",
        "Une cotisation a été laissée pour plus tard. Ouvrez Finance et fixez la cotisation, ou écartez le rappel.",
    ),
    "de": (
        "Ein Mitgliedsbeitrag ist noch offen",
        "Ein Mitgliedsbeitrag wurde zurückgestellt. Öffnen Sie Finanzen und setzen Sie den Beitrag, oder verwerfen Sie die Erinnerung.",
    ),
    "lb": (
        "E Memberbäitrag ass nach op",
        "E Memberbäitrag gouf op méi spéit gelooss. Maacht Finanzen op a setzt de Bäitrag, oder loosst d'Erënnerung ewech.",
    ),
}


def notify_due_reminders(today: date | None = None) -> int:
    """Email club admins once for each reminder whose date has arrived."""
    from accounts.email_layout import STACK_LANGUAGES, localized_url, render_system_email
    from accounts.email_utils import send_resend_email
    from django.conf import settings
    from members.models import AdminNotice

    today = today or timezone.localdate()
    told = 0
    rows = (
        BillingReminder.objects.filter(
            status=BillingReminder.Status.PENDING,
            due_on__lte=today,
            notified_at__isnull=True,
        )
        .select_related("club", "family", "member")
        .prefetch_related("club__admins")
    )
    base = str(getattr(settings, "FRONTEND_BASE_URL", "") or "").rstrip("/")
    for row in rows:
        club = row.club
        link = f"{base}/lb/dashboard/club/billing?club={club.id}"
        sections = []
        for language in STACK_LANGUAGES:
            subject, sentence = _COPY[language]
            sections.append(
                {
                    "language": language,
                    "subject": subject,
                    "paragraphs": [sentence],
                    "action_url": localized_url(link, language),
                    "reminder": {"summary": sentence},
                }
            )
        html, text = render_system_email(
            language="lb",
            club=club,
            subject=sections[0]["subject"],
            why="club",
            kind="fee_reminder",
            sections=sections,
        )
        subject = sections[0]["subject"]
        for admin in club.admins.all():
            address = str(getattr(admin, "email", "") or "").strip()
            if address:
                send_resend_email(address, subject, html, text)
        if not AdminNotice.objects.filter(
            club=club,
            kind=AdminNotice.Kind.FEE_REMINDER,
            resolved_at__isnull=True,
        ).exists():
            AdminNotice.objects.create(kind=AdminNotice.Kind.FEE_REMINDER, club=club)
        row.notified_at = timezone.now()
        row.save(update_fields=["notified_at"])
        told += 1
    return told
