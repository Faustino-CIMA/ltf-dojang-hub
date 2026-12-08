"""Signed adult enrolment PDF. Stored beside the submission, not on a public URL."""

from __future__ import annotations

import base64
import hashlib
import json
from datetime import date, datetime

from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from clubs.display_dates import format_display_date, format_display_datetime
from clubs.document_copy import enrolment_labels, resolve_document_language
from clubs.iso3166 import country_name
from clubs.models import Club
from licenses.fields import MissingFernetKey
from licenses.pdf_utils import club_pdf_header_html
from licenses.weasyprint_adapter import write_pdf

from .onboarding_models import HealthQuestion, OnboardingSubmission

SSN_MASK = "•" * 13
_SOCIAL = ("publish_facebook", "publish_instagram", "publish_x", "publish_tiktok")


class EnrolmentPdfError(Exception):
    def __init__(self, code: str, status: int = 400):
        self.code = code
        self.status = status


def can_approve_enrolment(user, club_id: int | None) -> bool:
    from .access import club_mgmt_assigned, club_mgmt_entitled, is_club_admin_of

    if not club_mgmt_entitled() or not club_mgmt_assigned(club_id):
        return False
    return is_club_admin_of(user, club_id)


def can_download_enrolment(user, club_id: int | None) -> bool:
    from accounts.desks import current_active_club, current_desk

    from .access import club_mgmt_assigned, club_mgmt_entitled

    if not user or not getattr(user, "is_authenticated", False) or club_id is None:
        return False
    if not club_mgmt_entitled() or not club_mgmt_assigned(club_id):
        return False
    if can_approve_enrolment(user, club_id):
        return True
    desk = current_desk()
    active = current_active_club()
    if desk not in (None, "coach"):
        return False
    if desk == "coach" and (active is None or int(active) != int(club_id)):
        return False
    if desk is None and getattr(user, "role", "") != "coach":
        return False
    if active is not None and int(active) != int(club_id):
        return False
    return Club.objects.filter(pk=club_id, trainers=user).exists()


def approve_adult_enrolment(submission: OnboardingSubmission) -> OnboardingSubmission:
    if submission.status != OnboardingSubmission.Status.PENDING:
        raise EnrolmentPdfError("not_pending")
    if not _is_adult(submission):
        raise EnrolmentPdfError("not_adult")
    html = enrolment_pdf_html(submission)
    pdf = write_pdf(html)
    if not pdf:
        raise EnrolmentPdfError("pdf_unavailable", 503)
    digest = hashlib.sha256(pdf).hexdigest()
    with transaction.atomic():
        locked = OnboardingSubmission.objects.select_for_update().get(pk=submission.pk)
        if locked.status != OnboardingSubmission.Status.PENDING:
            raise EnrolmentPdfError("not_pending")
        locked.status = OnboardingSubmission.Status.APPROVED
        locked.decided_at = timezone.now()
        locked.pdf_sha256 = digest
        _remember_hash(locked, digest)
        locked.store_pdf(pdf)
        locked.save()
    submission.refresh_from_db()
    return submission


def withdraw_enrolment(submission: OnboardingSubmission) -> OnboardingSubmission:
    if submission.status != OnboardingSubmission.Status.APPROVED:
        raise EnrolmentPdfError("not_approved")
    submission.status = OnboardingSubmission.Status.WITHDRAWN
    submission.save(update_fields=["status"])
    return submission


