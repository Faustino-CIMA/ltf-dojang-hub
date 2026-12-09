"""Keep a finished transfer when the member is deleted.

The member link is cleared. The clubs, status, fee, and note stay on the row.
"""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("members", "0032_encrypt_import_snapshot"),
    ]

    operations = [
        migrations.AlterField(
            model_name="membertransfer",
            name="member",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="transfers",
                to="members.member",
            ),
        ),
    ]
