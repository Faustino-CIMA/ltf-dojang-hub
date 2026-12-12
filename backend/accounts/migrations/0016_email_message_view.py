from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("clubs", "0024_club_code_blank"),
        ("accounts", "0015_close_first_login_after_sign_in"),
    ]

    operations = [
        migrations.CreateModel(
            name="EmailMessageView",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.CharField(max_length=40)),
                ("sensitive", models.BooleanField(default=False)),
                ("federation", models.BooleanField(default=False)),
                ("payload", models.JSONField(default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "club",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="email_views",
                        to="clubs.club",
                    ),
                ),
            ],
        ),
    ]
