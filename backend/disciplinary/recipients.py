"""Who receives a disciplinary notice. A minor is never emailed."""

from __future__ import annotations

from members.age import is_underage_member
from members.competing import guardian_recipients, is_guardian_of

GUARDIAN_RELATIONS = ("mother", "father", "guardian")


def display_name(member) -> str:
    last = (getattr(member, "last_name", "") or "").strip()
    first = (getattr(member, "first_name", "") or "").strip()
    return f"{last} {first}".strip()


def _remember(found: dict[str, tuple[str, str]], email: str, name: str) -> None:
    address = str(email or "").strip()
    if not address:
        return
    key = address.lower()
    cleaned = str(name or "").strip()
    previous = found.get(key)
    if previous is None or (cleaned and not previous[1]):
        found[key] = (address if previous is None else previous[0], cleaned or (previous[1] if previous else ""))


def notice_recipients(member) -> list[tuple[str, str]]:
    """Adult: the member. Minor: guardians only, never the child."""
    if is_underage_member(member):
        found: dict[str, tuple[str, str]] = {}
        for email, name in guardian_recipients(member):
            _remember(found, email, name)
        user = getattr(member, "user", None)
        guardian_notice = str(getattr(user, "guardian_notice_email", "") or "").strip() if user is not None else ""
        _remember(found, guardian_notice, "")
        return list(found.values())
    email = str(getattr(member, "email", "") or "").strip()
    if not email:
        user = getattr(member, "user", None)
        email = str(getattr(user, "email", "") or "").strip() if user is not None else ""
    if not email:
        return []
    return [(email, display_name(member))]


def adult_subject_user(user, member) -> bool:
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if is_underage_member(member):
        return False
    if getattr(member, "user_id", None) == user.id:
        return True
    converted = getattr(member, "converted_from_person", None)
    return bool(converted is not None and getattr(converted, "user_id", None) == user.id)


def guardian_may_respond(user, member) -> bool:
    if not is_underage_member(member):
        return False
    return is_guardian_of(user, member)
