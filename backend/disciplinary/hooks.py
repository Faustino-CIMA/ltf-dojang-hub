"""License effects for case transitions. The case lifecycle stays in workflow.py."""

from __future__ import annotations

from .holds import (
    apply_appeal_holds,
    apply_decision_holds,
    apply_early_lift_holds,
    apply_provisional_suspension,
    apply_withdraw_holds,
)


def after_notice(case) -> None:
    if case.suspend_immediately:
        apply_provisional_suspension(case)


def after_defense_closed(case) -> None:
    return None


def after_decision(case) -> None:
    apply_decision_holds(case)


def after_appeal_decision(case) -> None:
    apply_appeal_holds(case)


def after_early_lift(case) -> None:
    apply_early_lift_holds(case)


def after_withdraw(case) -> None:
    apply_withdraw_holds(case)


def after_close(case) -> None:
    return None
