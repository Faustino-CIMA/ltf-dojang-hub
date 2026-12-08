from django.db import migrations, models
import django.db.models.deletion

import licenses.fields


class Migration(migrations.Migration):

    dependencies = [
        ("members", "0031_clubdataimportbatch"),
        ("clubmgmt", "0058_onboarding_applicant"),
    ]

    operations = [
        migrations.CreateModel(
            name="MemberHealthNote",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("health_answers", licenses.fields.EncryptedTextField(blank=True)),
                ("medical_summary", licenses.fields.EncryptedTextField(blank=True)),
                (
                    "member",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="health_note",
                        to="members.member",
                    ),
                ),
            ],
        ),
    ]
