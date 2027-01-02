"""Case lifecycle. License status stays unchanged; hooks.py is the next-step seam."""

from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta
from pathlib import Path

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from licenses.fields import MissingFernetKey
from members.age import is_underage_member
from members.models import Member

from . import hooks
from .identity import attach_subject_ssn_key
from .mail import send_club_notice, send_decision_notice, send_reviewer_notice, send_subject_notice
from .models import (
    DisciplinaryAppeal,
    DisciplinaryCase,
    DisciplinaryCaseEvent,
    DisciplinaryDefense,
    DisciplinaryDocument,
    DisciplinaryParty,
    DisciplinarySettings,
)
from .notices import open_case_notices, refresh_club_notice, resolve_case_notices
from .recipients import notice_recipients

FILE_LIMIT = 8 * 1024 * 1024
ALLOWED_SUFFIXES = {".pdf", ".png", ".jpg", ".jpeg"}
OPEN_DEFENSE = frozenset(
    {
        DisciplinaryCase.Status.NOTIFIED,
        DisciplinaryCase.Status.DEFENSE_OPEN,
    }
)
WITHDRAWABLE = frozenset(
    {
        DisciplinaryCase.Status.DRAFT,
        DisciplinaryCase.Status.NOTIFIED,
        DisciplinaryCase.Status.DEFENSE_OPEN,
        DisciplinaryCase.Status.DEFENSE_CLOSED,
    }
)


def luxembourg_today():
    return timezone.localdate()


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _ban_mode(value) -> str:
    mode = str(value or DisciplinaryCase.BanMode.FIXED).strip() or DisciplinaryCase.BanMode.FIXED
    if mode not in DisciplinaryCase.BanMode.values:
        raise ValidationError({"revocation_ban_mode": "Choose a fixed ban or a ban until LTF lifts it."})
    return mode


def record_case_event(case: DisciplinaryCase, action: str, *, actor=None, reason: str = "") -> None:
    DisciplinaryCaseEvent.objects.create(
        case=case,
        action=action,
        actor=actor,
        reason=(reason or "")[:255],
    )
    from ops.models import OpsAuditLog

    OpsAuditLog.objects.create(
        actor=actor,
        action=f"disciplinary.{action}",
        target_type="disciplinary_case",
        target_id=str(case.pk),
        message=action,
        metadata={"case_id": case.pk, "action": action},
    )


def _days(value, field: str) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError({field: "Enter a number of days from 1 to 365."}) from exc
    if number < 1 or number > 365:
        raise ValidationError({field: "Enter a number of days from 1 to 365."})
    return number


def _parse_date(raw, field: str):
    from datetime import date

    text = str(raw or "").strip()
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise ValidationError({field: "Enter a date."}) from exc


def read_upload(upload) -> tuple[bytes, str]:
    suffix = Path(upload.name).suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise ValidationError({"file": "Upload a PDF, PNG, or JPEG."})
    if upload.size > FILE_LIMIT:
        raise ValidationError({"file": "The file is too large."})
    data = upload.read()
    if suffix == ".pdf" and not data.startswith(b"%PDF"):
        raise ValidationError({"file": "Upload a PDF, PNG, or JPEG."})
    return data, Path(upload.name).name


def store_document(case, kind: str, data: bytes, filename: str, user) -> DisciplinaryDocument:
    document = DisciplinaryDocument(case=case, kind=kind, uploaded_by=user)
    try:
        document.store_bytes(data, filename)
        document.save()
    except MissingFernetKey as exc:
        raise ValidationError({"file": "Encryption key is not configured."}) from exc
    return document


def _attach_files(case, kind: str, files, user) -> None:
    for upload in files:
        data, name = read_upload(upload)
        store_document(case, kind, data, name, user)


def _replace_kind_files(case, kind: str) -> None:
    for document in case.documents.filter(kind=kind):
        if document.file:
            document.file.delete(save=False)
        document.delete()


