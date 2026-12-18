from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("clubs", "0028_delete_payconiq_receptions"),
    ]

    operations = [
        migrations.AddField(
            model_name="club",
            name="features",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name="federationprofile",
            name="features",
            field=models.JSONField(blank=True, default=dict),
        ),
    ]
