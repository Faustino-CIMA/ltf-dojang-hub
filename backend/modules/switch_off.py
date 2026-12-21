"""One place for a club module that an admin switched off."""

from __future__ import annotations

from django.utils import timezone

from .models import ClubModuleAssignment
from .registry import canonical_module_id, get_spec


def admin_display_name(user) -> str:
    if user is None:
        return ""
    name = f"{getattr(user, 'last_name', '')} {getattr(user, 'first_name', '')}".strip()
    return name or user.get_username()


def assignment_for(club_id: int, module_id: str) -> ClubModuleAssignment | None:
    module_id = canonical_module_id(module_id)
    return (
        ClubModuleAssignment.objects.filter(club_id=club_id, module_id=module_id)
        .select_related("disabled_by")
        .first()
    )


def is_switched_off(club_id: int, module_id: str) -> bool:
    row = assignment_for(club_id, module_id)
    return bool(row is not None and not row.enabled)


def switch_off_fields(club_id: int, module_id: str, *, include_who: bool) -> dict:
    row = assignment_for(club_id, module_id)
    switched = bool(row is not None and not row.enabled)
    payload = {
        "switched_off": switched,
        "switched_off_reason": row.disabled_reason if switched and row is not None else "",
        "switched_off_at": row.disabled_at.isoformat() if switched and row is not None and row.disabled_at else None,
    }
    if include_who:
        payload["switched_off_by"] = admin_display_name(row.disabled_by) if switched and row is not None else ""
    return payload


def mark_disabled(assignment: ClubModuleAssignment, *, reason: str, user=None) -> ClubModuleAssignment:
    assignment.enabled = False
    assignment.disabled_reason = reason
    assignment.disabled_at = timezone.now()
    assignment.disabled_by = user if getattr(user, "is_authenticated", False) else None
    assignment.assigned_by = assignment.disabled_by
    assignment.save(
        update_fields=["enabled", "disabled_reason", "disabled_at", "disabled_by", "assigned_by", "assigned_at"]
    )
    _sync_purchases(assignment.club_id, assignment.module_id, switched_off=True)
    _open_notice(assignment)
    return assignment


def mark_enabled(assignment: ClubModuleAssignment, *, user=None) -> ClubModuleAssignment:
    assignment.enabled = True
    assignment.disabled_reason = ""
    assignment.disabled_at = None
    assignment.disabled_by = None
    assignment.assigned_by = user if getattr(user, "is_authenticated", False) else None
    assignment.save(
        update_fields=["enabled", "disabled_reason", "disabled_at", "disabled_by", "assigned_by", "assigned_at"]
    )
    _sync_purchases(assignment.club_id, assignment.module_id, switched_off=False)
    _resolve_notice(assignment.club_id, assignment.module_id)
    return assignment


def _sync_purchases(club_id: int, module_id: str, *, switched_off: bool) -> None:
    from licenses.models import ModulePurchase

    module_id = canonical_module_id(module_id)
    purchases = ModulePurchase.objects.filter(club_id=club_id).exclude(status=ModulePurchase.Status.CANCELLED)
    for purchase in purchases:
        module_ids = [canonical_module_id(str(item)) for item in (purchase.module_ids or [])]
        if module_id not in module_ids:
            continue
        if switched_off:
            if purchase.switched_off_at is None and all(is_switched_off(club_id, item) for item in module_ids):
                purchase.switched_off_at = timezone.now()
                purchase.save(update_fields=["switched_off_at", "updated_at"])
        elif purchase.switched_off_at is not None and purchase.status == ModulePurchase.Status.ACTIVE:
            purchase.switched_off_at = None
            purchase.save(update_fields=["switched_off_at", "updated_at"])


def _open_notice(assignment: ClubModuleAssignment) -> None:
    from members.models import AdminNotice

    spec = get_spec(assignment.module_id)
    label = spec.label if spec is not None else assignment.module_id
    AdminNotice.objects.filter(
        club_id=assignment.club_id,
        kind=AdminNotice.Kind.MODULE_SWITCHED_OFF,
        decision=assignment.module_id,
        resolved_at__isnull=True,
    ).update(resolved_at=timezone.now())
    AdminNotice.objects.create(
        kind=AdminNotice.Kind.MODULE_SWITCHED_OFF,
        club_id=assignment.club_id,
        decision=assignment.module_id,
        reason=f"{label}: {assignment.disabled_reason}".strip(),
    )


def _resolve_notice(club_id: int, module_id: str) -> None:
    from members.models import AdminNotice

    AdminNotice.objects.filter(
        club_id=club_id,
        kind=AdminNotice.Kind.MODULE_SWITCHED_OFF,
        decision=canonical_module_id(module_id),
        resolved_at__isnull=True,
    ).update(resolved_at=timezone.now())
