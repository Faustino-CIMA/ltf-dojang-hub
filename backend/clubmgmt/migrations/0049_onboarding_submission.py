from django.db import migrations, models
import django.db.models.deletion
import uuid

import clubmgmt.onboarding_models
import licenses.fields


def seed_retention(apps, schema_editor):
    retention = apps.get_model("clubmgmt", "OnboardingRetention")
    retention.objects.get_or_create(pk=1, defaults={"purge_after_days": 30})


def unseed_retention(apps, schema_editor):
    apps.get_model("clubmgmt", "OnboardingRetention").objects.filter(pk=1).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("clubmgmt", "0048_join_invite"),
    ]

    operations = [
        migrations.CreateModel(
            name="OnboardingRetention",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("purge_after_days", models.PositiveIntegerField(default=30)),
            ],
        ),
        migrations.RunPython(seed_retention, unseed_retention),
        migrations.CreateModel(
            name="OnboardingSubmission",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("storage_key", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                (
                    "status",
                    models.CharField(
                        choices=[("pending", "Pending"), ("approved", "Approved"), ("rejected", "Rejected")],
                        default="pending",
                        max_length=16,
                    ),
                ),
                ("filed_at", models.DateTimeField(auto_now_add=True)),
                ("decided_at", models.DateTimeField(blank=True, null=True)),
                ("decision_reason", models.CharField(blank=True, max_length=255)),
                ("ssn_country", models.CharField(blank=True, max_length=2)),
                ("social_security_number", licenses.fields.EncryptedTextField(blank=True)),
                ("health_answers", licenses.fields.EncryptedTextField(blank=True)),
                ("medical_summary", licenses.fields.EncryptedTextField(blank=True)),
                ("audit_payload", licenses.fields.EncryptedTextField(blank=True)),
                ("medico_file", models.FileField(blank=True, upload_to=clubmgmt.onboarding_models.medico_upload)),
                ("signature_file", models.FileField(blank=True, upload_to=clubmgmt.onboarding_models.signature_upload)),
                ("pdf_file", models.FileField(blank=True, upload_to=clubmgmt.onboarding_models.pdf_upload)),
                ("pdf_sha256", models.CharField(blank=True, max_length=64)),
                (
                    "club",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="onboarding_submissions",
                        to="clubs.club",
                    ),
                ),
            ],
            options={"ordering": ["-filed_at", "-id"]},
        ),
    ]
