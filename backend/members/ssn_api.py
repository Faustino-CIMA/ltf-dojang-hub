"""Turn social-security failures into API errors. The number is not included."""

from __future__ import annotations

from contextlib import contextmanager

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework.exceptions import APIException

from licenses.fields import MissingFernetKey
from members.ssn_countries import SsnError
from members.ssn_identity import SsnTaken

_KNOWN_CODES = ("checksum", "shape", "country", "health_card")


class FernetMissing(APIException):
    """The key is absent. 503 matches the enrolment API and includes no key material."""

    status_code = 503
    default_detail = "fernet_missing"
    default_code = "fernet_missing"


def _present(item: str) -> str:
    if item in _KNOWN_CODES:
        return str(SsnError(item).messages[0])
    return str(item)


def drf_ssn_error(exc: BaseException) -> APIException | None:
    if isinstance(exc, serializers.ValidationError):
        return exc
    if isinstance(exc, MissingFernetKey):
        return FernetMissing()
    if isinstance(exc, SsnTaken):
        return serializers.ValidationError({"social_security_number": ["ssn_taken"]})
    if isinstance(exc, SsnError):
        return serializers.ValidationError({"social_security_number": list(exc.messages)})
    if isinstance(exc, DjangoValidationError):
        if getattr(exc, "error_dict", None):
            data = {
                key: [_present(str(item)) for item in values]
                for key, values in exc.message_dict.items()
            }
            return serializers.ValidationError(data)
        return serializers.ValidationError({"social_security_number": [_present(str(item)) for item in exc.messages]})
    return None


@contextmanager
def guard_ssn_write():
    try:
        yield
    except Exception as exc:
        mapped = drf_ssn_error(exc)
        if mapped is None:
            raise
        raise mapped from exc
