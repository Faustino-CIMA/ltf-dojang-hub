"""One check for person names, emails, phones, dates of birth, and postal codes.

Existing rows are not rewritten. Callers decide whether a change is new data.
"""

from __future__ import annotations

import re
from datetime import date

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.utils import timezone

NAME_INVALID = "name_invalid"
NAME_LOOKS_LIKE_EMAIL = "name_looks_like_email"
EMAIL_INVALID = "email_invalid"
PHONE_INVALID = "phone_invalid"
DOB_INVALID = "dob_invalid"
POSTAL_CODE_INVALID = "postal_code_invalid"

PERSON_DATA_ERRORS = frozenset(
    {
        NAME_INVALID,
        NAME_LOOKS_LIKE_EMAIL,
        EMAIL_INVALID,
        PHONE_INVALID,
        DOB_INVALID,
        POSTAL_CODE_INVALID,
    }
)

_APOSTROPHES = {"'", "’"}
_PHONE_CHARS = set("+0123456789 .()-")
_POSTAL_LENGTH = {"LU": 4, "DE": 5, "FR": 5, "BE": 4}
_EARLIEST_BIRTH = date(1900, 1, 1)


def _collapsed(value) -> str:
    return " ".join(str(value or "").split())


def _parses_as_email(value: str) -> bool:
    try:
        validate_email(value)
    except ValidationError:
        return False
    return True


def name_code(value, *, required: bool = True) -> str | None:
    """Return a name error code, or None when the value can be stored."""
    text = _collapsed(value)
    if not text:
        return NAME_INVALID if required else None
    if len(text) > 80:
        return NAME_INVALID
    if "@" in text or _parses_as_email(text):
        return NAME_LOOKS_LIKE_EMAIL
    lowered = text.casefold()
    if "://" in lowered or "www." in lowered or any(char.isdigit() for char in text):
        return NAME_INVALID
    has_letter = False
    previous_was_letter = False
    for char in text:
        if char.isalpha():
            has_letter = True
            previous_was_letter = True
            continue
        if char == " " or char == "-" or char in _APOSTROPHES:
            previous_was_letter = False
            continue
        if char == ".":
            if not previous_was_letter:
                return NAME_INVALID
            previous_was_letter = False
            continue
        return NAME_INVALID
    if not has_letter:
        return NAME_INVALID
    return None


def email_code(value) -> str | None:
    text = str(value or "").strip().lower()
    if not text:
        return None
    try:
        validate_email(text)
    except ValidationError:
        return EMAIL_INVALID
    return None


def cleaned_email(value) -> str:
    text = str(value or "").strip().lower()
    code = email_code(text)
    if code:
        raise ValidationError({ "email": ValidationError(code, code=code) })
    return text


def phone_code(value) -> str | None:
    text = str(value or "").strip()
    if not text:
        return None
    if any(char not in _PHONE_CHARS for char in text):
        return PHONE_INVALID
    if text.count("+") > 1 or ("+" in text and not text.startswith("+")):
        return PHONE_INVALID
    digits = sum(char.isdigit() for char in text)
    if digits < 6 or digits > 20:
        return PHONE_INVALID
    return None


def dob_code(value: date | None) -> str | None:
    if value is None:
        return None
    if value < _EARLIEST_BIRTH or value > timezone.localdate():
        return DOB_INVALID
    return None


def postal_code_problem(postal, country) -> str | None:
    text = str(postal or "").strip()
    if not text:
        return None
    code = str(country or "").strip().upper()
    length = _POSTAL_LENGTH.get(code)
    if length is None:
        return None
    if re.fullmatch(rf"\d{{{length}}}", text) is None:
        return POSTAL_CODE_INVALID
    return None


def validation_error(errors: dict[str, str]) -> ValidationError:
    return ValidationError({field: ValidationError(code, code=code) for field, code in errors.items()})


def raise_if(errors: dict[str, str]) -> None:
    if errors:
        raise validation_error(errors)


def should_check(instance, field_names: tuple[str, ...], update_fields) -> bool:
    """New rows are checked. An unchanged stored value is left alone."""
    if instance._state.adding:
        return True
    if update_fields is not None:
        return any(name in update_fields for name in field_names)
    manager = getattr(instance.__class__, "all_objects", instance.__class__._default_manager)
    previous = manager.filter(pk=instance.pk).values(*field_names).first()
    if previous is None:
        return True
    return any(getattr(instance, name) != previous[name] for name in field_names)


def member_contact_errors(member) -> dict[str, str]:
    """Names and email. A stored date of birth is not judged here."""
    errors: dict[str, str] = {}
    for field in ("first_name", "last_name"):
        code = name_code(getattr(member, field, ""))
        if code:
            errors[field] = code
    usual = name_code(getattr(member, "usual_name", ""), required=False)
    if usual:
        errors["usual_name"] = usual
    email = email_code(getattr(member, "email", ""))
    if email:
        errors["email"] = email
    return errors


def member_identity_errors(member) -> dict[str, str]:
    errors = member_contact_errors(member)
    born = dob_code(getattr(member, "date_of_birth", None))
    if born:
        errors["date_of_birth"] = born
    return errors


def person_name_errors(person) -> dict[str, str]:
    errors: dict[str, str] = {}
    for field in ("first_name", "last_name"):
        code = name_code(getattr(person, field, ""))
        if code:
            errors[field] = code
    return errors
