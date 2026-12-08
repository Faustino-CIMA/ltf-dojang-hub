from django.db import migrations, models
from django.db.models import Q

BATCH = 200


def _backfill(apps, schema_editor):
    MemberRecord = apps.get_model("clubmgmt", "MemberRecord")
    from members.ssn_countries import SsnError
    from members.ssn_identity import normalized_ssn, ssn_hmac

    planned = {}
    last = 0
    while True:
        batch = list(
            MemberRecord.objects.exclude(social_security_number="")
            .filter(pk__gt=last)
            .order_by("pk")[:BATCH]
        )
        if not batch:
            break
        for row in batch:
            try:
                country, compact = normalized_ssn(row.social_security_country, row.social_security_number)
            except SsnError as exc:
                raise RuntimeError(
                    f"Record {row.pk} has a social security number that cannot be normalized ({exc.ssn_code}). "
                    "The number was not printed. Nothing was deleted or merged."
                ) from exc
            if compact:
                planned[row.pk] = ssn_hmac(country, compact)
        last = batch[-1].pk

    grouped = {}
    for pk, key in planned.items():
        grouped.setdefault(key, []).append(pk)
    clashes = [sorted(ids) for ids in grouped.values() if len(ids) > 1]
    if clashes:
        detail = " ".join(f"count {len(ids)} ids {','.join(str(item) for item in ids)}" for ids in clashes)
        raise RuntimeError(
            "Duplicate social security numbers exist on member records. "
            "Nothing was deleted or merged. " + detail
        )
    pks = sorted(planned)
    for start in range(0, len(pks), BATCH):
        for pk in pks[start : start + BATCH]:
            MemberRecord.objects.filter(pk=pk).update(ssn_key=planned[pk])


class Migration(migrations.Migration):

    dependencies = [
        ("clubmgmt", "0060_applicant_enrolment_pdf"),
    ]

    operations = [
        migrations.AddField(
            model_name="memberrecord",
            name="ssn_key",
            field=models.CharField(blank=True, max_length=64),
        ),
        migrations.RunPython(_backfill, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="memberrecord",
            constraint=models.UniqueConstraint(
                condition=~Q(ssn_key=""),
                fields=("ssn_key",),
                name="clubmgmt_memberrecord_one_ssn_key",
            ),
        ),
        migrations.RemoveConstraint(
            model_name="memberrecord",
            name="clubmgmt_memberrecord_one_ssn",
        ),
    ]