def list_enrolment_documents(user, club: Club) -> dict:
    """Names and dates only. Secrets stay on the submission."""
    can_approve = can_approve_enrolment(user, club.id)
    rows = (
        OnboardingSubmission.objects.filter(club=club)
        .only("id", "status", "filed_at", "decided_at", "application", "pdf_file")
        .order_by("-filed_at", "-id")
    )
    pending = []
    enrolments = []
    kept = {OnboardingSubmission.Status.APPROVED, OnboardingSubmission.Status.WITHDRAWN}
    for row in rows:
        application = row.application if isinstance(row.application, dict) else {}
        item = {
            "id": row.id,
            "last_name": str(application.get("last_name") or "").strip(),
            "first_name": str(application.get("first_name") or "").strip(),
            "enrolled": _lux_day(row.filed_at),
        }
        if _is_child(row) and row.status in kept:
            for applicant in row.applicants.exclude(pdf_file="").order_by("position", "id"):
                last_name, first_name = _applicant_names(application, applicant)
                enrolments.append(
                    {
                        "id": row.id,
                        "applicant": applicant.id,
                        "last_name": last_name,
                        "first_name": first_name,
                        "enrolled": item["enrolled"],
                        "approved": _lux_day(row.decided_at),
                        "status": row.status,
                    }
                )
            continue
        if row.status in kept and row.pdf_file:
            enrolments.append({**item, "approved": _lux_day(row.decided_at), "status": row.status})
        elif can_approve and row.status == OnboardingSubmission.Status.PENDING and _is_adult(row):
            pending.append(item)
        elif can_approve and row.status == OnboardingSubmission.Status.PENDING and _is_child(row):
            from .onboarding_approve import child_pending_row

            pending.append(child_pending_row(row))
    return {"can_approve": can_approve, "pending": pending, "enrolments": enrolments}


def _lux_day(value) -> str:
    if isinstance(value, datetime):
        return timezone.localtime(value).date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return ""


def enrolment_pdf_html(submission: OnboardingSubmission, person: dict | None = None, *, health_text: str = "", summary_text: str = "", pdf_sha: str = "") -> str:
    application = submission.application if isinstance(submission.application, dict) else {}
    language = resolve_document_language(club=submission.club)
    labels = enrolment_labels(language)
    subject = person if person is not None else application
    last_name = str(subject.get("last_name") or "").strip()
    first_name = str(subject.get("first_name") or "").strip()
    born = _born(subject.get("date_of_birth"))
    health = _json_object(health_text if person is not None else submission.health_answers)
    summary = (summary_text if person is not None else str(submission.medical_summary or "")).strip()
    audit = _json_object(submission.audit_payload)
    codes = health.get("codes") if isinstance(health.get("codes"), list) else []
    questions = {
        row.code: row
        for row in HealthQuestion.objects.filter(code__in=[str(code) for code in codes])
    }
    health_lines = []
    for code in codes:
        row = questions.get(str(code))
        health_lines.append(_question_label(row, language) if row is not None else str(code))
    signature = b""
    try:
        signature = submission.read_signature()
    except MissingFernetKey:
        raise
    except Exception:
        signature = b""
    signature_uri = ""
    if signature:
        signature_uri = "data:image/png;base64," + base64.b64encode(signature).decode("ascii")
    signer = str(audit.get("signer_name") or f"{last_name} {first_name}").strip()
    return render_to_string(
        "clubmgmt/enrolment_pdf.html",
        {
            "labels": labels,
            "header_html": club_pdf_header_html(submission.club),
            "person_name": " ".join(part for part in (last_name.upper(), first_name) if part),
            "born": format_display_date(born),
            "sex": labels["sex_f"] if str(subject.get("sex") or "").upper() == "F" else labels["sex_m"],
            "nationality": country_name(subject.get("nationality"), language),
            "email": str(audit.get("email") or application.get("email") or ""),
            "address": _address(application.get("address")),
            "phones": _phones(application.get("phones")) or str((application.get("guardian") or {}).get("mobile") or ""),
            "ssn_mask": SSN_MASK,
            "publication": _publication_rows(subject.get("publication"), labels),
            "health_none": bool(health.get("none")),
            "health_lines": health_lines,
            "summary": summary,
            "signer_name": signer,
            "signature_uri": signature_uri,
            "signed_at": format_display_datetime(_signed_at(audit)),
            "audit_email": str(audit.get("email") or application.get("email") or ""),
            "rules_id": _rules_id(submission),
            "rules_sha": _rules_sha(submission),
            "pdf_sha": pdf_sha,
        },
    )


