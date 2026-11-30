from django.db import migrations, models

import clubmgmt.onboarding_models


class Migration(migrations.Migration):
    dependencies = [
        ("clubmgmt", "0049_onboarding_submission"),
    ]

    operations = [
        migrations.AddField(
            model_name="onboardingsubmission",
            name="application",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name="onboardingsubmission",
            name="photo_file",
            field=models.FileField(blank=True, upload_to=clubmgmt.onboarding_models.photo_upload),
        ),
        migrations.AddField(
            model_name="joinemailproof",
            name="used_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
