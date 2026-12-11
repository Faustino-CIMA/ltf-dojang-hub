from django.db import migrations


def backfill(apps, schema_editor):
    Club = apps.get_model("clubs", "Club")
    Sequence = apps.get_model("clubs", "ClubCodeSequence")
    max_id = 0
    for club_id in Club.objects.values_list("id", flat=True).iterator():
        Club.objects.filter(pk=club_id).update(code=f"C{club_id:02d}")
        if club_id > max_id:
            max_id = club_id
    Sequence.objects.update_or_create(id=1, defaults={"last_value": max_id})


def rewind(apps, schema_editor):
    Club = apps.get_model("clubs", "Club")
    Sequence = apps.get_model("clubs", "ClubCodeSequence")
    Club.objects.update(code=None)
    Sequence.objects.filter(pk=1).update(last_value=0)


class Migration(migrations.Migration):
    dependencies = [
        ("clubs", "0021_club_code"),
    ]

    operations = [
        migrations.RunPython(backfill, rewind),
    ]
