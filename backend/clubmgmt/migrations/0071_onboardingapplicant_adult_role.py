from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("clubmgmt", "0070_club_rules_enabled"),
    ]

    operations = [
        migrations.AlterField(
            model_name="onboardingapplicant",
            name="role",
            field=models.CharField(
                choices=[("guardian", "Guardian"), ("child", "Child"), ("adult", "Adult")],
                max_length=16,
            ),
        ),
    ]
