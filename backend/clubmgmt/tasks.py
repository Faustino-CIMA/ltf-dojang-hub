from __future__ import annotations

import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(name="clubmgmt.tasks.purge_onboarding_submissions")
def purge_onboarding_submissions():
    """Nightly removal of waiting applications past the retention setting."""
    from clubmgmt.onboarding_purge import purge_expired_onboarding_submissions

    count = purge_expired_onboarding_submissions()
    logger.info("Purged %s waiting onboarding submissions", count)
    return count


@shared_task(name="clubmgmt.tasks.remind_medico_exams")
def remind_medico_exams():
    """1 November, 06:10 Europe/Luxembourg. Club admins only. Not members."""
    from clubmgmt.medico_reminder import notify_club_admins

    count = notify_club_admins()
    logger.info("November médico reminder sent for %s clubs", count)
    return count


@shared_task(name="clubmgmt.tasks.remind_billing_fees")
def remind_billing_fees():
    """Daily. Tell club admins once when a membership-fee reminder is due."""
    from clubmgmt.billing_reminder import notify_due_reminders

    count = notify_due_reminders()
    logger.info("Billing reminders sent for %s open fees", count)
    return count


@shared_task(name="clubmgmt.tasks.refresh_luxembourg_addresses")
def refresh_luxembourg_addresses():
    """Monthly refresh of the public CACLR address register. Keeps the old cache on failure."""
    from clubmgmt.caclr import refresh_luxembourg_register

    try:
        return refresh_luxembourg_register()
    except Exception:
        logger.exception("Luxembourg address register refresh failed")
        raise
