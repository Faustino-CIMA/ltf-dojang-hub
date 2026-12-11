from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("licenses", "0067_print_job_item_set_null"),
    ]

    operations = [
        migrations.AlterField(
            model_name="order",
            name="order_number",
            field=models.CharField(default="", editable=False, max_length=32, unique=True),
        ),
        migrations.AlterField(
            model_name="invoice",
            name="invoice_number",
            field=models.CharField(blank=True, default="", editable=False, max_length=32),
        ),
        migrations.AlterField(
            model_name="creditnote",
            name="credit_number",
            field=models.CharField(blank=True, default="", editable=False, max_length=32),
        ),
    ]
