import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("clubs", "0024_club_code_blank"),
    ]

    operations = [
        migrations.CreateModel(
            name="PaymentReception",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("federation", models.BooleanField(default=False)),
                ("kind", models.CharField(max_length=20, choices=[
                    ("bank_transfer", "Bank transfer"),
                    ("wero", "Wero"),
                    ("payconiq", "Payconiq"),
                    ("paypal", "PayPal"),
                    ("card", "Card"),
                    ("cash", "Cash"),
                    ("other", "Other"),
                ])),
                ("name", models.CharField(max_length=80)),
                ("enabled", models.BooleanField(default=True)),
                ("show_on_invoices", models.BooleanField(default=True)),
                ("is_default", models.BooleanField(default=False)),
                ("sort_order", models.PositiveSmallIntegerField(default=0)),
                ("instructions", models.TextField(blank=True)),
                ("account_holder", models.CharField(blank=True, max_length=140)),
                ("iban", models.CharField(blank=True, max_length=34)),
                ("bic", models.CharField(blank=True, max_length=11)),
                ("bank_name", models.CharField(blank=True, max_length=255)),
                ("alias", models.CharField(blank=True, max_length=120)),
                ("link", models.CharField(blank=True, max_length=255)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("club", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="payment_receptions", to="clubs.club")),
            ],
            options={"ordering": ["sort_order", "id"]},
        ),
        migrations.AddConstraint(
            model_name="paymentreception",
            constraint=models.CheckConstraint(
                condition=models.Q(club__isnull=False, federation=False) | models.Q(club__isnull=True, federation=True),
                name="clubs_reception_one_owner",
            ),
        ),
        migrations.AddConstraint(
            model_name="paymentreception",
            constraint=models.UniqueConstraint(
                condition=models.Q(is_default=True, club__isnull=False),
                fields=("club",),
                name="clubs_one_default_reception_per_club",
            ),
        ),
        migrations.AddConstraint(
            model_name="paymentreception",
            constraint=models.UniqueConstraint(
                condition=models.Q(federation=True, is_default=True),
                fields=("federation",),
                name="clubs_one_default_federation_reception",
            ),
        ),
    ]