def create_draft(*, actor, payload: dict) -> DisciplinaryCase:
    settings_row = DisciplinarySettings.load()
    member_id = payload.get("subject_member")
    member = Member.objects.filter(pk=member_id).select_related("club", "user").first()
    if member is None:
        raise ValidationError({"subject_member": "Choose a member."})
    summary = str(payload.get("summary") or "").strip()
    if not summary:
        raise ValidationError({"summary": "Enter the facts."})
    proposed = str(payload.get("proposed_sanction") or DisciplinaryCase.ProposedSanction.NONE)
    if proposed not in DisciplinaryCase.ProposedSanction.values:
        raise ValidationError({"proposed_sanction": "Choose a proposed sanction."})
    defense_days = _days(payload.get("defense_days", settings_row.defense_days), "defense_days")
    ban_mode = _ban_mode(payload.get("revocation_ban_mode"))
    ban_days = settings_row.revocation_ban_days
    if ban_mode == DisciplinaryCase.BanMode.FIXED:
        ban_days = _days(payload.get("revocation_ban_days", settings_row.revocation_ban_days), "revocation_ban_days")
    appeal_days = _days(payload.get("appeal_days", settings_row.appeal_days), "appeal_days")
    case = DisciplinaryCase(
        subject_member=member,
        subject_club=member.club,
        opened_by=actor,
        summary=summary,
        proposed_sanction=proposed,
        suspend_immediately=bool(payload.get("suspend_immediately")),
        auto_suspend_after_defense=bool(payload.get("auto_suspend_after_defense")),
        defense_days=defense_days,
        revocation_ban_days=ban_days,
        revocation_ban_mode=ban_mode,
        appeal_days=appeal_days,
        status=DisciplinaryCase.Status.DRAFT,
    )
    case.save()
    attach_subject_ssn_key(case)
    record_case_event(case, DisciplinaryCaseEvent.Action.OPENED, actor=actor)
    DisciplinaryParty.objects.create(
        case=case,
        role=DisciplinaryParty.Role.SUBJECT,
        member=member,
        user=member.user,
    )
    DisciplinaryParty.objects.create(
        case=case,
        role=DisciplinaryParty.Role.REVIEWER,
        user=actor,
    )
    return case


def update_draft(case: DisciplinaryCase, payload: dict) -> DisciplinaryCase:
    if case.status != DisciplinaryCase.Status.DRAFT:
        raise ValidationError({"status": "Only a draft can be edited."})
    if "summary" in payload:
        summary = str(payload.get("summary") or "").strip()
        if not summary:
            raise ValidationError({"summary": "Enter the facts."})
        case.summary = summary
    if "proposed_sanction" in payload:
        proposed = str(payload.get("proposed_sanction") or "")
        if proposed not in DisciplinaryCase.ProposedSanction.values:
            raise ValidationError({"proposed_sanction": "Choose a proposed sanction."})
        case.proposed_sanction = proposed
    if "suspend_immediately" in payload:
        case.suspend_immediately = bool(payload.get("suspend_immediately"))
    if "auto_suspend_after_defense" in payload:
        case.auto_suspend_after_defense = bool(payload.get("auto_suspend_after_defense"))
    if "defense_days" in payload:
        case.defense_days = _days(payload.get("defense_days"), "defense_days")
    if "revocation_ban_mode" in payload:
        case.revocation_ban_mode = _ban_mode(payload.get("revocation_ban_mode"))
    if "revocation_ban_days" in payload and case.revocation_ban_mode == DisciplinaryCase.BanMode.FIXED:
        case.revocation_ban_days = _days(payload.get("revocation_ban_days"), "revocation_ban_days")
    if "appeal_days" in payload:
        case.appeal_days = _days(payload.get("appeal_days"), "appeal_days")
    case.save()
    return case


