from __future__ import annotations

from datetime import date

from django.utils import timezone

ADULT_AGE_YEARS = 18


def age_on(born: date | None, on: date | None = None) -> int | None:
    if born is None:
        return None
    reference = on or timezone.localdate()
    return reference.year - born.year - ((reference.month, reference.day) < (born.month, born.day))


def is_adult(born: date | None, on: date | None = None) -> bool:
    age = age_on(born, on)
    return age is not None and age >= ADULT_AGE_YEARS


def member_is_adult(member, on: date | None = None) -> bool:
    return is_adult(getattr(member, "date_of_birth", None), on)


def is_underage_member(member, today: date | None = None) -> bool:
    age = age_on(getattr(member, "date_of_birth", None), today)
    return age is not None and age < ADULT_AGE_YEARS
