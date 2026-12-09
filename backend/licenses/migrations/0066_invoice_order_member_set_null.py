"""Keep closed invoices when a member is deleted.

The bill-to name, email, and address stay on the invoice. The member link is cleared.
"""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("members", "0032_encrypt_import_snapshot"),
        ("licenses", "0065_credit_note_pdf"),
    ]

    operations = [
        migrations.AlterField(
            model_name="invoice",
            name="member",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="invoices",
                to="members.member",
            ),
        ),
        migrations.AlterField(
            model_name="order",
            name="member",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="orders",
                to="members.member",
            ),
        ),
    ]