def _issue_token(case: DisciplinaryCase) -> str:
    token = secrets.token_urlsafe(32)
    case.response_token_hash = hash_token(token)
    return token


def send_notice(case: DisciplinaryCase, actor) -> DisciplinaryCase:
    if case.status != DisciplinaryCase.Status.DRAFT:
        raise ValidationError({"status": "Only a draft can be notified."})
    if not str(case.summary or "").strip():
        raise ValidationError({"summary": "Enter the facts."})
    today = luxembourg_today()
    settings_row = DisciplinarySettings.load()
    case.defense_due_on = today + timedelta(days=case.defense_days)
    case.notified_at = timezone.now()
    regulation = settings_row.current_regulation
    case.regulation_version = regulation
    token = _issue_token(case)
    recipients = notice_recipients(case.subject_member)
    minor = is_underage_member(case.subject_member)
    case.guardian_email_missing = bool(minor and not recipients)
    if recipients:
        case.status = DisciplinaryCase.Status.DEFENSE_OPEN
    else:
        case.status = DisciplinaryCase.Status.NOTIFIED
    case.save()
    notice_text = (
        f"Facts: {case.summary}\n"
        f"Proposed sanction: {case.proposed_sanction}\n"
        f"Defense deadline: {case.defense_due_on.strftime('%d.%m.%Y')}\n"
    )
    store_document(
        case,
        DisciplinaryDocument.Kind.NOTICE,
        notice_text.encode("utf-8"),
        "notice.txt",
        actor,
    )
    if regulation is not None and regulation.file:
        store_document(
            case,
            DisciplinaryDocument.Kind.REGULATION_SNAPSHOT,
            regulation.read_pdf(),
            f"regulation-v{regulation.version}.pdf",
            actor,
        )
    if recipients:
        send_subject_notice(case, recipients, token, minor=minor)
    if actor is not None and getattr(actor, "email", ""):
        send_reviewer_notice(case, actor.email)
    if case.subject_club_id:
        for admin in case.subject_club.admins.all():
            send_club_notice(case, admin.email)
    open_case_notices(case, include_subject=bool(recipients) and not case.guardian_email_missing)
    hooks.after_notice(case)
    return case


def defense_window_open(case: DisciplinaryCase, today=None) -> bool:
    today = today or luxembourg_today()
    if case.status not in OPEN_DEFENSE:
        return False
    if case.defense_due_on is None:
        return False
    return today <= case.defense_due_on


def appeal_window_open(case: DisciplinaryCase, today=None) -> bool:
    today = today or luxembourg_today()
    if case.status not in {DisciplinaryCase.Status.DECIDED, DisciplinaryCase.Status.APPEAL_OPEN}:
        return False
    if case.appeal_due_on is None:
        return False
    return today <= case.appeal_due_on


def submit_defense(
    case: DisciplinaryCase,
    *,
    text: str,
    files,
    actor,
    recorded_by_ltf: bool,
    on_behalf_of_minor: bool,
) -> DisciplinaryDefense:
    if recorded_by_ltf:
        if case.status not in OPEN_DEFENSE | {DisciplinaryCase.Status.DEFENSE_CLOSED}:
            raise ValidationError({"status": "A defense can be recorded while the case is waiting for one."})
    elif not defense_window_open(case):
        raise ValidationError({"status": "The defense window is closed."})
    body = str(text or "").strip()
    if not body:
        raise ValidationError({"text": "Enter the defense."})
    existing = DisciplinaryDefense.objects.filter(case=case).first()
    if existing is not None and not recorded_by_ltf:
        if existing.replacement_count >= 1:
            raise ValidationError({"text": "The defense can be replaced only once."})
        existing.replacement_count += 1
        _replace_kind_files(case, DisciplinaryDocument.Kind.DEFENSE)
    row = existing or DisciplinaryDefense(case=case)
    row.text = body
    row.submitted_by = actor
    row.submitted_at = timezone.now()
    row.on_behalf_of_minor = on_behalf_of_minor
    row.recorded_by_ltf = recorded_by_ltf
    row.save()
    _attach_files(case, DisciplinaryDocument.Kind.DEFENSE, files, actor)
    if case.status == DisciplinaryCase.Status.NOTIFIED and recorded_by_ltf:
        case.status = DisciplinaryCase.Status.DEFENSE_OPEN
        case.save(update_fields=["status"])
        refresh_club_notice(case)
    return row


