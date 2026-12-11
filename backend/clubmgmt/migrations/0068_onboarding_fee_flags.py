from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("clubmgmt", "0067_medico_reminder"),
    ]

    operations = [
        migrations.AddField(
            model_name="clubonboardingsettings",
            name="show_license_fee",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="clubonboardingsettings",
            name="show_membership_fees",
            field=models.BooleanField(default=True),
        ),
    ]
