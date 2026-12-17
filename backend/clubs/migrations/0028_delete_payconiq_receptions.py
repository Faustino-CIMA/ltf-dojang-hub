from django.db import migrations


def delete_payconiq_receptions(apps, schema_editor):
    PaymentReception = apps.get_model("clubs", "PaymentReception")
    PaymentReception.objects.filter(kind="payconiq").delete()


def restore_nothing(apps, schema_editor):
    """Payconiq methods are not recreated. Historical payments are untouched."""


class Migration(migrations.Migration):
    dependencies = [
        ("clubs", "0027_payment_reception_kind"),
    ]

    operations = [
        migrations.RunPython(delete_payconiq_receptions, restore_nothing),
    ]
