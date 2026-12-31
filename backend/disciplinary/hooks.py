"""License effects belong to the next step. This step records the case only.

Call these after a successful transition so the next pull request can write
holds, change License.status, and show the Investigation badge without
rewriting the case lifecycle.
"""

from __future__ import annotations


def after_notice(case) -> None:
    return None


def after_defense_closed(case) -> None:
    return None


def after_decision(case) -> None:
    return None


def after_appeal_decision(case) -> None:
    return None


def after_early_lift(case) -> None:
    return None


def after_withdraw(case) -> None:
    return None


def after_close(case) -> None:
    return None
