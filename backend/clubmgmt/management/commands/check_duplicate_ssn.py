from django.core.management.base import BaseCommand, CommandError

from collections import defaultdict

from clubmgmt.models import MemberRecord
from clubmgmt.onboarding_models import OnboardingSubmission


def _groups(rows):
    grouped = defaultdict(list)
    for pk, key in rows:
        if key:
            grouped[key].append(pk)
    return [sorted(ids) for ids in grouped.values() if len(ids) > 1]


class Command(BaseCommand):
    help = "Print duplicate social security numbers as counts and record ids. The numbers themselves are not printed."

    def handle(self, *args, **options):
        try:
            member_groups = _groups(
                MemberRecord.objects.exclude(ssn_key="").values_list("pk", "ssn_key")
            )
            enrolment_groups = _groups(
                OnboardingSubmission.objects.filter(status__in=["pending", "approved"])
                .exclude(ssn_key="")
                .values_list("pk", "ssn_key")
            )
        except RuntimeError as exc:
            raise CommandError(str(exc)) from exc
        total = len(member_groups) + len(enrolment_groups)
        self.stdout.write(f"duplicate groups: {total}")
        for index, ids in enumerate(member_groups, start=1):
            self.stdout.write(
                f"member records group {index}: count {len(ids)} ids {','.join(str(item) for item in ids)}"
            )
        for index, ids in enumerate(enrolment_groups, start=1):
            self.stdout.write(
                f"enrolments group {index}: count {len(ids)} ids {','.join(str(item) for item in ids)}"
            )
