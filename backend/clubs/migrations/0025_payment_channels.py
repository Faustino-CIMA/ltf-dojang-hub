from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("clubs", "0024_club_code_blank"),
    ]

    operations = [
        migrations.AddField(
            model_name="club",
            name="channel_bank_transfer",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="club",
            name="channel_card",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="club",
            name="channel_payconiq",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="club",
            name="channel_wero",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="federationprofile",
            name="channel_bank_transfer",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="federationprofile",
            name="channel_card",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="federationprofile",
            name="channel_payconiq",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="federationprofile",
            name="channel_wero",
            field=models.BooleanField(default=True),
        ),
    ]
