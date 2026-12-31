from celery import shared_task

from .holds import auto_suspend_after_defense, reactivate_ended_suspensions
from .workflow import close_due_defenses


@shared_task
def close_disciplinary_defense_windows():
    """Close the defense window after the Luxembourg deadline day, then auto-suspend if asked."""
    closed = close_due_defenses()
    suspended = auto_suspend_after_defense()
    return {"closed": closed, "suspended": suspended}


@shared_task
def reactivate_disciplinary_suspensions():
    """Restore a suspended license after the end date or an early lift. Idempotent."""
    return reactivate_ended_suspensions()
