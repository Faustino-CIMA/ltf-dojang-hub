from __future__ import annotations

from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.db import models


class MissingFernetKey(Exception):
    """Raised when a value must be encrypted and FERNET_KEYS is empty."""

    code = "fernet_missing"

    def __init__(self) -> None:
        super().__init__("Encryption key is not configured.")


def _get_fernets() -> list[Fernet]:
    keys = getattr(settings, "FERNET_KEYS", [])
    return [Fernet(key.encode("utf-8")) for key in keys if key]


def _encrypt_text(value: str) -> str:
    fernets = _get_fernets()
    if not fernets:
        raise MissingFernetKey()
    return fernets[0].encrypt(value.encode("utf-8")).decode("utf-8")


def encrypt_bytes(value: bytes) -> bytes:
    fernets = _get_fernets()
    if not fernets:
        raise MissingFernetKey()
    return fernets[0].encrypt(value)


def decrypt_bytes(value: bytes) -> bytes:
    for fernet in _get_fernets():
        try:
            return fernet.decrypt(value)
        except InvalidToken:
            continue
    return b""


def _decrypt_text(value: str) -> str:
    if not isinstance(value, str):
        return ""
    for fernet in _get_fernets():
        try:
            return fernet.decrypt(value.encode("utf-8")).decode("utf-8")
        except InvalidToken:
            continue
    return value


class EncryptedCharField(models.CharField):
    def get_prep_value(self, value: Any):
        value = super().get_prep_value(value)
        if value in (None, ""):
            return value
        fernet_list = _get_fernets()
        if not fernet_list:
            return value
        return fernet_list[0].encrypt(str(value).encode("utf-8")).decode("utf-8")

    def from_db_value(self, value, expression, connection):
        if value in (None, ""):
            return value
        return self.to_python(value)

    def to_python(self, value: Any):
        if value in (None, ""):
            return value
        if not isinstance(value, str):
            return value
        return _decrypt_text(value)


class EncryptedTextField(models.TextField):
    """Long text encrypted with the same FERNET_KEYS list. Refuses when no key is set."""

    def get_prep_value(self, value: Any):
        value = super().get_prep_value(value)
        if value in (None, ""):
            return value
        return _encrypt_text(str(value))

    def from_db_value(self, value, expression, connection):
        if value in (None, ""):
            return value
        return self.to_python(value)

    def to_python(self, value: Any):
        if value in (None, ""):
            return "" if value is None else value
        return _decrypt_text(value)
