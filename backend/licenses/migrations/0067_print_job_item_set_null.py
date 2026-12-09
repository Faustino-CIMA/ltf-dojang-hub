"""Keep a print line when the member or the licence is deleted.

The member and licence links are cleared. The print job, status, quantity, and slot stay.
"""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("licenses", "0066_invoice_order_member_set_null"),
        ("members", "0033_transfer_member_set_null"),
    ]

    operations = [
        migrations.AlterField(
            model_name="printjobitem",
            name="license",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="print_job_items",
                to="licenses.license",
            ),
        ),
        migrations.AlterField(
            model_name="printjobitem",
            name="member",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="print_job_items",
                to="members.member",
            ),
        ),
    ]
