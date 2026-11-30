from django.db import migrations

QUESTIONS = (
    ("diabetes", "Diabetes", "Diabète", "Diabetes", "Diabetes", False, 1),
    ("epilepsy", "Epilepsy", "Épilepsie", "Epilepsie", "Epilepsie", False, 2),
    ("asthma", "Asthma", "Asthme", "Asthma", "Asthma", False, 3),
    ("heart_condition", "Heart condition", "Maladie cardiaque", "Herzerkrankung", "Häerzkrankheet", False, 4),
    ("allergy", "Allergy", "Allergie", "Allergie", "Allergie", False, 5),
    ("other", "Other", "Autre", "Andere", "Aner", True, 6),
)


def seed_questions(apps, schema_editor):
    question = apps.get_model("clubmgmt", "HealthQuestion")
    for code, en, fr, de, lb, note, position in QUESTIONS:
        question.objects.update_or_create(
            code=code,
            defaults={
                "label_en": en,
                "label_fr": fr,
                "label_de": de,
                "label_lb": lb,
                "allows_note": note,
                "position": position,
            },
        )


def unseed_questions(apps, schema_editor):
    apps.get_model("clubmgmt", "HealthQuestion").objects.filter(code__in=[row[0] for row in QUESTIONS]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("clubmgmt", "0051_health_question"),
    ]

    operations = [
        migrations.RunPython(seed_questions, unseed_questions),
    ]
