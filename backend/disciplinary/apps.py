from django.apps import AppConfig


def attach_ssn_key_on_member_record(sender, instance, **kwargs) -> None:
    """Keep a strong reference so the post_save receiver is not garbage-collected."""
    from disciplinary.identity import sync_member_ssn_keys

    member = getattr(instance, "member", None)
    if member is not None:
        sync_member_ssn_keys(member)


class DisciplinaryConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "disciplinary"
    verbose_name = "Disciplinary"

    def ready(self) -> None:
        from django.db.models.signals import post_save

        from clubmgmt.models import MemberRecord

        post_save.connect(
            attach_ssn_key_on_member_record,
            sender=MemberRecord,
            dispatch_uid="disciplinary_attach_ssn_key",
        )
