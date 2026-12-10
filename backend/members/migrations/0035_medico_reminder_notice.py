"""A November notice for club admins. It names the club, not a result."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("members", "0034_member_is_competing"),
    ]

    operations = [
        migrations.AlterField(
            model_name="adminnotice",
            name="kind",
            field=models.CharField(
                choices=[
                    ("picture_review", "Picture review"),
                    ("picture_rejected", "Picture rejected"),
                    ("medico_exam", "Medico exam"),
                    ("medico_reminder", "Medico reminder"),
                ],
                max_length=40,
            ),
        ),
    ]
