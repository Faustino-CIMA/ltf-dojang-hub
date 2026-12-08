from django.db import migrations, models
import django.db.models.deletion
import uuid

import clubmgmt.onboarding_models
import licenses.fields


class Migration(migrations.Migration):

    dependencies = [
        ("clubmgmt", "0057_one_social_security_number"),
    ]

    operations = [
        migrations.CreateModel(
            name="OnboardingApplicant",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("role", models.CharField(choices=[("guardian", "Guardian"), ("child", "Child")], max_length=16)),
                ("position", models.PositiveSmallIntegerField(default=0)),
                ("storage_key", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("ssn_country", models.CharField(blank=True, max_length=2)),
                ("social_security_number", licenses.fields.EncryptedTextField(blank=True)),
                ("ssn_key", models.CharField(blank=True, max_length=64)),
                ("health_answers", licenses.fields.EncryptedTextField(blank=True)),
                ("medical_summary", licenses.fields.EncryptedTextField(blank=True)),
                (
                    "medico_file",
                    models.FileField(
                        blank=True,
                        upload_to=clubmgmt.onboarding_models.applicant_medico_upload,
                    ),
                ),
                (
                    "submission",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="applicants",
                        to="clubmgmt.onboardingsubmission",
                    ),
                ),
            ],
            options={
                "ordering": ["position", "id"],
            },
        ),
        migrations.AddConstraint(
            model_name="onboardingapplicant",
            constraint=models.UniqueConstraint(
                condition=models.Q(("ssn_key", ""), _negated=True),
                fields=("ssn_key",),
                name="clubmgmt_applicant_one_ssn",
            ),
        ),
    ]
