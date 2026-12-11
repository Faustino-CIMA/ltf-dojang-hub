"""Immutable club codes for document numbers. Codes are never reused."""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db import transaction


def format_club_code(number: int) -> str:
    """Two digits through 99, then the full number. C01, C11, C100."""
    return f"C{int(number):02d}"


def code_from_club_id(club_id: int) -> str:
    """Existing clubs keep C plus their id, padded to two digits."""
    return format_club_code(club_id)


def sequence_floor(club_ids) -> int:
    """The counter starts at the highest existing id, or zero when there are none."""
    ids = [int(value) for value in club_ids]
    return max(ids) if ids else 0


def allocate_club_code() -> str:
    from .models import ClubCodeSequence

    with transaction.atomic():
        row = ClubCodeSequence.objects.select_for_update().filter(pk=1).first()
        if row is None:
            ClubCodeSequence.objects.create(pk=1, last_value=0)
            row = ClubCodeSequence.objects.select_for_update().get(pk=1)
        row.last_value += 1
        row.save(update_fields=["last_value"])
        return format_club_code(row.last_value)


def keep_club_code(club) -> str:
    """Return the code to store. A stored code cannot be replaced."""
    if club.pk:
        from .models import Club

        stored = Club.objects.filter(pk=club.pk).values_list("code", flat=True).first()
        if stored:
            if club.code and club.code != stored:
                raise ValidationError({"code": "Club code cannot be changed."})
            return stored
    if club.code:
        return club.code
    return allocate_club_code()
