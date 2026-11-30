"""Delete waiting submissions that nobody has decided."""

from datetime import timedelta

from django.utils import timezone

from .onboarding_models import OnboardingRetention, OnboardingSubmission


def purge_expired_onboarding_submissions(now=None) -> int:
    moment = now or timezone.now()
    days = OnboardingRetention.load().purge_after_days
    cutoff = moment - timedelta(days=days)
    rows = list(
        OnboardingSubmission.objects.filter(
            status=OnboardingSubmission.Status.PENDING,
            filed_at__lt=cutoff,
        )
    )
    for row in rows:
        row.delete_files()
        row.delete()
    return len(rows)
