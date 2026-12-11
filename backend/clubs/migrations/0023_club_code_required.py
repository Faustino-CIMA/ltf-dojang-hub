from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("clubs", "0022_club_code_backfill"),
    ]

    operations = [
        migrations.AlterField(
            model_name="club",
            name="code",
            field=models.CharField(max_length=16, unique=True),
        ),
    ]
