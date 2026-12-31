"""Who may open the disciplinary desk, and which cases a queryset may return.

Conflict exclusion keys off the subject (and, later, the complainant). A 404 is
used when the caller must not learn that the case exists.
"""

from __future__ import annotations

from django.db.models import Q, QuerySet
from django.utils import timezone

from accounts.desks import active_club_id, holds_desk
from clubmgmt.models import Committee, CommitteeMandate
from members.models import Member

from .models import DisciplinaryCase, DisciplinaryParty

CONFLICT_ROLES = frozenset(
    {
        DisciplinaryParty.Role.SUBJECT,
        DisciplinaryParty.Role.COMPLAINANT,
    }
)


def operates_disciplinary_desk(user) -> bool:
    """LTF Admin operates the desk on day one. A disciplinary grant also operates it."""
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    return holds_desk(user, "disciplinary") or holds_desk(user, "ltf_admin")


def _linked_member_ids(user) -> list[int]:
    ids = list(Member.objects.filter(user_id=user.id).values_list("id", flat=True))
    converted = list(
        Member.objects.filter(converted_from_person__user_id=user.id).values_list("id", flat=True)
    )
    return list({*ids, *converted})


def _linked_person_ids(user) -> list[int]:
    from clubmgmt.models import Person

    return list(Person.objects.filter(user_id=user.id).values_list("id", flat=True))


def conflicted_case_q(user) -> Q:
    """Cases this login must not see or act on, including as LTF Admin."""
    member_ids = _linked_member_ids(user)
    person_ids = _linked_person_ids(user)
    query = Q(subject_member__user_id=user.id) | Q(complainant_user_id=user.id)
    if member_ids:
        query |= Q(subject_member_id__in=member_ids) | Q(complainant_member_id__in=member_ids)
        query |= Q(parties__role__in=CONFLICT_ROLES, parties__member_id__in=member_ids)
    if person_ids:
        query |= Q(complainant_person_id__in=person_ids)
        query |= Q(parties__role__in=CONFLICT_ROLES, parties__person_id__in=person_ids)
        query |= Q(subject_member__converted_from_person_id__in=person_ids)
    query |= Q(parties__role__in=CONFLICT_ROLES, parties__user_id=user.id)
    return query


def club_committee_club_ids(user, request=None) -> list[int]:
    """Clubs where this Club Admin holds any active club committee mandate."""
    if user is None or not holds_desk(user, "club_admin"):
        return []
    day = timezone.localdate()
    member_ids = _linked_member_ids(user)
    person_ids = _linked_person_ids(user)
    holder = Q()
    if member_ids:
        holder |= Q(member_id__in=member_ids)
    if person_ids:
        holder |= Q(person_id__in=person_ids)
    if not holder:
        return []
    mandates = CommitteeMandate.objects.filter(
        CommitteeMandate.active_q(day),
        holder,
        committee__scope=Committee.Scope.CLUB,
        committee__club_id__isnull=False,
    )
    club_ids = list(mandates.values_list("committee__club_id", flat=True).distinct())
    administered = set(user.clubs_administered.values_list("id", flat=True))
    club_ids = [club_id for club_id in club_ids if club_id in administered]
    if request is not None:
        active = active_club_id(request)
        if active:
            club_ids = [club_id for club_id in club_ids if club_id == active]
    return club_ids


def visible_cases(request) -> QuerySet[DisciplinaryCase]:
    user = request.user
    queryset = DisciplinaryCase.objects.select_related(
        "subject_member",
        "subject_club",
        "opened_by",
        "regulation_version",
        "license",
    ).prefetch_related("documents", "parties")
    if user is None or not getattr(user, "is_authenticated", False):
        return queryset.none()
    queryset = queryset.exclude(conflicted_case_q(user)).distinct()
    if operates_disciplinary_desk(user):
        return queryset
    club_ids = club_committee_club_ids(user, request)
    if club_ids:
        return queryset.filter(subject_club_id__in=club_ids)
    return queryset.none()


def case_or_none(request, case_id: int) -> DisciplinaryCase | None:
    return visible_cases(request).filter(pk=case_id).first()


def may_read_case_documents(request, case: DisciplinaryCase) -> bool:
    if operates_disciplinary_desk(request.user):
        return True
    return case.subject_club_id in club_committee_club_ids(request.user, request)
