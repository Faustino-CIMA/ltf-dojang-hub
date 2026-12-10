from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("members", "0035_medico_reminder_notice"),
    ]

    operations = [
        migrations.AddField(
            model_name="member",
            name="communication_language",
            field=models.CharField(blank=True, default="", max_length=8),
        ),
    ]
