"""Yearly invoice and credit-note counters.

Existing invoice and credit-note numbers are not rewritten. A draft may now
store an empty invoice number. Issued numbers stay unique.
"""

import django.db.models.deletion
from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):

    dependencies = [
        ("clubs", "0020_map_country_names_to_codes"),
        ("licenses", "0061_module_fee_maximum"),
    ]

    operations = [
        migrations.CreateModel(
            name="DocumentNumberSequence",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "kind",
                    models.CharField(
                        choices=[("invoice", "Invoice"), ("credit_note", "Credit note")],
                        max_length=20,
                    ),
                ),
                ("year", models.PositiveIntegerField()),
                ("last_value", models.PositiveIntegerField(default=0)),
                (
                    "club",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="document_number_sequences",
                        to="clubs.club",
                    ),
                ),
            ],
        ),
        migrations.AddConstraint(
            model_name="documentnumbersequence",
            constraint=models.UniqueConstraint(
                condition=Q(club__isnull=False),
                fields=("kind", "year", "club"),
                name="docnum_club_year_uniq",
            ),
        ),
        migrations.AddConstraint(
            model_name="documentnumbersequence",
            constraint=models.UniqueConstraint(
                condition=Q(club__isnull=True),
                fields=("kind", "year"),
                name="docnum_fed_year_uniq",
            ),
        ),
        migrations.AlterField(
            model_name="invoice",
            name="invoice_number",
            field=models.CharField(blank=True, default="", editable=False, max_length=20),
        ),
        migrations.AddConstraint(
            model_name="invoice",
            constraint=models.UniqueConstraint(
                condition=~Q(invoice_number=""),
                fields=("invoice_number",),
                name="inv_number_uniq",
            ),
        ),
        migrations.AlterField(
            model_name="creditnote",
            name="credit_number",
            field=models.CharField(blank=True, default="", editable=False, max_length=20, unique=True),
        ),
    ]
