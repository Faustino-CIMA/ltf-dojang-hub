"""One current médico-sportif digit per member. No text and no file."""

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("members", "0034_member_is_competing"),
        ("clubmgmt", "0065_enrolment_pdf_regenerated"),
    ]

    operations = [
        migrations.CreateModel(
            name="MedicoOutcome",
            fields=[
                (
                    "id",
                    models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID"),
                ),
                ("outcome", models.PositiveSmallIntegerField()),
                ("examined_on", models.DateField()),
                ("reexam_year", models.PositiveSmallIntegerField()),
                (
                    "member",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="medico_outcome",
                        to="members.member",
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(outcome__gte=0, outcome__lte=3),
                        name="clubmgmt_medico_outcome_digit",
                    ),
                ],
            },
        ),
    ]