def close_due_defenses(today=None) -> int:
    today = today or luxembourg_today()
    closed = 0
    rows = DisciplinaryCase.objects.filter(
        status__in=OPEN_DEFENSE,
        defense_due_on__lt=today,
    )
    for case in rows:
        case.status = DisciplinaryCase.Status.DEFENSE_CLOSED
        case.defense_closed_at = timezone.now()
        case.save(update_fields=["status", "defense_closed_at"])
        refresh_club_notice(case)
        hooks.after_defense_closed(case)
        closed += 1
    return closed


def record_decision(case: DisciplinaryCase, payload: dict, actor) -> DisciplinaryCase:
    if case.status != DisciplinaryCase.Status.DEFENSE_CLOSED:
        if defense_window_open(case):
            raise ValidationError({"status": "Wait until the defense window closes."})
        if case.status in OPEN_DEFENSE:
            close_due_defenses()
            case.refresh_from_db()
        if case.status != DisciplinaryCase.Status.DEFENSE_CLOSED:
            raise ValidationError({"status": "Record a decision after the defense closes."})
    decision = str(payload.get("decision") or "")
    if decision not in DisciplinaryCase.Decision.values:
        raise ValidationError({"decision": "Choose no sanction, a suspension, or a revocation."})
    reason = str(payload.get("decision_reason") or "").strip()
    if not reason:
        raise ValidationError({"decision_reason": "Enter the reason."})
    today = luxembourg_today()
    case.decision = decision
    case.decision_reason = reason
    case.decided_at = timezone.now()
    case.suspension_starts_on = None
    case.suspension_ends_on = None
    case.revocation_ban_until = None
    if "revocation_ban_mode" in payload:
        case.revocation_ban_mode = _ban_mode(payload.get("revocation_ban_mode"))
    if decision == DisciplinaryCase.Decision.SUSPENSION:
        starts = _parse_date(payload.get("suspension_starts_on"), "suspension_starts_on")
        ends = _parse_date(payload.get("suspension_ends_on"), "suspension_ends_on")
        if ends < starts:
            raise ValidationError({"suspension_ends_on": "The end date is before the start date."})
        case.suspension_starts_on = starts
        case.suspension_ends_on = ends
    if decision == DisciplinaryCase.Decision.REVOCATION:
        if case.revocation_ban_mode == DisciplinaryCase.BanMode.OPEN_ENDED:
            case.revocation_ban_until = None
        else:
            raw_until = payload.get("revocation_ban_until")
            if raw_until:
                case.revocation_ban_until = _parse_date(raw_until, "revocation_ban_until")
            else:
                case.revocation_ban_until = today + timedelta(days=case.revocation_ban_days)
    else:
        case.revocation_ban_mode = DisciplinaryCase.BanMode.FIXED
    case.appeal_due_on = today + timedelta(days=case.appeal_days)
    case.status = DisciplinaryCase.Status.DECIDED
    token = _issue_token(case)
    case.save()
    store_document(
        case,
        DisciplinaryDocument.Kind.DECISION,
        f"{decision}\n{reason}".encode("utf-8"),
        "decision.txt",
        actor,
    )
    recipients = notice_recipients(case.subject_member)
    if recipients:
        send_decision_notice(case, recipients, token)
    refresh_club_notice(case)
    open_case_notices(case, include_subject=bool(recipients))
    hooks.after_decision(case)
    return case


