# Data migration: copy the subject member HMAC onto existing cases and holds.
# The plain social security number is not read.

from django.db import migrations

BATCH = 200


def _backfill(apps, schema_editor):
    DisciplinaryCase = apps.get_model("disciplinary", "DisciplinaryCase")
    LicenseHold = apps.get_model("disciplinary", "LicenseHold")
    MemberRecord = apps.get_model("clubmgmt", "MemberRecord")
    keys = {
        row.member_id: row.ssn_key
        for row in MemberRecord.objects.exclude(ssn_key="").only("member_id", "ssn_key")
    }
    last = 0
    while True:
        batch = list(DisciplinaryCase.objects.filter(pk__gt=last).order_by("pk")[:BATCH])
        if not batch:
            break
        for case in batch:
            key = keys.get(case.subject_member_id, "")
            if key and case.subject_ssn_key != key:
                DisciplinaryCase.objects.filter(pk=case.pk).update(subject_ssn_key=key)
        last = batch[-1].pk
    last = 0
    while True:
        batch = list(LicenseHold.objects.filter(pk__gt=last).order_by("pk")[:BATCH])
        if not batch:
            break
        for hold in batch:
            key = keys.get(hold.member_id, "")
            if not key:
                case = DisciplinaryCase.objects.filter(pk=hold.case_id).only("subject_ssn_key").first()
                key = case.subject_ssn_key if case is not None else ""
            if key and hold.ssn_key != key:
                LicenseHold.objects.filter(pk=hold.pk).update(ssn_key=key)
        last = batch[-1].pk


def _noop(apps, schema_editor):
    return None


class Migration(migrations.Migration):

    dependencies = [
        ("disciplinary", "0003_open_ended_ban_and_ssn_key"),
        ("clubmgmt", "0072_billing_reminder"),
    ]

    operations = [
        migrations.RunPython(_backfill, _noop),
    ]
