"""License holds, ordering blocks, print refusal, and public verify.

One helper owns the sanction. Callers do not invent a second check.
"""

from __future__ import annotations

from datetime import date

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers

from licenses.history import log_license_status_change
from licenses.models import License

from .identity import hold_match_q, matching_member_q, member_ssn_key
from .models import DisciplinaryCase, LicenseHold

HOLD_CODE = "license_hold_active"
PRINT_CODE = "license_not_valid"
OPEN_INVESTIGATION = frozenset(
    {
        DisciplinaryCase.Status.NOTIFIED,
        DisciplinaryCase.Status.DEFENSE_OPEN,
        DisciplinaryCase.Status.DEFENSE_CLOSED,
        DisciplinaryCase.Status.DECIDED,
        DisciplinaryCase.Status.APPEAL_OPEN,
        DisciplinaryCase.Status.APPEAL_DECIDED,
    }
)
SUSPENSION_KINDS = frozenset(
    {
        LicenseHold.Kind.PROVISIONAL_SUSPENSION,
        LicenseHold.Kind.SUSPENSION,
    }
)
PRINTABLE_BLOCKED = frozenset({License.Status.SUSPENDED, License.Status.REVOKED})
OCCUPYING_STATUSES = (
    License.Status.PENDING,
    License.Status.ACTIVE,
    License.Status.SUSPENDED,
)


def luxembourg_today() -> date:
    return timezone.localdate()


def format_hold_date(value: date | None) -> str:
    if value is None:
        return ""
    return value.strftime("%d.%m.%Y")


def hold_is_open(hold: LicenseHold, today: date | None = None) -> bool:
    day = today or luxembourg_today()
    if hold.lifted_at is not None:
        return False
    if hold.starts_on and hold.starts_on > day:
        return False
    if hold.ends_on is not None and hold.ends_on < day:
        return False
    return True


def open_holds_for_member(member, today: date | None = None):
    day = today or luxembourg_today()
    if member is None:
        return LicenseHold.objects.none()
    if isinstance(member, int):
        from members.models import Member

        member = Member.objects.filter(pk=member).first()
        if member is None:
            return LicenseHold.objects.none()
    return LicenseHold.objects.filter(hold_match_q(member), lifted_at__isnull=True).filter(
        Q(starts_on__lte=day) & (Q(ends_on__isnull=True) | Q(ends_on__gte=day))
    )


def _open_ended_revocation(hold: LicenseHold) -> bool:
    if hold.kind != LicenseHold.Kind.REVOCATION:
        return False
    case = getattr(hold, "case", None)
    if case is None:
        return hold.ends_on is None
    return case.revocation_ban_mode == DisciplinaryCase.BanMode.OPEN_ENDED and hold.ends_on is None


def member_hold_block(member, today: date | None = None) -> dict | None:
    """Return the open hold block for a member, or None."""
    if member is None:
        return None
    day = today or luxembourg_today()
    hold = open_holds_for_member(member, day).select_related("case").order_by("-starts_on", "-id").first()
    if hold is None:
        return _case_block_without_hold(member, day)
    until = None if _open_ended_revocation(hold) else hold.ends_on
    return {
        "code": HOLD_CODE,
        "until": until,
        "kind": hold.kind,
        "open_ended": _open_ended_revocation(hold) or (hold.kind != LicenseHold.Kind.REVOCATION and until is None),
        "message": hold_block_message(until),
    }


def _revocation_still_blocks(case: DisciplinaryCase, today: date) -> dict | None:
    if case.decision != DisciplinaryCase.Decision.REVOCATION or case.lifted_at:
        return None
    if case.revocation_ban_mode == DisciplinaryCase.BanMode.OPEN_ENDED:
        return {
            "code": HOLD_CODE,
            "until": None,
            "kind": LicenseHold.Kind.REVOCATION,
            "open_ended": True,
            "message": hold_block_message(None),
        }
    if case.revocation_ban_until and case.revocation_ban_until >= today:
        return {
            "code": HOLD_CODE,
            "until": case.revocation_ban_until,
            "kind": LicenseHold.Kind.REVOCATION,
            "open_ended": False,
            "message": hold_block_message(case.revocation_ban_until),
        }
    return None