def submit_appeal(
    case: DisciplinaryCase,
    *,
    text: str,
    files,
    actor,
    recorded_by_ltf: bool,
    on_behalf_of_minor: bool,
) -> DisciplinaryAppeal:
    if recorded_by_ltf:
        if case.status not in {
            DisciplinaryCase.Status.DECIDED,
            DisciplinaryCase.Status.APPEAL_OPEN,
        }:
            raise ValidationError({"status": "An appeal can be recorded after the decision."})
        if case.appeal_due_on and luxembourg_today() > case.appeal_due_on and case.status == DisciplinaryCase.Status.DECIDED:
            raise ValidationError({"status": "The appeal window is closed."})
    elif not appeal_window_open(case):
        raise ValidationError({"status": "The appeal window is closed."})
    body = str(text or "").strip()
    if not body:
        raise ValidationError({"text": "Enter the appeal."})
    existing = DisciplinaryAppeal.objects.filter(case=case).first()
    if existing is not None and not recorded_by_ltf:
        if existing.replacement_count >= 1:
            raise ValidationError({"text": "The appeal can be replaced only once."})
        existing.replacement_count += 1
        _replace_kind_files(case, DisciplinaryDocument.Kind.APPEAL)
    row = existing or DisciplinaryAppeal(case=case)
    row.text = body
    row.submitted_by = actor
    row.submitted_at = timezone.now()
    row.on_behalf_of_minor = on_behalf_of_minor
    row.recorded_by_ltf = recorded_by_ltf
    row.save()
    _attach_files(case, DisciplinaryDocument.Kind.APPEAL, files, actor)
    case.status = DisciplinaryCase.Status.APPEAL_OPEN
    case.save(update_fields=["status"])
    refresh_club_notice(case)
    return row


def record_appeal_decision(case: DisciplinaryCase, payload: dict) -> DisciplinaryCase:
    if case.status != DisciplinaryCase.Status.APPEAL_OPEN:
        raise ValidationError({"status": "Review an appeal after it is submitted."})
    decision = str(payload.get("appeal_decision") or "")
    if decision not in DisciplinaryCase.AppealDecision.values:
        raise ValidationError({"appeal_decision": "Choose upheld, varied, or overturned."})
    reason = str(payload.get("appeal_decision_reason") or payload.get("decision_reason") or "").strip()
    if not reason:
        raise ValidationError({"appeal_decision_reason": "Enter the reason."})
    case.appeal_decision = decision
    case.appeal_decision_reason = reason
    case.appeal_decided_at = timezone.now()
    if decision == DisciplinaryCase.AppealDecision.VARIED:
        varied = str(payload.get("decision") or case.decision)
        if varied not in DisciplinaryCase.Decision.values:
            raise ValidationError({"decision": "Choose no sanction, a suspension, or a revocation."})
        case.decision = varied
        if varied == DisciplinaryCase.Decision.SUSPENSION:
            case.suspension_starts_on = _parse_date(payload.get("suspension_starts_on"), "suspension_starts_on")
            case.suspension_ends_on = _parse_date(payload.get("suspension_ends_on"), "suspension_ends_on")
            case.revocation_ban_until = None
        elif varied == DisciplinaryCase.Decision.REVOCATION:
            if "revocation_ban_mode" in payload:
                case.revocation_ban_mode = _ban_mode(payload.get("revocation_ban_mode"))
            if case.revocation_ban_mode == DisciplinaryCase.BanMode.OPEN_ENDED:
                case.revocation_ban_until = None
            else:
                raw_until = payload.get("revocation_ban_until")
                if raw_until:
                    case.revocation_ban_until = _parse_date(raw_until, "revocation_ban_until")
            case.suspension_starts_on = None
            case.suspension_ends_on = None
        else:
            case.suspension_starts_on = None
            case.suspension_ends_on = None
            case.revocation_ban_until = None
    if decision == DisciplinaryCase.AppealDecision.OVERTURNED:
        case.lifted_at = timezone.now()
        case.lift_reason = reason
    case.status = DisciplinaryCase.Status.APPEAL_DECIDED
    case.save()
    refresh_club_notice(case)
    hooks.after_appeal_decision(case)
    return case


