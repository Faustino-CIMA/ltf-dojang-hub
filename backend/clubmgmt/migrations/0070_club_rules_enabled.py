from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("clubmgmt", "0069_photo_consent"),
    ]

    operations = [
        migrations.AddField(
            model_name="clubonboardingsettings",
            name="club_rules_enabled",
            field=models.BooleanField(default=False),
        ),
    ]
