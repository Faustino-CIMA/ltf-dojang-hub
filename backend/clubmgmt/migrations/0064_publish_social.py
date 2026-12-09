"""Store social media consent as one tick.

A member who had allowed every former network keeps that consent. Anyone who had
refused at least one network is not marked as allowing social media.
"""

from django.db import migrations, models


def copy_social_forward(apps, schema_editor):
    MemberRecord = apps.get_model("clubmgmt", "MemberRecord")
    MemberRecord.objects.filter(
        publish_facebook=True,
        publish_instagram=True,
        publish_x=True,
        publish_tiktok=True,
    ).update(publish_social=True)


def copy_social_backward(apps, schema_editor):
    MemberRecord = apps.get_model("clubmgmt", "MemberRecord")
    MemberRecord.objects.filter(publish_social=True).update(
        publish_facebook=True,
        publish_instagram=True,
        publish_x=True,
        publish_tiktok=True,
    )


class Migration(migrations.Migration):

    dependencies = [
        ("clubmgmt", "0063_alter_membercontact_relation"),
    ]

    operations = [
        migrations.AddField(
            model_name="memberrecord",
            name="publish_social",
            field=models.BooleanField(default=False),
        ),
        migrations.RunPython(copy_social_forward, copy_social_backward),
        migrations.RemoveField(model_name="memberrecord", name="publish_facebook"),
        migrations.RemoveField(model_name="memberrecord", name="publish_instagram"),
        migrations.RemoveField(model_name="memberrecord", name="publish_tiktok"),
        migrations.RemoveField(model_name="memberrecord", name="publish_x"),
    ]