def _case_block_without_hold(member, today: date) -> dict | None:
    """A decided ban still blocks ordering when no license row existed to hold."""
    cases = DisciplinaryCase.objects.filter(matching_member_q(member), lifted_at__isnull=True).exclude(
        status__in={DisciplinaryCase.Status.DRAFT, DisciplinaryCase.Status.WITHDRAWN}
    )
    for case in cases:
        revocation = _revocation_still_blocks(case, today)
        if revocation is not None:
            return revocation
        if case.decision == DisciplinaryCase.Decision.SUSPENSION and case.suspension_ends_on:
            starts = case.suspension_starts_on or today
            if starts <= today <= case.suspension_ends_on:
                return {
                    "code": HOLD_CODE,
                    "until": case.suspension_ends_on,
                    "kind": LicenseHold.Kind.SUSPENSION,
                    "open_ended": False,
                    "message": hold_block_message(case.suspension_ends_on),
                }
        if case.suspend_immediately and case.decision == "" and case.status in OPEN_INVESTIGATION:
            return {
                "code": HOLD_CODE,
                "until": None,
                "kind": LicenseHold.Kind.PROVISIONAL_SUSPENSION,
                "open_ended": True,
                "message": hold_block_message(None),
            }
    return None


def hold_block_message(until: date | None) -> str:
    if until is None:
        return "This member cannot receive a new license until LTF lifts the hold."
    return (
        f"This member cannot receive a new license until {format_hold_date(until)}, "
        "or until LTF lifts the hold."
    )


def member_has_open_hold(member, today: date | None = None) -> bool:
    return member_hold_block(member, today) is not None


def refuse_if_hold(member, today: date | None = None) -> None:
    block = member_hold_block(member, today)
    if block is None:
        return
    raise serializers.ValidationError(block["message"])


def license_activation_held(license_record: License, today: date | None = None) -> bool:
    if license_record is None:
        return False
    if license_record.status in {License.Status.SUSPENDED, License.Status.REVOKED}:
        return True
    member = getattr(license_record, "member", None)
    if member is None and license_record.member_id:
        from members.models import Member

        member = Member.objects.filter(pk=license_record.member_id).first()
    return member_has_open_hold(member, today)


def license_print_blocked(license_record: License | None) -> bool:
    if license_record is None:
        return False
    return license_record.status in PRINTABLE_BLOCKED


def print_refusal_message() -> str:
    return "This license is not valid and cannot be printed."


def investigation_open_for_member(member_id: int | None) -> bool:
    if not member_id:
        return False
    from members.models import Member

    member = Member.objects.filter(pk=member_id).first()
    if member is None:
        return False
    return DisciplinaryCase.objects.filter(matching_member_q(member), status__in=OPEN_INVESTIGATION).exists()


def investigation_map(member_ids) -> dict[int, bool]:
    ids = [int(value) for value in member_ids if value]
    if not ids:
        return {}
    return {member_id: investigation_open_for_member(member_id) for member_id in ids}


def public_verify_payload(license_id) -> dict:
    """Public QR payload. Valid or not valid, year, and type name. No personal data."""
    empty = {
        "valid": False,
        "status": "not_valid",
        "year": None,
        "license_type_name": "",
    }
    try:
        pk = int(license_id)
    except (TypeError, ValueError):
        return empty
    license_record = (
        License.objects.select_related("license_type").filter(pk=pk).first()
    )
    if license_record is None:
        return empty
    today = luxembourg_today()
    status = str(license_record.status or "")
    valid = (
        status == License.Status.ACTIVE
        and license_record.start_date is not None
        and license_record.end_date is not None
        and license_record.start_date <= today <= license_record.end_date
    )
    return {
        "valid": valid,
        "status": "valid" if valid else "not_valid",
        "year": license_record.year,
        "license_type_name": getattr(license_record.license_type, "name", "") or "",
    }


def sanction_until_for_license(license_record) -> date | None:
    """Last day of an open hold on this license. No case facts."""
    payload = sanction_mark_for_license(license_record)
    if payload is None:
        return None
    return payload["until"]


