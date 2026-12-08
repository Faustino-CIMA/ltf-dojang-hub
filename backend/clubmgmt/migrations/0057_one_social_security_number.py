from django.db import migrations, models
from django.db.models import Q


def _refuse_duplicates(apps, schema_editor):
    MemberRecord = apps.get_model("clubmgmt", "MemberRecord")
    Submission = apps.get_model("clubmgmt", "OnboardingSubmission")
    from members.ssn_countries import SsnError
    from members.ssn_identity import duplicate_groups, normalized_ssn, ssn_hmac

    records = list(MemberRecord.objects.exclude(social_security_number=""))
    dupes = duplicate_groups(records)
    if dupes:
        detail = " ".join(f"count {len(ids)} ids {','.join(str(item) for item in ids)}" for ids in dupes)
        raise RuntimeError(
            "Duplicate social security numbers exist on member records. "
            "Nothing was deleted or merged. " + detail
        )
    for row in records:
        country, compact = normalized_ssn(row.social_security_country, row.social_security_number)
        if row.social_security_number != compact or (row.social_security_country or "") != country:
            MemberRecord.objects.filter(pk=row.pk).update(
                social_security_number=compact,
                social_security_country=country,
            )

    open_rows = list(
        Submission.objects.filter(status__in=["pending", "approved"]).exclude(social_security_number="")
    )
    keyed = []
    for row in open_rows:
        try:
            country, compact = normalized_ssn(row.ssn_country, row.social_security_number)
        except SsnError as exc:
            raise RuntimeError(
                f"Enrolment {row.pk} has a social security number that cannot be normalized ({exc.ssn_code}). "
                "The number was not printed. Nothing was deleted or merged."
            ) from exc
        if compact:
            keyed.append((row.pk, ssn_hmac(country, compact)))
    groups: dict[str, list[int]] = {}
    for pk, key in keyed:
        groups.setdefault(key, []).append(pk)
    clashes = [ids for ids in groups.values() if len(ids) > 1]
    if clashes:
        detail = " ".join(f"count {len(ids)} ids {','.join(str(item) for item in ids)}" for ids in clashes)
        raise RuntimeError(
            "Duplicate social security numbers exist on enrolment applications. "
            "Nothing was deleted or merged. " + detail
        )
    for row in Submission.objects.exclude(social_security_number=""):
        try:
            country, compact = normalized_ssn(row.ssn_country, row.social_security_number)
        except SsnError:
            continue
        if not compact:
            continue
        Submission.objects.filter(pk=row.pk).update(ssn_country=country, ssn_key=ssn_hmac(country, compact))


class Migration(migrations.Migration):

    dependencies = [
        ("clubmgmt", "0056_enrolment_pdf_withdrawn"),
    ]

    operations = [
        migrations.AddField(
            model_name="onboardingsubmission",
            name="ssn_key",
            field=models.CharField(blank=True, max_length=64),
        ),
        migrations.RunPython(_refuse_duplicates, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="memberrecord",
            constraint=models.UniqueConstraint(
                condition=~Q(social_security_number=""),
                fields=("social_security_country", "social_security_number"),
                name="clubmgmt_memberrecord_one_ssn",
            ),
        ),
        migrations.AddConstraint(
            model_name="onboardingsubmission",
            constraint=models.UniqueConstraint(
                condition=Q(status__in=["pending", "approved"]) & ~Q(ssn_key=""),
                fields=("ssn_key",),
                name="clubmgmt_submission_one_ssn",
            ),
        ),
    ]
