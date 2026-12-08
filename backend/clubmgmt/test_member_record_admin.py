import json
from datetime import date

from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from members.models import Member
from members.ssn_countries import luxembourg_check_digits
from members.ssn_mask import MASKED_SOCIAL_SECURITY_NUMBER

from .admin import MemberRecordAdminForm
from .models import MemberRecord

User = get_user_model()
NUMBER = "1893120105732"


def _lu(body: str) -> str:
    return body + luxembourg_check_digits(body)


class MemberRecordAdminTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_superuser(username="record-admin", password="pass12345", email="")
        self.client.force_login(self.staff)
        self.member = Member.objects.create(
            first_name="Lea",
            last_name="Keller",
            sex=Member.Sex.FEMALE,
            date_of_birth=date(1893, 12, 1),
        )
        self.record = MemberRecord.objects.create(
            member=self.member,
            social_security_number=NUMBER,
            social_security_country="LU",
            nationality_1="Luxembourg",
        )
        self.change_url = reverse("admin:clubmgmt_memberrecord_change", args=[self.record.pk])

    def _posted(self, number: str, **overrides):
        form = MemberRecordAdminForm(instance=self.record)
        data = {}
        for name in form.fields:
            value = form[name].value()
            if isinstance(value, bool):
                if value:
                    data[name] = "on"
                continue
            data[name] = "" if value is None else value
        data["social_security_number"] = number
        data.update(overrides)
        return data

    def test_the_change_form_and_the_list_hide_the_number(self):
        page = self.client.get(self.change_url)
        self.assertEqual(page.status_code, 200)
        body = page.content.decode()
        self.assertIn(MASKED_SOCIAL_SECURITY_NUMBER, body)
        self.assertNotIn(NUMBER, body)
        listing = self.client.get(reverse("admin:clubmgmt_memberrecord_changelist"))
        self.assertEqual(listing.status_code, 200)
        self.assertNotIn(NUMBER, listing.content.decode())
        from .admin import MemberRecordAdmin

        self.assertNotIn("social_security_number", MemberRecordAdmin.list_display)

    def test_a_masked_save_keeps_the_number_and_history_omits_it(self):
        saved = self.client.post(self.change_url, self._posted(MASKED_SOCIAL_SECURITY_NUMBER, nationality_1="France"))
        self.assertEqual(saved.status_code, 302, saved.content[:500] if saved.status_code != 302 else "")
        self.record.refresh_from_db()
        self.assertEqual(self.record.social_security_number, NUMBER)
        self.assertEqual(self.record.nationality_1, "France")
        history = self.client.get(reverse("admin:clubmgmt_memberrecord_history", args=[self.record.pk]))
        self.assertEqual(history.status_code, 200)
        text = history.content.decode()
        self.assertNotIn(NUMBER, text)
        for entry in LogEntry.objects.filter(object_id=str(self.record.pk)):
            dumped = json.dumps({"message": entry.change_message, "repr": entry.object_repr})
            self.assertNotIn(NUMBER, dumped)

    def test_an_invalid_or_duplicate_number_is_refused(self):
        bad = MemberRecordAdminForm(instance=self.record, data=self._posted(NUMBER[:-1] + "9"))
        self.assertFalse(bad.is_valid())
        self.assertNotIn(NUMBER, str(bad.errors))
        other = Member.objects.create(first_name="Ada", last_name="Example", sex=Member.Sex.FEMALE)
        taken = _lu("19711002130")
        MemberRecord.objects.create(member=other, social_security_number=taken, social_security_country="LU")
        duplicate = MemberRecordAdminForm(instance=self.record, data=self._posted(taken))
        self.assertFalse(duplicate.is_valid())
        self.assertIn("ssn_taken", str(duplicate.errors))
        self.assertNotIn(taken, str(duplicate.errors))
        self.record.refresh_from_db()
        self.assertEqual(self.record.social_security_number, NUMBER)
        edited = MemberRecordAdminForm(instance=self.record, data=self._posted(_lu("19900101120")))
        self.assertTrue(edited.is_valid(), edited.errors)
        edited.save()
        self.record.refresh_from_db()
        self.assertEqual(self.record.social_security_number, _lu("19900101120"))
