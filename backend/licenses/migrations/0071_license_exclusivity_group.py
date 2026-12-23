from django.db import migrations, models
from django.db.models import Q


def backfill_exclusivity_group(apps, schema_editor):
    License = apps.get_model("licenses", "License")
    LicenseType = apps.get_model("licenses", "LicenseType")
    groups = dict(LicenseType.objects.values_list("id", "exclusivity_group"))
    for license_id, license_type_id in License.objects.values_list("id", "license_type_id"):
        License.objects.filter(pk=license_id).update(
            exclusivity_group=groups.get(license_type_id) or "primary"
        )


class Migration(migrations.Migration):

    dependencies = [
        ("licenses", "0070_module_renewal_expiry_reminder"),
    ]

    operations = [
        migrations.AddField(
            model_name="licensetype",
            name="exclusivity_group",
            field=models.CharField(blank=True, default="primary", max_length=50),
        ),
        migrations.AddField(
            model_name="license",
            name="exclusivity_group",
            field=models.CharField(blank=True, default="primary", max_length=50),
        ),
        migrations.AddField(
            model_name="historicallicense",
            name="exclusivity_group",
            field=models.CharField(blank=True, default="primary", max_length=50),
        ),
        migrations.RunPython(backfill_exclusivity_group, migrations.RunPython.noop),
        migrations.RemoveConstraint(
            model_name="license",
            name="unique_active_license_per_member",
        ),
        migrations.AddConstraint(
            model_name="license",
            constraint=models.UniqueConstraint(
                condition=Q(status="active") & ~Q(exclusivity_group=""),
                fields=("member", "exclusivity_group"),
                name="unique_active_license_per_member_group",
            ),
        ),
    ]
