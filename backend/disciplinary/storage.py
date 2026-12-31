"""Encrypted private files. Same pattern as onboarding PDFs. Never a public URL."""

from __future__ import annotations

from django.core.files.base import ContentFile

from licenses.fields import decrypt_bytes, encrypt_bytes


def store_encrypted(field, name: str, data: bytes) -> None:
    field.save(name, ContentFile(encrypt_bytes(data)), save=False)


def read_encrypted(field) -> bytes:
    if not field:
        return b""
    with field.open("rb") as handle:
        return decrypt_bytes(handle.read())