def sanction_mark_for_license(license_record) -> dict | None:
    """Until date, or an open-ended ban. No case facts."""
    if license_record is None:
        return None
    holds = getattr(license_record, "holds", None)
    rows = list(holds.all()) if holds is not None else []
    today = luxembourg_today()
    open_rows = [hold for hold in rows if hold_is_open(hold, today)]
    if not open_rows:
        member = getattr(license_record, "member", None)
        block = member_hold_block(member, today) if member is not None else None
        if block is None:
            return None
        return {"until": block.get("until"), "open_ended": bool(block.get("open_ended"))}
    open_rows.sort(key=lambda hold: (hold.starts_on or today, hold.id), reverse=True)
    hold = open_rows[0]
    open_ended = _open_ended_revocation(hold)
    return {"until": None if open_ended else hold.ends_on, "open_ended": open_ended}


def _subject_licenses(member):
    return list(
        License.objects.filter(member=member).select_related("license_type", "club").order_by("-year", "-id")
    )


def _set_case_license(case: DisciplinaryCase, license_record: License | None) -> None:
    if license_record is None:
        return
    if case.license_id != license_record.id:
        case.license = license_record
        case.save(update_fields=["license"])


def _change_status(license_record: License, new_status: str, *, reason: str, actor=None) -> None:
    previous = license_record.status
    if previous == new_status:
        return
    license_record.status = new_status
    license_record.save(update_fields=["status", "updated_at"])
    log_license_status_change(
        license_record,
        status_before=previous,
        actor=actor,
        reason=reason,
        metadata={"source": "disciplinary"},
    )


def _open_hold_for_license(license_record: License, case: DisciplinaryCase) -> LicenseHold | None:
    return (
        LicenseHold.objects.filter(
            license=license_record,
            case=case,
            lifted_at__isnull=True,
        )
        .order_by("-id")
        .first()
    )


def _write_hold(
    *,
    case: DisciplinaryCase,
    license_record: License,
    kind: str,
    starts_on: date,
    ends_on: date | None,
) -> LicenseHold:
    existing = _open_hold_for_license(license_record, case)
    if existing is not None:
        existing.kind = kind
        existing.starts_on = starts_on
        existing.ends_on = ends_on
        existing.ssn_key = case.subject_ssn_key or member_ssn_key(case.subject_member)
        existing.save(update_fields=["kind", "starts_on", "ends_on", "ssn_key"])
        return existing
    return LicenseHold.objects.create(
        member=case.subject_member,
        license=license_record,
        case=case,
        kind=kind,
        ssn_key=case.subject_ssn_key or member_ssn_key(case.subject_member),
        starts_on=starts_on,
        ends_on=ends_on,
    )


def _restore_license(license_record: License, *, reason: str, actor=None, today: date | None = None) -> None:
    day = today or luxembourg_today()
    if license_record.status != License.Status.SUSPENDED:
        return
    if license_record.end_date >= day:
        _change_status(license_record, License.Status.ACTIVE, reason=reason, actor=actor)
    else:
        _change_status(license_record, License.Status.EXPIRED, reason=reason, actor=actor)


def _lift_hold(hold: LicenseHold, *, actor=None, reason: str = "") -> None:
    if hold.lifted_at is not None:
        return
    hold.lifted_at = timezone.now()
    hold.lifted_by = actor
    hold.lift_reason = (reason or "")[:255]
    hold.save(update_fields=["lifted_at", "lifted_by", "lift_reason"])


def _notify_effect(case: DisciplinaryCase, effect: str) -> None:
    from .mail import send_license_effect_notices

    send_license_effect_notices(case, effect)


@transaction.atomic
def apply_provisional_suspension(case: DisciplinaryCase, *, kind: str | None = None) -> None:
    today = luxembourg_today()
    hold_kind = kind or LicenseHold.Kind.PROVISIONAL_SUSPENSION
    chosen = None
    changed = False
    for license_record in _subject_licenses(case.subject_member):
        if license_record.status != License.Status.ACTIVE:
            continue
        _write_hold(
            case=case,
            license_record=license_record,
            kind=hold_kind,
            starts_on=today,
            ends_on=None,
        )
        _change_status(
            license_record,
            License.Status.SUSPENDED,
            reason="Disciplinary provisional suspension.",
        )
        chosen = chosen or license_record
        changed = True
    if chosen is None:
        licenses = _subject_licenses(case.subject_member)
        chosen = licenses[0] if licenses else None
        if chosen is not None:
            _write_hold(
                case=case,
                license_record=chosen,
                kind=hold_kind,
                starts_on=today,
                ends_on=None,
            )
            changed = True
    _set_case_license(case, chosen)
    if changed:
        _notify_effect(case, "suspension")


