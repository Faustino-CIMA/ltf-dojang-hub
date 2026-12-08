"""Delete waiting submissions that nobody has decided."""

from datetime import timedelta

from django.utils import timezone

from .onboarding_handoff import purge_expired_signature_handoffs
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
        for applicant in row.applicants.all():
            OnboardingApplicant = applicant.__class__
            if applicant.medico_file:
                OnboardingApplicant._delete_named(applicant.medico_file)
        row.delete()
    purge_expired_signature_handoffs(moment)
    return len(rows)