def _applicant_names(application: dict, applicant) -> tuple[str, str]:
    if applicant.role == "guardian":
        guardian = application.get("guardian") if isinstance(application.get("guardian"), dict) else {}
        return str(guardian.get("last_name") or ""), str(guardian.get("first_name") or "")
    children = [row for row in application.get("children") or [] if isinstance(row, dict)]
    if 0 <= applicant.position < len(children):
        row = children[applicant.position]
        return str(row.get("last_name") or ""), str(row.get("first_name") or "")
    return "", ""


def _rules_id(submission: OnboardingSubmission) -> str:
    from .onboarding_models import ClubRulesVersion

    row = ClubRulesVersion.objects.filter(club_id=submission.club_id, is_current=True).order_by("-id").first()
    return str(row.id) if row is not None else ""


def _rules_sha(submission: OnboardingSubmission) -> str:
    from .onboarding_models import ClubRulesVersion

    row = ClubRulesVersion.objects.filter(club_id=submission.club_id, is_current=True).order_by("-id").first()
    return str(row.sha256 or "") if row is not None else ""


def _is_child(submission: OnboardingSubmission) -> bool:
    application = submission.application if isinstance(submission.application, dict) else {}
    return application.get("kind") == "child"


def _is_adult(submission: OnboardingSubmission) -> bool:
    application = submission.application if isinstance(submission.application, dict) else {}
    if application.get("kind") == "child" or application.get("children"):
        return False
    born = _born(application.get("date_of_birth"))
    if born is None:
        return False
    today = timezone.localdate()
    years = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
    return years >= 18


def _born(value) -> date | None:
    try:
        return date.fromisoformat(str(value or "")[:10])
    except ValueError:
        return None


def _json_object(value) -> dict:
    if isinstance(value, dict):
        return value
    try:
        loaded = json.loads(value or "{}")
    except (TypeError, ValueError):
        return {}
    return loaded if isinstance(loaded, dict) else {}


def _question_label(row: HealthQuestion, language: str) -> str:
    return str(getattr(row, f"label_{language}", "") or row.label_en or row.code)


def _address(value) -> str:
    if not isinstance(value, dict):
        return ""
    parts = [
        str(value.get("house_number") or "").strip(),
        str(value.get("street") or "").strip(),
        str(value.get("postal_code") or "").strip(),
        str(value.get("locality") or "").strip(),
    ]
    return ", ".join(part for part in parts if part)


def _phones(value) -> str:
    if not isinstance(value, list):
        return ""
    numbers = []
    for row in value:
        if isinstance(row, dict) and str(row.get("number") or "").strip():
            numbers.append(str(row["number"]).strip())
    return ", ".join(numbers)


def _publication_rows(raw, labels: dict) -> list[dict]:
    flags = raw if isinstance(raw, dict) else {}
    if any(field in flags for field in _SOCIAL):
        social = all(bool(flags.get(field)) for field in _SOCIAL)
    else:
        social = bool(flags.get("publish_social"))
    rows = [
        ("social", social),
        ("web", bool(flags.get("publish_webpage"))),
        ("print", bool(flags.get("publish_print"))),
    ]
    yes = labels["yes"]
    no = labels["no"]
    return [{"label": labels[key], "value": yes if allowed else no} for key, allowed in rows]


def _signed_at(audit: dict) -> datetime:
    parsed = parse_datetime(str(audit.get("signed_at") or ""))
    if parsed is None:
        return timezone.now()
    if timezone.is_naive(parsed):
        return timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


def _remember_hash(submission: OnboardingSubmission, digest: str) -> None:
    audit = _json_object(submission.audit_payload)
    audit["pdf_sha256"] = digest
    submission.audit_payload = json.dumps(audit, separators=(",", ":"))
