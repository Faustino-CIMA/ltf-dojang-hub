"""Who may open the disciplinary desk, and which cases a queryset may return.

Conflict exclusion keys off the subject (and, later, the complainant). A 404 is
used when the caller must not learn that the case exists.
"""

from __future__ import annotations

from django.db.models import Exists, OuterRef, Q, QuerySet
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
    from .identity import linked_member_ids_for_user

    return linked_member_ids_for_user(user)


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
        from clubmgmt.models import MemberRecord

        keys = list(
            MemberRecord.objects.filter(member_id__in=member_ids).exclude(ssn_key="").values_list("ssn_key", flat=True)
        )
        if keys:
            query |= Q(subject_ssn_key__in=keys)
            for key in keys:
                query |= Q(previous_ssn_keys__contains=[key])
    if person_ids:
        query |= Q(complainant_person_id__in=person_ids)
        query |= Q(subject_member__converted_from_person_id__in=person_ids)
    party = Q(user_id=user.id)
    if member_ids:
        party |= Q(member_id__in=member_ids)
    if person_ids:
        party |= Q(person_id__in=person_ids)
    conflict_party = DisciplinaryParty.objects.filter(
        party,
        case_id=OuterRef("pk"),
        role__in=CONFLICT_ROLES,
    )
    query |= Q(Exists(conflict_party))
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
    ).prefetch_related("documents", "parties", "defense", "appeal", "events")
    if user is None or not getattr(user, "is_authenticated", False):
        return queryset.none()
    queryset = queryset.exclude(conflicted_case_q(user)).distinct()
    if operates_disciplinary_desk(user):
        return queryset
    club_ids = club_committee_club_ids(user, request)
    if club_ids:
        # A draft has not been notified. Club committee readers see cases after notice.
        return queryset.filter(subject_club_id__in=club_ids).exclude(status=DisciplinaryCase.Status.DRAFT)
    return queryset.none()


def case_or_none(request, case_id: int) -> DisciplinaryCase | None:
    return visible_cases(request).filter(pk=case_id).first()


def may_read_case_documents(request, case: DisciplinaryCase) -> bool:
    if operates_disciplinary_desk(request.user):
        return True
    return case.subject_club_id in club_committee_club_ids(request.user, request)


AFTER_NOTICE = frozenset(
    {
        DisciplinaryCase.Status.NOTIFIED,
        DisciplinaryCase.Status.DEFENSE_OPEN,
        DisciplinaryCase.Status.DEFENSE_CLOSED,
        DisciplinaryCase.Status.DECIDED,
        DisciplinaryCase.Status.APPEAL_OPEN,
        DisciplinaryCase.Status.APPEAL_DECIDED,
        DisciplinaryCase.Status.CLOSED,
    }
)
SUBJECT_DOCUMENT_KINDS = frozenset(
    {
        "notice",
        "defense",
        "appeal",
        "decision",
        "regulation_snapshot",
    }
)


def respondent_cases(request) -> QuerySet[DisciplinaryCase]:
    """Cases the signed-in adult subject or a guardian may answer. A minor login sees none."""
    from members.age import is_underage_member
    from members.competing import viewer_scope

    user = request.user
    queryset = DisciplinaryCase.objects.select_related(
        "subject_member",
        "subject_club",
        "regulation_version",
    ).prefetch_related("documents", "defense", "appeal")
    if user is None or not getattr(user, "is_authenticated", False):
        return queryset.none()
    if getattr(user, "minor_account", False):
        return queryset.none()
    adult_ids = [
        member.id
        for member in Member.objects.filter(id__in=_linked_member_ids(user))
        if not is_underage_member(member)
    ]
    guardian_ids = list(viewer_scope(user).get("guardian_ids") or [])
    query = Q()
    if adult_ids:
        query |= Q(subject_member_id__in=adult_ids)
    if guardian_ids:
        query |= Q(subject_member_id__in=guardian_ids)
    if not query:
        return queryset.none()
    return queryset.filter(query, status__in=AFTER_NOTICE)


def respondent_case_or_none(request, case_id: int) -> DisciplinaryCase | None:
    return respondent_cases(request).filter(pk=case_id).first()


def may_read_subject_document(document) -> bool:
    return document.kind in SUBJECT_DOCUMENT_KINDS
