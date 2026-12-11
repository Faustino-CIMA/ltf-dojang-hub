from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("clubs", "0023_club_code_required"),
    ]

    operations = [
        migrations.AlterField(
            model_name="club",
            name="code",
            field=models.CharField(blank=True, max_length=16, unique=True),
        ),
    ]