@transaction.atomic
def apply_decision_holds(case: DisciplinaryCase) -> None:
    today = luxembourg_today()
    if case.decision == DisciplinaryCase.Decision.NO_SANCTION:
        restore_member_suspensions(case, reason="Disciplinary decision: no sanction.")
        return
    if case.decision == DisciplinaryCase.Decision.SUSPENSION:
        starts = case.suspension_starts_on or today
        ends = case.suspension_ends_on
        chosen = None
        for license_record in _subject_licenses(case.subject_member):
            if license_record.status not in {License.Status.ACTIVE, License.Status.SUSPENDED}:
                continue
            _write_hold(
                case=case,
                license_record=license_record,
                kind=LicenseHold.Kind.SUSPENSION,
                starts_on=starts,
                ends_on=ends,
            )
            if starts <= today:
                _change_status(
                    license_record,
                    License.Status.SUSPENDED,
                    reason="Disciplinary suspension.",
                )
            chosen = chosen or license_record
        if chosen is None:
            licenses = _subject_licenses(case.subject_member)
            chosen = licenses[0] if licenses else None
            if chosen is not None:
                _write_hold(
                    case=case,
                    license_record=chosen,
                    kind=LicenseHold.Kind.SUSPENSION,
                    starts_on=starts,
                    ends_on=ends,
                )
        _set_case_license(case, chosen)
        _notify_effect(case, "suspension")
        return
    if case.decision == DisciplinaryCase.Decision.REVOCATION:
        until = case.revocation_ban_until
        chosen = None
        for license_record in _subject_licenses(case.subject_member):
            if license_record.status in {License.Status.EXPIRED, License.Status.REVOKED}:
                if license_record.status == License.Status.REVOKED:
                    _write_hold(
                        case=case,
                        license_record=license_record,
                        kind=LicenseHold.Kind.REVOCATION,
                        starts_on=today,
                        ends_on=until,
                    )
                    chosen = chosen or license_record
                continue
            previous_holds = LicenseHold.objects.filter(
                license=license_record, case=case, lifted_at__isnull=True
            )
            for hold in previous_holds:
                if hold.kind != LicenseHold.Kind.REVOCATION:
                    _lift_hold(hold, reason="Replaced by revocation.")
            _write_hold(
                case=case,
                license_record=license_record,
                kind=LicenseHold.Kind.REVOCATION,
                starts_on=today,
                ends_on=until,
            )
            _change_status(
                license_record,
                License.Status.REVOKED,
                reason="Disciplinary revocation.",
            )
            chosen = chosen or license_record
        if chosen is None:
            licenses = _subject_licenses(case.subject_member)
            chosen = licenses[0] if licenses else None
            if chosen is not None:
                _write_hold(
                    case=case,
                    license_record=chosen,
                    kind=LicenseHold.Kind.REVOCATION,
                    starts_on=today,
                    ends_on=until,
                )
        _set_case_license(case, chosen)
        _notify_effect(case, "revocation")


def restore_member_suspensions(case: DisciplinaryCase, *, reason: str, actor=None) -> None:
    today = luxembourg_today()
    restored = False
    holds = LicenseHold.objects.filter(case=case, lifted_at__isnull=True, kind__in=SUSPENSION_KINDS)
    for hold in holds.select_related("license"):
        _restore_license(hold.license, reason=reason, actor=actor, today=today)
        _lift_hold(hold, actor=actor, reason=reason)
        restored = True
    if restored:
        _notify_effect(case, "reactivation")


def lift_revocation_ban(case: DisciplinaryCase, *, reason: str, actor=None) -> None:
    holds = LicenseHold.objects.filter(
        case=case,
        lifted_at__isnull=True,
        kind=LicenseHold.Kind.REVOCATION,
    )
    for hold in holds:
        _lift_hold(hold, actor=actor, reason=reason)


