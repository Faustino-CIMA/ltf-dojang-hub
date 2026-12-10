"""One social security number, one person.

The stored key is the country plus the compact number from validate_ssn.
Spaces, dots, and hyphens are removed. French 2A and 2B stay uppercase.
The database constraint is the rule. These checks only explain it.
"""

from __future__ import annotations

import hashlib
import hmac
from collections import defaultdict

from django.conf import settings
from django.core.exceptions import ValidationError

from members.ssn_countries import SsnError, validate_ssn


class SsnTaken(ValidationError):
    def __init__(self):
        super().__init__({"social_security_number": "ssn_taken"})


def normalized_ssn(country: str, value: str) -> tuple[str, str]:
    """Return (country, compact number). An empty number stays empty."""
    raw = str(value or "").strip()
    if not raw:
        return (str(country or "").strip().upper(), "")
    chosen = str(country or "").strip().upper() or "LU"
    try:
        compact = validate_ssn(chosen, raw)
    except SsnError:
        raise
    return chosen, compact


def ssn_hmac(country: str, compact: str) -> str:
    """HMAC-SHA256 with the existing Django secret. Not a hash of the number alone."""
    if not compact:
        return ""
    secret = str(settings.SECRET_KEY or "")
    if not secret:
        raise RuntimeError("DJANGO_SECRET_KEY is not set, so a social security number cannot be keyed.")
    payload = f"{country.upper()}\n{compact}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def member_ssn_taken(country: str, compact: str, *, except_member_id: int | None = None) -> bool:
    if not compact:
        return False
    from clubmgmt.models import MemberRecord

    rows = MemberRecord.objects.filter(ssn_key=ssn_hmac(country, compact))
    if except_member_id is not None:
        rows = rows.exclude(member_id=except_member_id)
    return rows.exists()


def submission_ssn_taken(country: str, compact: str) -> bool:
    if not compact:
        return False
    from clubmgmt.onboarding_models import OnboardingSubmission

    key = ssn_hmac(country, compact)
    open_status = [OnboardingSubmission.Status.PENDING, OnboardingSubmission.Status.APPROVED]
    if OnboardingSubmission.objects.filter(ssn_key=key, status__in=open_status).exists():
        return True
    from clubmgmt.onboarding_models import OnboardingApplicant

    # An approved or closed row whose member was removed no longer holds the number.
    # A pending row with no member yet still does.
    non_pending = [
        OnboardingSubmission.Status.APPROVED,
        OnboardingSubmission.Status.REJECTED,
        OnboardingSubmission.Status.WITHDRAWN,
    ]
    return (
        OnboardingApplicant.objects.filter(
            ssn_key=key,
            submission__status__in=open_status,
        )
        .exclude(member__isnull=True, submission__status__in=non_pending)
        .exists()
    )


def assert_member_ssn_free(country: str, compact: str, *, except_member_id: int | None = None) -> None:
    if member_ssn_taken(country, compact, except_member_id=except_member_id):
        raise SsnTaken()


def duplicate_groups(rows) -> list[list[int]]:
    """Group record ids that share a normalized number. The number is not returned."""
    grouped: dict[tuple[str, str], list[int]] = defaultdict(list)
    for row in rows:
        number = str(getattr(row, "social_security_number", "") or "").strip()
        if not number:
            continue
        country = str(getattr(row, "social_security_country", "") or getattr(row, "ssn_country", "") or "").strip().upper() or "LU"
        try:
            chosen, compact = normalized_ssn(country, number)
        except SsnError as exc:
            raise RuntimeError(
                f"Record {row.pk} has a social security number that cannot be normalized ({exc.ssn_code}). "
                "The number was not printed. Nothing was deleted or merged."
            ) from exc
        if compact:
            grouped[(chosen, compact)].append(row.pk)
    return [sorted(ids) for ids in grouped.values() if len(ids) > 1]
