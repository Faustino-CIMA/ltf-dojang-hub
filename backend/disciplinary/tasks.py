from celery import shared_task

from .workflow import close_due_defenses


@shared_task
def close_disciplinary_defense_windows():
    """Close the defense window after the Luxembourg deadline day. License holds stay for the next step."""
    return close_due_defenses()
