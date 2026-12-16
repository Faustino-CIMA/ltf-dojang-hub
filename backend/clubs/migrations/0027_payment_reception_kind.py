from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("clubs", "0026_payment_reception_iban"),
    ]

    operations = [
        migrations.AlterField(
            model_name="paymentreception",
            name="kind",
            field=models.CharField(
                choices=[
                    ("bank_transfer", "Bank transfer"),
                    ("wero", "Wero"),
                    ("paypal", "PayPal"),
                    ("card", "Card"),
                    ("cash", "Cash"),
                    ("other", "Other"),
                ],
                max_length=20,
            ),
        ),
    ]
