from django.db import migrations

import licenses.fields


def _refuse_reverse(apps, schema_editor):
    raise RuntimeError(
        "The import undo snapshot encryption cannot be reversed. "
        "A social security number is not written back in the clear."
    )


class Migration(migrations.Migration):

    dependencies = [
        ("members", "0031_clubdataimportbatch"),
    ]

    operations = [
        migrations.AlterField(
            model_name="clubdataimportbatch",
            name="snapshot",
            field=licenses.fields.EncryptedTextField(blank=True),
        ),
        migrations.RunPython(migrations.RunPython.noop, _refuse_reverse),
    ]
