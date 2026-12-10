"""A member can be marked as competing this season."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("members", "0033_transfer_member_set_null"),
    ]

    operations = [
        migrations.AddField(
            model_name="member",
            name="is_competing",
            field=models.BooleanField(default=False),
        ),
        migrations.AlterField(
            model_name="adminnotice",
            name="kind",
            field=models.CharField(
                choices=[
                    ("picture_review", "Picture review"),
                    ("picture_rejected", "Picture rejected"),
                    ("medico_exam", "Medico exam"),
                ],
                max_length=40,
            ),
        ),
    ]
