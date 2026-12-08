import django.db.models.deletion
from django.db import migrations, models

import clubmgmt.onboarding_models


class Migration(migrations.Migration):

    dependencies = [
        ("members", "0031_clubdataimportbatch"),
        ("clubmgmt", "0059_member_health_note"),
    ]

    operations = [
        migrations.AddField(
            model_name="onboardingapplicant",
            name="member",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="enrolment_files",
                to="members.member",
            ),
        ),
        migrations.AddField(
            model_name="onboardingapplicant",
            name="pdf_file",
            field=models.FileField(blank=True, upload_to=clubmgmt.onboarding_models.applicant_pdf_upload),
        ),
        migrations.AddField(
            model_name="onboardingapplicant",
            name="pdf_sha256",
            field=models.CharField(blank=True, max_length=64),
        ),
    ]
