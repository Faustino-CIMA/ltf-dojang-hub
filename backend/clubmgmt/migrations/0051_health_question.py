from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("clubmgmt", "0050_onboarding_adult"),
    ]

    operations = [
        migrations.CreateModel(
            name="HealthQuestion",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("code", models.SlugField(max_length=64, unique=True)),
                ("label_en", models.CharField(max_length=200)),
                ("label_fr", models.CharField(max_length=200)),
                ("label_de", models.CharField(max_length=200)),
                ("label_lb", models.CharField(max_length=200)),
                ("allows_note", models.BooleanField(default=False)),
                ("position", models.PositiveSmallIntegerField(default=0)),
            ],
            options={"ordering": ["position", "code"]},
        ),
    ]
