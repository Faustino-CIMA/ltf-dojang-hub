"""SSN identity for a disciplinary case.

The case stores the HMAC key, never the plain number. Matching uses that key
so a sanction follows the person across member records.
"""

from __future__ import annotations

from django.db.models import Q

from members.models import Member
from members.ssn_identity import ssn_hmac

from .models import DisciplinaryCase, LicenseHold

OPEN_SANCTION_STATUSES = frozenset(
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


def member_ssn_key(member) -> str:
    if member is None:
        return ""
    from clubmgmt.models import MemberRecord

    record = MemberRecord.objects.filter(member_id=getattr(member, "id", None)).only("ssn_key").first()
    if record is None:
        return ""
    return str(record.ssn_key or "")


def case_ssn_keys(case: DisciplinaryCase) -> list[str]:
    keys: list[str] = []
    current = str(case.subject_ssn_key or "").strip()
    if current:
        keys.append(current)
    for item in case.previous_ssn_keys or []:
        cleaned = str(item or "").strip()
        if cleaned and cleaned not in keys:
            keys.append(cleaned)
    return keys


def remember_ssn_key(case: DisciplinaryCase, key: str) -> DisciplinaryCase:
    cleaned = str(key or "").strip()
    if not cleaned:
        return case
    previous = [str(item) for item in (case.previous_ssn_keys or []) if str(item or "").strip()]
    current = str(case.subject_ssn_key or "").strip()
    if current and current != cleaned and current not in previous:
        previous.append(current)
    case.subject_ssn_key = cleaned
    case.previous_ssn_keys = previous
    case.save(update_fields=["subject_ssn_key", "previous_ssn_keys"])
    LicenseHold.objects.filter(case=case).update(ssn_key=cleaned)
    return case


def attach_subject_ssn_key(case: DisciplinaryCase) -> DisciplinaryCase:
    return remember_ssn_key(case, member_ssn_key(case.subject_member))


def sync_member_ssn_keys(member) -> None:
    """Attach the subject member's current key. A twin record does not rewrite the case."""
    key = member_ssn_key(member)
    if not key or member is None:
        return
    cases = DisciplinaryCase.objects.filter(subject_member_id=member.id).exclude(
        status=DisciplinaryCase.Status.WITHDRAWN
    )
    for case in cases:
        previous = str(case.subject_ssn_key or "")
        remember_ssn_key(case, key)
        if previous != key:
            from .models import DisciplinaryCaseEvent
            from .workflow import record_case_event

            record_case_event(case, DisciplinaryCaseEvent.Action.SSN_ATTACHED)


def keys_for_member(member) -> list[str]:
    key = member_ssn_key(member)
    return [key] if key else []


def member_ids_sharing_keys(keys: list[str]) -> list[int]:
    cleaned = [key for key in keys if key]
    if not cleaned:
        return []
    from clubmgmt.models import MemberRecord

    return list(MemberRecord.objects.filter(ssn_key__in=cleaned).values_list("member_id", flat=True))


def matching_member_q(member) -> Q:
    """Cases and holds that belong to this member or to the same SSN key."""
    query = Q(subject_member_id=getattr(member, "id", None))
    keys = keys_for_member(member)
    if keys:
        query |= Q(subject_ssn_key__in=keys)
        for key in keys:
            query |= Q(previous_ssn_keys__contains=[key])
        shared = member_ids_sharing_keys(keys)
        if shared:
            query |= Q(subject_member_id__in=shared)
    return query


def hold_match_q(member) -> Q:
    query = Q(member_id=getattr(member, "id", None))
    keys = keys_for_member(member)
    if keys:
        query |= Q(ssn_key__in=keys)
        shared = member_ids_sharing_keys(keys)
        if shared:
            query |= Q(member_id__in=shared)
        query |= Q(case__subject_ssn_key__in=keys)
        for key in keys:
            query |= Q(case__previous_ssn_keys__contains=[key])
    return query


def ssn_key_under_open_sanction(key: str, today=None) -> bool:
    cleaned = str(key or "").strip()
    if not cleaned:
        return False
    from .holds import luxembourg_today, member_hold_block

    day = today or luxembourg_today()
    member_ids = member_ids_sharing_keys([cleaned])
    cases = DisciplinaryCase.objects.filter(
        Q(subject_ssn_key=cleaned) | Q(previous_ssn_keys__contains=[cleaned]) | Q(subject_member_id__in=member_ids)
    ).exclude(status__in={DisciplinaryCase.Status.DRAFT, DisciplinaryCase.Status.WITHDRAWN})
    for case in cases.select_related("subject_member"):
        if case.lifted_at:
            continue
        block = member_hold_block(case.subject_member, day)
        if block is not None:
            return True
    return False


def refuse_if_ssn_sanctioned(country: str, compact: str, *, except_member_id: int | None = None) -> None:
    if not compact:
        return
    key = ssn_hmac(country, compact)
    if not ssn_key_under_open_sanction(key):
        return
    if except_member_id is not None:
        member = Member.objects.filter(pk=except_member_id).first()
        if member is not None and member_ssn_key(member) == key:
            return
        case_ids = DisciplinaryCase.objects.filter(subject_member_id=except_member_id).values_list("id", flat=True)
        if case_ids and DisciplinaryCase.objects.filter(
            pk__in=case_ids,
        ).filter(Q(subject_ssn_key=key) | Q(previous_ssn_keys__contains=[key])).exists():
            return
    from rest_framework.exceptions import ValidationError

    raise ValidationError({"social_security_number": ["license_hold_active"]})


def linked_member_ids_for_user(user) -> list[int]:
    ids = list(Member.objects.filter(user_id=user.id).values_list("id", flat=True))
    converted = list(
        Member.objects.filter(converted_from_person__user_id=user.id).values_list("id", flat=True)
    )
    member_ids = list({*ids, *converted})
    keys = []
    from clubmgmt.models import MemberRecord

    for key in MemberRecord.objects.filter(member_id__in=member_ids).exclude(ssn_key="").values_list("ssn_key", flat=True):
        if key not in keys:
            keys.append(key)
    if keys:
        member_ids = list({*member_ids, *member_ids_sharing_keys(keys)})
        extra_q = Q(subject_ssn_key__in=keys)
        for key in keys:
            extra_q |= Q(previous_ssn_keys__contains=[key])
        extra = list(DisciplinaryCase.objects.filter(extra_q).values_list("subject_member_id", flat=True))
        member_ids = list({*member_ids, *extra})
    return member_ids
