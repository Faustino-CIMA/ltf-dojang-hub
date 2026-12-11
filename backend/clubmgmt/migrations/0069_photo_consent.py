from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("clubmgmt", "0068_onboarding_fee_flags"),
    ]

    operations = [
        migrations.AddField(
            model_name="memberrecord",
            name="photo_consent_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="memberrecord",
            name="photo_consent_version",
            field=models.CharField(blank=True, default="", max_length=64),
        ),
    ]
