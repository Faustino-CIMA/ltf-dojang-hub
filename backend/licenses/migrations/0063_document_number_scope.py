"""Let each issuer reuse INV-2026-0001.

The number is unique together with its issuer: the federation, or one club.
Existing numbers are kept and tagged with that issuer. They are not renumbered.
"""

from django.db import migrations, models
from django.db.models import Q


def _tag_scopes(apps, schema_editor):
    Invoice = apps.get_model("licenses", "Invoice")
    CreditNote = apps.get_model("licenses", "CreditNote")
    for invoice in Invoice.objects.select_related("order").iterator():
        ledger = invoice.order.ledger if invoice.order_id else "federation"
        scope = f"club-{invoice.club_id}" if ledger == "club" else "federation"
        Invoice.objects.filter(pk=invoice.pk).update(number_scope=scope)
    for note in CreditNote.objects.select_related("invoice__order").iterator():
        invoice = note.invoice
        ledger = invoice.order.ledger if invoice.order_id else "federation"
        scope = f"club-{invoice.club_id}" if ledger == "club" else "federation"
        CreditNote.objects.filter(pk=note.pk).update(number_scope=scope)


class Migration(migrations.Migration):

    dependencies = [
        ("licenses", "0062_document_number_sequence"),
    ]

    operations = [
        migrations.AddField(
            model_name="invoice",
            name="number_scope",
            field=models.CharField(blank=True, default="", max_length=40),
        ),
        migrations.AddField(
            model_name="creditnote",
            name="number_scope",
            field=models.CharField(blank=True, default="", max_length=40),
        ),
        migrations.RunPython(_tag_scopes, migrations.RunPython.noop),
        migrations.RemoveConstraint(
            model_name="invoice",
            name="inv_number_uniq",
        ),
        migrations.AddConstraint(
            model_name="invoice",
            constraint=models.UniqueConstraint(
                condition=~Q(invoice_number=""),
                fields=("number_scope", "invoice_number"),
                name="inv_scope_number_uniq",
            ),
        ),
        migrations.AlterField(
            model_name="creditnote",
            name="credit_number",
            field=models.CharField(blank=True, default="", editable=False, max_length=20),
        ),
        migrations.AddConstraint(
            model_name="creditnote",
            constraint=models.UniqueConstraint(
                condition=~Q(credit_number=""),
                fields=("number_scope", "credit_number"),
                name="cn_scope_number_uniq",
            ),
        ),
    ]
