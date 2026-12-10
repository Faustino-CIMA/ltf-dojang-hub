"""Release a social security number left on an enrolment after the member is gone.

Dry run is the default. It prints counts and ids, not names or numbers.
``python manage.py clear_orphaned_ssn_keys --apply`` clears the key and the
stored number. It does not delete the enrolment or its files.

For an approved or withdrawn enrolment whose members are all gone, use
``delete_orphaned_applications`` instead. That command deletes the rows and
the files. This command is the narrower one: it only frees the number on a
form that is still kept.
"""

from django.core.management.base import BaseCommand

from clubmgmt.models import MemberRecord
from clubmgmt.onboarding_models import OnboardingApplicant, OnboardingSubmission


def orphaned_applicants():
    """Approved or closed child rows whose member link is already empty."""
    return OnboardingApplicant.objects.exclude(ssn_key="").filter(member__isnull=True).exclude(
        submission__status=OnboardingSubmission.Status.PENDING
    )


def orphaned_submissions():
    """Adult rows that still hold a number no living member has."""
    living = MemberRecord.objects.exclude(ssn_key="").values("ssn_key")
    return (
        OnboardingSubmission.objects.exclude(ssn_key="")
        .exclude(status=OnboardingSubmission.Status.PENDING)
        .exclude(ssn_key__in=living)
    )


def _ids(rows) -> list[int]:
    return list(rows.order_by("id").values_list("id", flat=True))


class Command(BaseCommand):
    help = (
        "List enrolment rows that still hold a social security number after the member is gone. "
        "Pass --apply to clear the key and the stored number. The enrolment and its files stay. "
        "To delete an approved or withdrawn enrolment that has no member left, use "
        "delete_orphaned_applications. Names and numbers are not printed."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Clear the key and the stored number. Without this flag, nothing is written.",
        )

    def handle(self, *args, **options):
        applicant_ids = _ids(orphaned_applicants())
        submission_ids = _ids(orphaned_submissions())
        self.stdout.write(f"applicants: {len(applicant_ids)}")
        self.stdout.write(f"applicant ids: {','.join(str(item) for item in applicant_ids)}")
        self.stdout.write(f"submissions: {len(submission_ids)}")
        self.stdout.write(f"submission ids: {','.join(str(item) for item in submission_ids)}")
        if not options["apply"]:
            self.stdout.write("dry run")
            return
        cleared_applicants = orphaned_applicants().filter(pk__in=applicant_ids).update(
            ssn_key="", social_security_number=""
        )
        cleared_submissions = orphaned_submissions().filter(pk__in=submission_ids).update(
            ssn_key="", social_security_number=""
        )
        self.stdout.write(f"cleared applicants: {cleared_applicants}")
        self.stdout.write(f"cleared submissions: {cleared_submissions}")
