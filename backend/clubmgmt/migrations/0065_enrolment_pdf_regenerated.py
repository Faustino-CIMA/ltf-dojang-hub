"""Remember when a stored enrolment PDF was rewritten without health data."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("clubmgmt", "0064_publish_social"),
    ]

    operations = [
        migrations.AddField(
            model_name="onboardingsubmission",
            name="regenerated_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="onboardingapplicant",
            name="regenerated_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
