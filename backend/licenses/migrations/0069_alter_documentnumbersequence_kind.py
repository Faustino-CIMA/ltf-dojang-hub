from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("licenses", "0068_document_number_width"),
    ]

    operations = [
        migrations.AlterField(
            model_name="documentnumbersequence",
            name="kind",
            field=models.CharField(
                choices=[("invoice", "Invoice"), ("credit_note", "Credit note"), ("order", "Order")],
                max_length=20,
            ),
        ),
    ]
