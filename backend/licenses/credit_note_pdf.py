"""Write a credit-note PDF once. Later downloads read the stored file."""

from __future__ import annotations

import hashlib

from django.conf import settings
from django.core.files.base import ContentFile

from .models import CreditNote
from .pdf_utils import render_credit_note_pdf


def store_credit_note_pdf(note: CreditNote) -> None:
    if note.pdf_sha256 or not note.pk:
        return
    base_url = getattr(settings, "FRONTEND_BASE_URL", "") or "http://localhost"
    data = render_credit_note_pdf(note, base_url=base_url)
    if not data:
        return
    digest = hashlib.sha256(data).hexdigest()
    filename = f"{note.credit_number or note.pk}.pdf"
    note.pdf_file.save(filename, ContentFile(data), save=False)
    updated = CreditNote.objects.filter(pk=note.pk, pdf_sha256="").update(
        pdf_file=note.pdf_file.name,
        pdf_sha256=digest,
    )
    if updated:
        note.pdf_sha256 = digest
