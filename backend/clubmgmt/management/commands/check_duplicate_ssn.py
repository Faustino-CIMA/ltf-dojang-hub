from django.core.management.base import BaseCommand, CommandError

from clubmgmt.models import MemberRecord
from clubmgmt.onboarding_models import OnboardingSubmission
from members.ssn_identity import duplicate_groups


class Command(BaseCommand):
    help = "Print duplicate social security numbers as counts and record ids. The numbers themselves are not printed."

    def handle(self, *args, **options):
        try:
            member_groups = duplicate_groups(MemberRecord.objects.exclude(social_security_number=""))
            enrolment_groups = duplicate_groups(
                OnboardingSubmission.objects.filter(status__in=["pending", "approved"]).exclude(social_security_number="")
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
