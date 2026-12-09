"""Store the credit-note PDF with the note.

Existing credit notes keep an empty file. New notes are written when they are issued.
"""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("licenses", "0064_refund"),
    ]

    operations = [
        migrations.AddField(
            model_name="creditnote",
            name="pdf_file",
            field=models.FileField(blank=True, upload_to="finance/credit-notes/"),
        ),
        migrations.AddField(
            model_name="creditnote",
            name="pdf_sha256",
            field=models.CharField(blank=True, max_length=64),
        ),
    ]