def early_lift(case: DisciplinaryCase, reason: str, actor) -> DisciplinaryCase:
    cleaned = str(reason or "").strip()
    if not cleaned:
        raise ValidationError({"lift_reason": "Enter the reason."})
    if case.decision not in {
        DisciplinaryCase.Decision.SUSPENSION,
        DisciplinaryCase.Decision.REVOCATION,
    } and not case.suspend_immediately:
        raise ValidationError({"status": "There is no sanction to lift."})
    if case.status in {
        DisciplinaryCase.Status.DRAFT,
        DisciplinaryCase.Status.WITHDRAWN,
    }:
        raise ValidationError({"status": "This case cannot be lifted."})
    if case.status == DisciplinaryCase.Status.CLOSED and not (
        case.decision == DisciplinaryCase.Decision.REVOCATION
        and case.revocation_ban_mode == DisciplinaryCase.BanMode.OPEN_ENDED
        and not case.lifted_at
    ):
        raise ValidationError({"status": "This case cannot be lifted."})
    if case.lifted_at:
        raise ValidationError({"status": "The sanction is already lifted."})
    case.lifted_at = timezone.now()
    case.lifted_by = actor
    case.lift_reason = cleaned
    case.save(update_fields=["lifted_at", "lifted_by", "lift_reason"])
    action = (
        DisciplinaryCaseEvent.Action.BAN_CLOSED
        if case.revocation_ban_mode == DisciplinaryCase.BanMode.OPEN_ENDED
        else DisciplinaryCaseEvent.Action.LIFTED
    )
    record_case_event(case, action, actor=actor, reason=cleaned)
    hooks.after_early_lift(case)
    return case


def close_case(case: DisciplinaryCase) -> DisciplinaryCase:
    if case.status not in {DisciplinaryCase.Status.DECIDED, DisciplinaryCase.Status.APPEAL_DECIDED}:
        raise ValidationError({"status": "Close a case after the decision, or after the appeal is decided."})
    if case.status == DisciplinaryCase.Status.DECIDED and appeal_window_open(case):
        raise ValidationError({"status": "Wait until the appeal window closes, or until an appeal is decided."})
    case.status = DisciplinaryCase.Status.CLOSED
    case.closed_at = timezone.now()
    case.save(update_fields=["status", "closed_at"])
    resolve_case_notices(case)
    hooks.after_close(case)
    return case


def withdraw_case(case: DisciplinaryCase) -> DisciplinaryCase:
    if case.status not in WITHDRAWABLE:
        raise ValidationError({"status": "This case cannot be withdrawn."})
    case.status = DisciplinaryCase.Status.WITHDRAWN
    case.withdrawn_at = timezone.now()
    case.save(update_fields=["status", "withdrawn_at"])
    resolve_case_notices(case)
    hooks.after_withdraw(case)
    return case


def case_for_token(token: str) -> DisciplinaryCase | None:
    cleaned = str(token or "").strip()
    if not cleaned:
        return None
    return (
        DisciplinaryCase.objects.select_related("subject_member", "subject_club", "regulation_version")
        .prefetch_related("documents")
        .filter(response_token_hash=hash_token(cleaned))
        .exclude(status__in={DisciplinaryCase.Status.DRAFT, DisciplinaryCase.Status.WITHDRAWN})
        .first()
    )


@transaction.atomic
def create_draft_atomic(*, actor, payload, files) -> DisciplinaryCase:
    case = create_draft(actor=actor, payload=payload)
    _attach_files(case, DisciplinaryDocument.Kind.EVIDENCE, files, actor)
    return case
