import io

from django.core.management import call_command
from django.test import TestCase

from accounts.models import User
from clubmgmt.models import MemberRecord
from clubs.models import Club
from members.models import Member
from members.ssn_countries import french_key, luxembourg_check_digits
from members.ssn_identity import SsnTaken, duplicate_groups, ssn_hmac


def _lu(body: str) -> str:
    return body + luxembourg_check_digits(body)


class UniqueSsnTests(TestCase):
    def setUp(self):
        owner = User.objects.create_user(username="ssn-owner", password="pass12345", role=User.Roles.LTF_ADMIN)
        self.club = Club.objects.create(name="Example Dojang", created_by=owner)
        self.number = _lu("18931201057")

    def _member(self, first: str) -> Member:
        return Member.objects.create(club=self.club, first_name=first, last_name="EXAMPLE", sex=Member.Sex.FEMALE)

    def test_spaces_dots_and_hyphens_store_one_compact_number(self):
        person = self._member("Ada")
        record = MemberRecord.objects.create(
            member=person,
            social_security_country="lu",
            social_security_number=f"{self.number[0:4]} {self.number[4:8]}.{self.number[8:11]}-{self.number[11:]}",
        )
        record.refresh_from_db()
        self.assertEqual(record.social_security_number, self.number)
        self.assertEqual(record.social_security_country, "LU")
        self.assertEqual(record.ssn_key, ssn_hmac("LU", self.number))
        self.assertNotIn(self.number, record.ssn_key)
        with self.assertRaises(SsnTaken):
            MemberRecord.objects.create(
                member=self._member("Bea"),
                social_security_country="LU",
                social_security_number=self.number,
            )
        empty = MemberRecord.objects.create(member=self._member("Cal"), social_security_number="")
        self.assertEqual(empty.ssn_key, "")
        MemberRecord.objects.create(member=self._member("Dee"), social_security_number="")
        record.social_security_number = ""
        record.save(update_fields=["social_security_number"])
        record.refresh_from_db()
        self.assertEqual(record.ssn_key, "")
        self.assertEqual(record.social_security_number, "")

    def test_the_check_command_prints_ids_and_not_the_number(self):
        MemberRecord.objects.create(
            member=self._member("Ada"),
            social_security_country="LU",
            social_security_number=self.number,
        )
        output = io.StringIO()
        call_command("check_duplicate_ssn", stdout=output)
        text = output.getvalue()
        self.assertIn("duplicate groups: 0", text)
        self.assertNotIn(self.number, text)

        class Row:
            def __init__(self, pk, country, number):
                self.pk = pk
                self.social_security_country = country
                self.social_security_number = number

        groups = duplicate_groups(
            [Row(4, "LU", self.number), Row(9, "lu", f"{self.number[0:4]} {self.number[4:]}")]
        )
        self.assertEqual(groups, [[4, 9]])
        self.assertNotIn(self.number, str(groups))

    def test_a_french_corsica_letter_is_stored_in_uppercase(self):
        body = "192052A123001"
        number = body + french_key(body)
        record = MemberRecord.objects.create(
            member=self._member("Cora"),
            social_security_country="fr",
            social_security_number=number.replace("A", "a"),
        )
        self.assertEqual(record.social_security_number, number)
        self.assertNotIn("a", record.social_security_number)
        self.assertEqual(record.ssn_key, ssn_hmac("FR", number))

    def test_backfill_sets_the_key_and_refuses_a_duplicate_without_the_number(self):
        import importlib

        from django.apps import apps

        _backfill = importlib.import_module("clubmgmt.migrations.0061_member_ssn_key")._backfill

        ada = MemberRecord.objects.create(
            member=self._member("Ada"),
            social_security_country="LU",
            social_security_number=self.number,
        )
        MemberRecord.objects.filter(pk=ada.pk).update(ssn_key="")
        _backfill(apps, None)
        ada.refresh_from_db()
        self.assertEqual(ada.social_security_number, self.number)
        self.assertEqual(ada.ssn_key, ssn_hmac("LU", self.number))

        other = _lu("19900101120")
        bea = MemberRecord.objects.create(
            member=self._member("Bea"),
            social_security_country="LU",
            social_security_number=other,
        )
        MemberRecord.objects.filter(pk__in=[ada.pk, bea.pk]).update(ssn_key="", social_security_number=self.number)
        with self.assertRaises(RuntimeError) as caught:
            _backfill(apps, None)
        message = str(caught.exception)
        self.assertNotIn(self.number, message)
        self.assertIn(str(ada.pk), message)
        self.assertIn(str(bea.pk), message)

    def test_import_save_sets_the_key(self):
        from members.club_data_import_commit import _write_record

        person = self._member("Ivo")
        _write_record(person, self.number, "LU", {"nationality_1": ""}, MemberRecord)
        record = MemberRecord.objects.get(member=person)
        self.assertEqual(record.social_security_number, self.number)
        self.assertEqual(record.ssn_key, ssn_hmac("LU", self.number))
