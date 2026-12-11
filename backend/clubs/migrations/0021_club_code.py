from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("clubs", "0020_map_country_names_to_codes"),
    ]

    operations = [
        migrations.CreateModel(
            name="ClubCodeSequence",
            fields=[
                ("id", models.PositiveSmallIntegerField(default=1, primary_key=True, serialize=False)),
                ("last_value", models.PositiveIntegerField(default=0)),
            ],
        ),
        migrations.AddField(
            model_name="club",
            name="code",
            field=models.CharField(blank=True, max_length=16, null=True, unique=True),
        ),
    ]
