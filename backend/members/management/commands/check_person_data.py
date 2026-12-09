"""List stored person rows that fail the current name, email, phone, birth, and postal rules.

The command only reads. It prints a model, an id, and a field name. It does not print the stored value.
"""

from django.core.management.base import BaseCommand

from members.person_data import (
    dob_code,
    email_code,
    name_code,
    phone_code,
    postal_code_problem,
)


class Command(BaseCommand):
    help = "Print ids of stored person rows that fail the person data rules. Values are not printed."

    def handle(self, *args, **options):
        found = 0
        found += self._names("Member", self._members(), ("first_name", "last_name"), required=True)
        found += self._names("Member", self._members(), ("usual_name",), required=False)
        found += self._emails("Member", self._members())
        found += self._births("Member", self._members())
        found += self._names("Person", self._people(), ("first_name", "last_name"), required=True)
        found += self._contact_emails("MemberEmail", self._model("clubmgmt", "MemberEmail"))
        found += self._contact_emails("PersonEmail", self._model("clubmgmt", "PersonEmail"))
        found += self._phones("MemberPhone", self._model("clubmgmt", "MemberPhone"))
        found += self._phones("PersonPhone", self._model("clubmgmt", "PersonPhone"))
        found += self._postals("MemberAddress", self._model("clubmgmt", "MemberAddress"))
        found += self._postals("PersonAddress", self._model("clubmgmt", "PersonAddress"))
        if found == 0:
            self.stdout.write("No records fail the person data rules.")

    def _model(self, app, name):
        from django.apps import apps

        return apps.get_model(app, name)

    def _members(self):
        from members.models import Member

        return Member.all_objects.all().order_by("id")

    def _people(self):
        from clubmgmt.models import Person

        return Person.objects.all().order_by("id")

    def _names(self, label, queryset, fields, *, required: bool) -> int:
        count = 0
        for row in queryset.iterator():
            for field in fields:
                if name_code(getattr(row, field), required=required):
                    self.stdout.write(f"{label} {row.pk} {field}")
                    count += 1
        return count

    def _emails(self, label, queryset) -> int:
        count = 0
        for row in queryset.iterator():
            if email_code(row.email):
                self.stdout.write(f"{label} {row.pk} email")
                count += 1
        return count

    def _births(self, label, queryset) -> int:
        count = 0
        for row in queryset.iterator():
            if dob_code(row.date_of_birth):
                self.stdout.write(f"{label} {row.pk} date_of_birth")
                count += 1
        return count

    def _contact_emails(self, label, model) -> int:
        count = 0
        for row in model.objects.all().order_by("id").iterator():
            if email_code(row.email):
                self.stdout.write(f"{label} {row.pk} email")
                count += 1
        return count

    def _phones(self, label, model) -> int:
        count = 0
        for row in model.objects.all().order_by("id").iterator():
            if phone_code(row.number):
                self.stdout.write(f"{label} {row.pk} number")
                count += 1
        return count

    def _postals(self, label, model) -> int:
        count = 0
        for row in model.objects.all().order_by("id").iterator():
            if postal_code_problem(row.postal_code, row.country):
                self.stdout.write(f"{label} {row.pk} postal_code")
                count += 1
        return count
