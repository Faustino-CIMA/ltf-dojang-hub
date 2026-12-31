from django.db import migrations, models


DESK_CHOICES = [
    ("ltf_finance", "LTF Finance"),
    ("ltf_admin", "LTF Admin"),
    ("club_admin", "Club Admin"),
    ("coach", "Coach"),
    ("member", "Member"),
    ("disciplinary", "Disciplinary"),
]


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0016_email_message_view"),
    ]

    operations = [
        migrations.AlterField(
            model_name="deskgrant",
            name="desk",
            field=models.CharField(choices=DESK_CHOICES, max_length=20),
        ),
        migrations.AlterField(
            model_name="deskpreference",
            name="desk",
            field=models.CharField(choices=DESK_CHOICES, max_length=20),
        ),
        migrations.AlterField(
            model_name="officedeskmap",
            name="desk",
            field=models.CharField(choices=DESK_CHOICES, max_length=20),
        ),
        migrations.RemoveConstraint(
            model_name="deskgrant",
            name="desk_grant_club_when_needed",
        ),
        migrations.AddConstraint(
            model_name="deskgrant",
            constraint=models.CheckConstraint(
                condition=(
                    models.Q(desk__in=["ltf_finance", "ltf_admin", "member", "disciplinary"])
                    | models.Q(club__isnull=False)
                    | models.Q(source="legacy")
                ),
                name="desk_grant_club_when_needed",
            ),
        ),
    ]
