"""Clear stored health answers and, when asked, rewrite enrolment PDFs.

Dry run is the default refusal: with neither ``--dry-run`` nor ``--confirm``
the command writes nothing. ``--dry-run`` prints counts and ids, never names,
answers, paths, or numbers, and it does not write even when ``--confirm`` is
also present.

``python manage.py purge_health_data --confirm`` clears the stored health
fields. ``--regenerate-pdfs`` rewrites stored enrolment PDFs with the current
template, which has no health section. A row already marked regenerated is
skipped. Running the delete again prints zeros.
"""

from __future__ import annotations

import hashlib
import json

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from clubs.display_dates import format_display_date
from clubs.document_copy import resolve_document_language
from clubmgmt.models import MedicalCheckup, MemberHealthNote, MemberRecord
from clubmgmt.onboarding_models import OnboardingApplicant, OnboardingSubmission

_HEALTH_KEYS = {
    "health_codes",
    "health_none",
    "medical_summary",
    "health_consent",
    "guardian_health_codes",
    "guardian_health_none",
    "guardian_medical_summary",
    "guardian_health_consent",
}

_FOOTERS = {
    "en": "Regenerated on {day} without health data (committee decision 9 Dec 2026)",
    "fr": "Régénéré le {day} sans données de santé (décision du comité du 9 déc. 2026)",
    "de": "Neu erstellt am {day} ohne Gesundheitsdaten (Beschluss des Komitees vom 9. Dez. 2026)",
    "lb": "Regeneréiert den {day} ouni Gesondheetsdonnéeën (Décisioun vum Comité vum 9. Dez. 2026)",
}


def _has_health_key(value) -> bool:
    if isinstance(value, dict):
        return any(key in _HEALTH_KEYS or _has_health_key(item) for key, item in value.items())
    if isinstance(value, list):
        return any(_has_health_key(item) for item in value)
    return False


def _strip_health_keys(value) -> bool:
    changed = False
    if isinstance(value, dict):
        for key in list(value):
            if key in _HEALTH_KEYS:
                value.pop(key)
                changed = True
            elif _strip_health_keys(value[key]):
                changed = True
    elif isinstance(value, list):
        for item in value:
            if _strip_health_keys(item):
                changed = True
    return changed


def _audit_has_health(raw: str) -> bool:
    try:
        loaded = json.loads(raw or "{}")
    except (TypeError, ValueError):
        return False
    return isinstance(loaded, dict) and "health_consent" in loaded


def _cleared_audit(raw: str) -> str:
    loaded = json.loads(raw or "{}")
    if isinstance(loaded, dict):
        loaded.pop("health_consent", None)
    return json.dumps(loaded, separators=(",", ":"))


def _file_name(field) -> str:
    return str(getattr(field, "name", "") or "")


def field_counts() -> dict[str, int]:
    submissions = OnboardingSubmission.objects.all()
    applicants = OnboardingApplicant.objects.all()
    application_forms = 0
    audit_payloads = 0
    for row in submissions.iterator():
        if _has_health_key(row.application):
            application_forms += 1
        if _audit_has_health(row.audit_payload or ""):
            audit_payloads += 1
    storage = submissions.exclude(medico_file="").count() + applicants.exclude(medico_file="").count()
    return {
        "health notes": MemberHealthNote.objects.count(),
        "medical notes": MemberRecord.objects.exclude(medical_notes="").count(),
        "check-ups": MedicalCheckup.objects.count(),
        "submissions": submissions.exclude(health_answers="", medical_summary="", medico_file="").count(),
        "applicants": applicants.exclude(health_answers="", medical_summary="", medico_file="").count(),
        "application forms": application_forms,
        "audit payloads": audit_payloads,
        "storage files": storage,
    }


def pdf_targets() -> tuple[list[int], list[int]]:
    submissions = list(
        OnboardingSubmission.objects.exclude(pdf_file="").filter(regenerated_at__isnull=True).order_by("id").values_list("id", flat=True)
    )
    applicants = list(
        OnboardingApplicant.objects.exclude(pdf_file="").filter(regenerated_at__isnull=True).order_by("id").values_list("id", flat=True)
    )
    return submissions, applicants


def regenerated_footer(language: str) -> str:
    shown = format_display_date(timezone.localdate())
    pattern = _FOOTERS.get(language) or _FOOTERS["en"]
    return pattern.format(day=shown)


def _delete_named(field) -> int:
    name = _file_name(field)
    if not name:
        return 0
    field.storage.delete(name)
    return 1


