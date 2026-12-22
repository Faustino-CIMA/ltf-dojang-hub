"""Resolve a club-data import row to one member by LTF or WT license ID."""

from __future__ import annotations

from members.models import Member

MEMBER_REF_SHEETS = (
    "licences",
    "grades",
    "emails",
    "phones",
    "addresses",
    "contacts",
    "family_members",
)
MEMBER_REF_TARGETS = ("member_ref", "ltf_licenseid", "wt_licenseid")


def license_key(value) -> str:
    return Member.normalize_license_id(value)


def import_fields(sheet: str, base_fields) -> tuple[str, ...]:
    fields = list(base_fields)
    if sheet in MEMBER_REF_SHEETS:
        for extra in ("ltf_licenseid", "wt_licenseid"):
            if extra not in fields:
                fields.append(extra)
    return tuple(fields)


def mapped_member_refs(row: dict) -> list[tuple[str, str]]:
    found = []
    for field in MEMBER_REF_TARGETS:
        value = license_key(row.get(field, ""))
        if value:
            found.append((field, value))
    return found


def resolve_member_ref(row: dict, *, by_ltf: dict, by_wt: dict, other_ltf: dict, other_wt: dict):
    """Return (member, problem).

    `ltf_licenseid` matches only an LTF ID, `wt_licenseid` matches only a WT ID,
    and `member_ref` tries the LTF ID first, then the WT ID.
    """
    filled = mapped_member_refs(row)
    if len({field for field, _value in filled}) > 1:
        return None, "conflicting_member_ref"
    if not filled:
        return None, None
    field, value = filled[0]
    if field == "ltf_licenseid":
        if value in other_ltf:
            return None, "other_club"
        return by_ltf.get(value), None
    if field == "wt_licenseid":
        if value in other_wt:
            return None, "other_club"
        return by_wt.get(value), None
    if value in by_ltf:
        return by_ltf[value], None
    if value in other_ltf:
        return None, "other_club"
    if value in by_wt:
        return by_wt[value], None
    if value in other_wt:
        return None, "other_club"
    return None, None


def remember_member(index_ltf: dict, index_wt: dict, person) -> None:
    ltf = license_key(getattr(person, "ltf_licenseid", ""))
    wt = license_key(getattr(person, "wt_licenseid", ""))
    if ltf:
        index_ltf[ltf] = person
    if wt:
        index_wt[wt] = person
