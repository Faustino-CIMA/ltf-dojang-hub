from django.db import migrations

import licenses.fields


def _refuse_reverse(apps, schema_editor):
    raise RuntimeError(
        "The social security number encryption cannot be reversed. "
        "The number is not written back in the clear."
    )


class Migration(migrations.Migration):

    dependencies = [
        ("clubmgmt", "0061_member_ssn_key"),
    ]

    operations = [
        migrations.AlterField(
            model_name="memberrecord",
            name="social_security_number",
            field=licenses.fields.EncryptedTextField(blank=True),
        ),
        migrations.RunPython(migrations.RunPython.noop, _refuse_reverse),
    ]