def purge_fields() -> int:
    MemberHealthNote.objects.all().delete()
    MemberRecord.objects.exclude(medical_notes="").update(medical_notes="")
    MedicalCheckup.objects.all().delete()
    deleted = 0
    for row in OnboardingSubmission.objects.exclude(medico_file=""):
        deleted += _delete_named(row.medico_file)
        row.medico_file = ""
        row.save(update_fields=["medico_file"])
    OnboardingSubmission.objects.exclude(health_answers="", medical_summary="").update(
        health_answers="", medical_summary=""
    )
    for row in OnboardingApplicant.objects.exclude(medico_file=""):
        deleted += _delete_named(row.medico_file)
        row.medico_file = ""
        row.save(update_fields=["medico_file"])
    OnboardingApplicant.objects.exclude(health_answers="", medical_summary="").update(
        health_answers="", medical_summary=""
    )
    for row in OnboardingSubmission.objects.iterator():
        fields = []
        application = row.application if isinstance(row.application, dict) else {}
        if _strip_health_keys(application):
            row.application = application
            fields.append("application")
        raw = row.audit_payload or ""
        if _audit_has_health(raw):
            row.audit_payload = _cleared_audit(raw)
            fields.append("audit_payload")
        if fields:
            row.save(update_fields=fields)
    return deleted


def _person_for(applicant: OnboardingApplicant) -> dict:
    application = applicant.submission.application if isinstance(applicant.submission.application, dict) else {}
    if applicant.role == OnboardingApplicant.Role.GUARDIAN:
        guardian = application.get("guardian")
        return guardian if isinstance(guardian, dict) else {}
    children = [row for row in application.get("children") or [] if isinstance(row, dict)]
    if 0 <= applicant.position < len(children):
        return children[applicant.position]
    return {}


def rewrite_pdfs() -> tuple[int, int]:
    from licenses.weasyprint_adapter import write_pdf

    from clubmgmt.enrolment_pdf import enrolment_pdf_html

    written_submissions = 0
    written_applicants = 0
    now = timezone.now()
    for row in OnboardingSubmission.objects.exclude(pdf_file="").filter(regenerated_at__isnull=True).order_by("id"):
        language = resolve_document_language(club=row.club) or "en"
        html = enrolment_pdf_html(row, regenerated_line=regenerated_footer(language))
        pdf = write_pdf(html)
        if not pdf:
            raise CommandError("pdf_unavailable")
        row.store_pdf(pdf, "enrolment.pdf")
        row.pdf_sha256 = hashlib.sha256(pdf).hexdigest()
        row.regenerated_at = now
        row.save(update_fields=["pdf_file", "pdf_sha256", "regenerated_at"])
        written_submissions += 1
    for applicant in (
        OnboardingApplicant.objects.exclude(pdf_file="")
        .filter(regenerated_at__isnull=True)
        .select_related("submission", "submission__club")
        .order_by("id")
    ):
        submission = applicant.submission
        language = resolve_document_language(club=submission.club) or "en"
        html = enrolment_pdf_html(
            submission,
            _person_for(applicant),
            regenerated_line=regenerated_footer(language),
        )
        pdf = write_pdf(html)
        if not pdf:
            raise CommandError("pdf_unavailable")
        applicant.store_pdf(pdf, "enrolment.pdf")
        applicant.pdf_sha256 = hashlib.sha256(pdf).hexdigest()
        applicant.regenerated_at = now
        applicant.save(update_fields=["pdf_file", "pdf_sha256", "regenerated_at"])
        written_applicants += 1
    return written_submissions, written_applicants


class Command(BaseCommand):
    help = (
        "Clear stored health answers. Pass --dry-run to print counts only. "
        "Pass --confirm to delete. Add --regenerate-pdfs to rewrite stored enrolment PDFs. "
        "Names, answers, and file paths are not printed."
    )

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Print counts and change nothing.")
        parser.add_argument("--confirm", action="store_true", help="Clear the stored health fields.")
        parser.add_argument(
            "--regenerate-pdfs",
            action="store_true",
            help="Rewrite stored enrolment PDFs with the current template.",
        )

    def handle(self, *args, **options):
        dry_run = bool(options["dry_run"])
        confirm = bool(options["confirm"])
        if not dry_run and not confirm:
            raise CommandError("Refused. Pass --dry-run to read the counts, or --confirm to delete.")
        counts = field_counts()
        for label in (
            "health notes",
            "medical notes",
            "check-ups",
            "submissions",
            "applicants",
            "application forms",
            "audit payloads",
        ):
            self.stdout.write(f"{label}: {counts[label]}")
        if options["regenerate_pdfs"]:
            submission_ids, applicant_ids = pdf_targets()
            self.stdout.write(f"pdf submissions: {len(submission_ids)}")
            self.stdout.write(f"submission ids: {','.join(str(item) for item in submission_ids)}")
            self.stdout.write(f"pdf applicants: {len(applicant_ids)}")
            self.stdout.write(f"applicant ids: {','.join(str(item) for item in applicant_ids)}")
        if dry_run:
            self.stdout.write("storage files deleted: 0")
            self.stdout.write("dry run")
            return
        deleted = purge_fields()
        self.stdout.write(f"storage files deleted: {deleted}")
        if options["regenerate_pdfs"]:
            submissions, applicants = rewrite_pdfs()
            self.stdout.write(f"rewritten submissions: {submissions}")
            self.stdout.write(f"rewritten applicants: {applicants}")
