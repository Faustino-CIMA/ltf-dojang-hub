import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("clubmgmt", "0054_join_device_session"),
    ]

    operations = [
        migrations.AlterField(
            model_name="joinsignaturehandoff",
            name="rules_version",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="signature_handoffs",
                to="clubmgmt.clubrulesversion",
            ),
        ),
    ]
