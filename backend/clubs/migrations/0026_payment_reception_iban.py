from django.db import migrations

# The letterhead printed this IBAN when the federation profile had none.
_FEDERATION_FALLBACK_IBAN = "LU860019755547772000"


def copy_existing_ibans(apps, schema_editor):
    Club = apps.get_model("clubs", "Club")
    FederationProfile = apps.get_model("clubs", "FederationProfile")
    PaymentReception = apps.get_model("clubs", "PaymentReception")
    for club in Club.objects.exclude(iban="").iterator():
        PaymentReception.objects.create(
            club_id=club.id,
            federation=False,
            kind="bank_transfer",
            name="Bank transfer",
            enabled=True,
            show_on_invoices=True,
            is_default=True,
            sort_order=0,
            account_holder=club.name,
            iban=club.iban,
            bank_name=club.bank_name or "",
        )
    profile = FederationProfile.objects.filter(pk=1).first()
    iban = (profile.iban if profile is not None and profile.iban else "") or _FEDERATION_FALLBACK_IBAN
    holder = profile.name if profile is not None and profile.name else "Luxembourg Taekwondo Federation"
    bank_name = profile.bank_name if profile is not None else ""
    PaymentReception.objects.create(
        club=None,
        federation=True,
        kind="bank_transfer",
        name="Bank transfer",
        enabled=True,
        show_on_invoices=True,
        is_default=True,
        sort_order=0,
        account_holder=holder,
        iban=iban,
        bank_name=bank_name or "",
    )


def remove_copied_ibans(apps, schema_editor):
    PaymentReception = apps.get_model("clubs", "PaymentReception")
    PaymentReception.objects.filter(kind="bank_transfer", name="Bank transfer").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("clubs", "0025_payment_channels"),
    ]

    operations = [
        migrations.RunPython(copy_existing_ibans, remove_copied_ibans),
    ]
