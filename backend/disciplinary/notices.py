"""Admin notices for reviewers, the subject or guardian, and the club."""

from __future__ import annotations

from django.utils import timezone

from members.models import AdminNotice

from .mail import club_notice_dates_line

REVIEW_KIND = AdminNotice.Kind.DISCIPLINARY_REVIEW
SUBJECT_KIND = AdminNotice.Kind.DISCIPLINARY_SUBJECT
CLUB_KIND = AdminNotice.Kind.DISCIPLINARY_CLUB
DISCIPLINARY_KINDS = frozenset({REVIEW_KIND, SUBJECT_KIND, CLUB_KIND})


def _open(case, kind: str, *, reason: str = "") -> AdminNotice:
    existing = AdminNotice.objects.filter(
        disciplinary_case=case,
        kind=kind,
        resolved_at__isnull=True,
    ).first()
    if existing is not None:
        existing.reason = reason
        existing.opened_at = timezone.now()
        existing.club_id = case.subject_club_id
        existing.member_id = case.subject_member_id
        existing.save(update_fields=["reason", "opened_at", "club", "member"])
        return existing
    return AdminNotice.objects.create(
        kind=kind,
        club_id=case.subject_club_id,
        member_id=case.subject_member_id,
        disciplinary_case=case,
        reason=reason,
    )


def open_case_notices(case, *, include_subject: bool) -> None:
    _open(case, REVIEW_KIND)
    if case.subject_club_id:
        _open(case, CLUB_KIND, reason=f"{case.status}|{club_notice_dates_line(case)}")
    if include_subject:
        _open(case, SUBJECT_KIND)


def refresh_club_notice(case) -> None:
    if not case.subject_club_id:
        return
    notice = AdminNotice.objects.filter(
        disciplinary_case=case,
        kind=CLUB_KIND,
        resolved_at__isnull=True,
    ).first()
    if notice is None:
        return
    notice.reason = f"{case.status}|{club_notice_dates_line(case)}"
    notice.save(update_fields=["reason"])


def resolve_case_notices(case) -> None:
    AdminNotice.objects.filter(disciplinary_case=case, resolved_at__isnull=True).update(
        resolved_at=timezone.now()
    )


def reviewer_notices():
    return AdminNotice.objects.filter(kind=REVIEW_KIND, resolved_at__isnull=True).select_related(
        "member", "disciplinary_case"
    )


def club_notices(club_ids):
    return AdminNotice.objects.filter(
        kind=CLUB_KIND,
        resolved_at__isnull=True,
        club_id__in=club_ids,
    ).select_related("member", "disciplinary_case")


def subject_notices_for(user):
    from django.db.models import Q

    from clubmgmt.models import MemberContact

    from .recipients import GUARDIAN_RELATIONS

    guardian_members = MemberContact.objects.filter(
        relation__in=GUARDIAN_RELATIONS,
        person__user_id=user.id,
    ).values("member_id")
    return AdminNotice.objects.filter(kind=SUBJECT_KIND, resolved_at__isnull=True).filter(
        Q(member__user_id=user.id, member__user__minor_account=False)
        | Q(member_id__in=guardian_members)
    ).select_related("member", "disciplinary_case")
