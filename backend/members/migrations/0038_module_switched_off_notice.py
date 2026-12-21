from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("members", "0037_fee_reminder_notice"),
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
                    ("fee_reminder", "Fee reminder"),
                    ("module_switched_off", "Module switched off"),
                ],
                max_length=40,
            ),
        ),
    ]
