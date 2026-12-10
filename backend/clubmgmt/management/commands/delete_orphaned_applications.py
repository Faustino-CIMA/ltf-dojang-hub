"""Delete approved or withdrawn enrolments whose members are already gone.

Dry run is the default. It prints counts and ids, not names or numbers.
``python manage.py delete_orphaned_applications --apply`` deletes those rows
and their files. Running it again deletes nothing further.

A form that still has an applicant linked to a living member is kept, including
its shared PDF. Only the orphaned applicant row on that form is removed.
"""

from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand
from django.db.models import Exists, OuterRef

from clubmgmt.models import MemberRecord
from clubmgmt.onboarding_models import OnboardingApplicant, OnboardingSubmission

_ORPHAN_STATUS = (
    OnboardingSubmission.Status.APPROVED,
    OnboardingSubmission.Status.WITHDRAWN,
)
_APPLICANT_FILES = ("medico_file", "pdf_file")
_SUBMISSION_FILES = ("medico_file", "signature_file", "photo_file", "pdf_file")


def orphaned_applicants():
    """Applicant rows on an approved or withdrawn form with no member left."""
    return OnboardingApplicant.objects.filter(
        member__isnull=True,
        submission__status__in=_ORPHAN_STATUS,
    )


def orphaned_submissions():
    """Forms with no applicant still linked to a living member."""
    living = OnboardingApplicant.objects.filter(
        submission_id=OuterRef("pk"),
        member__isnull=False,
    )
    return OnboardingSubmission.objects.filter(status__in=_ORPHAN_STATUS).exclude(Exists(living))


def _ids(rows) -> list[int]:
    return list(rows.order_by("id").values_list("id", flat=True))


def _names(row, fields: tuple[str, ...]) -> list[str]:
    found = []
    for field_name in fields:
        field = getattr(row, field_name, None)
        name = getattr(field, "name", "") if field else ""
        if name:
            found.append(str(name))
    return found


class Command(BaseCommand):
    help = (
        "List approved or withdrawn enrolments whose members are gone. "
        "Pass --apply to delete those rows and their files. Names and numbers are not printed."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Delete the rows and their files. Without this flag, nothing is written.",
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
        for applicant in orphaned_applicants().exclude(submission_id__in=submission_ids):
            for name in _names(applicant, _APPLICANT_FILES):
                default_storage.delete(name)
            applicant.delete()
        living_keys = MemberRecord.objects.exclude(ssn_key="").values("ssn_key")
        OnboardingSubmission.objects.filter(status__in=_ORPHAN_STATUS).exclude(pk__in=submission_ids).exclude(
            ssn_key=""
        ).exclude(ssn_key__in=living_keys).update(ssn_key="", social_security_number="")
        for submission in OnboardingSubmission.objects.filter(pk__in=submission_ids).prefetch_related("applicants"):
            for applicant in submission.applicants.all():
                for name in _names(applicant, _APPLICANT_FILES):
                    default_storage.delete(name)
            for name in _names(submission, _SUBMISSION_FILES):
                default_storage.delete(name)
            submission.delete()
        self.stdout.write(f"deleted applicants: {len(applicant_ids)}")
        self.stdout.write(f"deleted submissions: {len(submission_ids)}")