@transaction.atomic
def apply_early_lift_holds(case: DisciplinaryCase) -> None:
    actor = case.lifted_by
    reason = str(case.lift_reason or "Sanction lifted.")
    if case.decision == DisciplinaryCase.Decision.REVOCATION:
        lift_revocation_ban(case, reason=reason, actor=actor)
        return
    restore_member_suspensions(case, reason=reason, actor=actor)


@transaction.atomic
def apply_withdraw_holds(case: DisciplinaryCase) -> None:
    if case.decision:
        return
    restore_member_suspensions(case, reason="Disciplinary case withdrawn.")


@transaction.atomic
def apply_appeal_holds(case: DisciplinaryCase) -> None:
    if case.appeal_decision == DisciplinaryCase.AppealDecision.UPHELD:
        return
    if case.appeal_decision == DisciplinaryCase.AppealDecision.OVERTURNED:
        if case.decision == DisciplinaryCase.Decision.REVOCATION or LicenseHold.objects.filter(
            case=case, kind=LicenseHold.Kind.REVOCATION, lifted_at__isnull=True
        ).exists():
            lift_revocation_ban(case, reason=str(case.appeal_decision_reason or "Appeal overturned."))
            return
        restore_member_suspensions(
            case,
            reason=str(case.appeal_decision_reason or "Appeal overturned."),
        )
        return
    if case.appeal_decision == DisciplinaryCase.AppealDecision.VARIED:
        apply_decision_holds(case)


def auto_suspend_after_defense(today: date | None = None) -> int:
    day = today or luxembourg_today()
    suspended = 0
    rows = DisciplinaryCase.objects.filter(
        auto_suspend_after_defense=True,
        defense_due_on__lt=day,
        decision="",
        lifted_at__isnull=True,
        status__in={
            DisciplinaryCase.Status.DEFENSE_CLOSED,
            DisciplinaryCase.Status.DEFENSE_OPEN,
            DisciplinaryCase.Status.NOTIFIED,
        },
    ).select_related("subject_member")
    for case in rows:
        if LicenseHold.objects.filter(case=case, lifted_at__isnull=True).exists():
            continue
        apply_provisional_suspension(case)
        suspended += 1
    return suspended


def reactivate_ended_suspensions(today: date | None = None) -> int:
    """Restore suspended licenses whose hold ended or was lifted. Idempotent."""
    day = today or luxembourg_today()
    restored = 0
    holds = LicenseHold.objects.filter(kind__in=SUSPENSION_KINDS).select_related("license", "case")
    seen_licenses: set[int] = set()
    for hold in holds:
        ended = hold.lifted_at is not None or (hold.ends_on is not None and hold.ends_on < day)
        if not ended:
            continue
        license_record = hold.license
        if license_record.id in seen_licenses:
            if hold.lifted_at is None:
                _lift_hold(hold, reason="Suspension ended.")
            continue
        seen_licenses.add(license_record.id)
        still_held = open_holds_for_member(license_record.member, day).filter(
            kind__in=SUSPENSION_KINDS
        ).exists()
        if still_held:
            if hold.lifted_at is None:
                _lift_hold(hold, reason="Suspension ended.")
            continue
        before = license_record.status
        _restore_license(license_record, reason="Disciplinary suspension ended.", today=day)
        if hold.lifted_at is None:
            _lift_hold(hold, reason="Suspension ended.")
        license_record.refresh_from_db()
        if before == License.Status.SUSPENDED and license_record.status != License.Status.SUSPENDED:
            restored += 1
            _notify_effect(hold.case, "reactivation")
    # Lift expired revocation bans so ordering is allowed. The revoked row stays revoked.
    bans = LicenseHold.objects.filter(
        kind=LicenseHold.Kind.REVOCATION,
        lifted_at__isnull=True,
        ends_on__lt=day,
        case__revocation_ban_mode=DisciplinaryCase.BanMode.FIXED,
    )
    for hold in bans:
        _lift_hold(hold, reason="Revocation ban ended.")
    return restored
