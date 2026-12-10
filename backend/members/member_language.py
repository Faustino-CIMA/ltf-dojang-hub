"""Who may set the language used for a member's own emails."""

from __future__ import annotations

from clubs.document_copy import DOCUMENT_LANGUAGES, normalize_document_language

_GUARDIAN_RELATIONS = ("mother", "father", "guardian")


def clean_language(value) -> str:
    code = normalize_document_language(value) or ""
    if code in DOCUMENT_LANGUAGES:
        return code
    return ""


def _read_only(request) -> bool:
    if request is None:
        return False
    if getattr(request, "desk_read_only", False):
        return True
    django_request = getattr(request, "_request", None)
    return bool(django_request is not None and getattr(django_request, "desk_read_only", False))


def may_edit_communication_language(user, member, request=None) -> bool:
    if user is None or not getattr(user, "is_authenticated", False) or member is None:
        return False
    if _read_only(request):
        return False
    role = getattr(user, "role", "")
    if role == "ltf_admin":
        return True
    if role == "club_admin" and getattr(member, "club_id", None):
        if member.club.admins.filter(pk=user.pk).exists():
            return True
    if getattr(member, "user_id", None) == user.id:
        return True
    from clubmgmt.models import MemberContact

    if MemberContact.objects.filter(member=member, relation__in=_GUARDIAN_RELATIONS, person__user_id=user.id).exists():
        return True
    return MemberContact.objects.filter(
        member=member,
        relation__in=_GUARDIAN_RELATIONS,
        person__converted_member__user_id=user.id,
    ).exists()


def language_rows_for(user):
    from django.db.models import Q

    from clubmgmt.models import MemberContact

    from .models import Member

    if user is None or not getattr(user, "is_authenticated", False):
        return Member.objects.none()
    guardian = MemberContact.objects.filter(relation__in=_GUARDIAN_RELATIONS).filter(
        Q(person__user_id=user.id) | Q(person__converted_member__user_id=user.id)
    )
    return (
        Member.objects.filter(Q(user=user) | Q(pk__in=guardian.values("member_id")))
        .distinct()
        .order_by("last_name", "first_name", "id")
    )
