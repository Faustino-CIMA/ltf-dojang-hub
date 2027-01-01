from django.apps import AppConfig


class DisciplinaryConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "disciplinary"
    verbose_name = "Disciplinary"

    def ready(self) -> None:
        from django.db.models.signals import post_save

        from clubmgmt.models import MemberRecord

        def _attach_ssn_key(sender, instance, **kwargs) -> None:
            from disciplinary.identity import sync_member_ssn_keys

            member = getattr(instance, "member", None)
            if member is not None:
                sync_member_ssn_keys(member)

        post_save.connect(_attach_ssn_key, sender=MemberRecord, dispatch_uid="disciplinary_attach_ssn_key")
