import io
from datetime import date

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from clubmgmt.models import MemberAddress, MemberEmail, MemberPhone, Person
from clubs.models import Club
from members.club_data_import import check_upload
from members.club_data_import_commit import _status_ok
from members.models import Member
from members.person_data import (
    dob_code,
    email_code,
    name_code,
    phone_code,
    postal_code_problem,
)


class PersonDataRuleTests(TestCase):
    def test_names_allow_letters_accents_hyphen_apostrophe_and_initials(self):
        for value in ("Müller", "Jean-Luc", "O'Brien", "D’Artagnan", "J. R.", "St."):
            self.assertIsNone(name_code(value), value)

    def test_an_email_in_a_name_is_refused(self):
        self.assertEqual(name_code("ada@example.test"), "name_looks_like_email")
        self.assertEqual(name_code("ada@"), "name_looks_like_email")

    def test_digits_urls_and_a_leading_dot_are_refused(self):
        self.assertEqual(name_code("Ada2"), "name_invalid")
        self.assertEqual(name_code("www.example.test"), "name_invalid")
        self.assertEqual(name_code("https://example.test"), "name_invalid")
        self.assertEqual(name_code(".Ada"), "name_invalid")
        self.assertEqual(name_code("J.."), "name_invalid")
        self.assertEqual(name_code(""), "name_invalid")
        self.assertEqual(name_code("A" * 81), "name_invalid")
        self.assertIsNone(name_code("", required=False))

    def test_email_is_trimmed_and_a_name_is_refused(self):
        self.assertIsNone(email_code("  Ada@Example.TEST "))
        self.assertEqual(email_code("Ada Example"), "email_invalid")
        self.assertIsNone(email_code(""))

    def test_phone_counts_digits_and_allows_separators(self):
        self.assertIsNone(phone_code("+352 621 000 000"))
        self.assertIsNone(phone_code("621.000.000"))
        self.assertIsNone(phone_code("(352) 621-000"))
        self.assertEqual(phone_code("62100"), "phone_invalid")
        self.assertEqual(phone_code("1" * 21), "phone_invalid")
        self.assertEqual(phone_code("621-call"), "phone_invalid")
        self.assertEqual(phone_code("621+000000"), "phone_invalid")
        self.assertIsNone(phone_code(""))

    def test_birth_dates_stay_between_1900_and_today(self):
        self.assertIsNone(dob_code(None))
        self.assertIsNone(dob_code(date(1900, 1, 1)))
        self.assertIsNone(dob_code(timezone.localdate()))
        self.assertEqual(dob_code(date(1899, 12, 31)), "dob_invalid")
        self.assertEqual(dob_code(date(timezone.localdate().year + 1, 1, 1)), "dob_invalid")

    def test_postal_codes_follow_the_country_when_it_is_known(self):
        self.assertIsNone(postal_code_problem("1234", "LU"))
        self.assertIsNone(postal_code_problem("12345", "DE"))
        self.assertIsNone(postal_code_problem("75001", "FR"))
        self.assertIsNone(postal_code_problem("1000", "BE"))
        self.assertEqual(postal_code_problem("12345", "LU"), "postal_code_invalid")
        self.assertEqual(postal_code_problem("1234", "DE"), "postal_code_invalid")
        self.assertIsNone(postal_code_problem("ABCDE", "US"))
        self.assertIsNone(postal_code_problem("", "LU"))

    def test_the_member_form_and_admin_clean_use_the_same_codes(self):
        member = Member(
            first_name="Ada",
            last_name="ada@example.test",
            sex=Member.Sex.FEMALE,
            email="not-an-email",
            date_of_birth=date(1899, 1, 1),
        )
        with self.assertRaises(ValidationError) as caught:
            member.full_clean()
        self.assertIn("name_looks_like_email", caught.exception.message_dict["last_name"])
        self.assertIn("email_invalid", caught.exception.message_dict["email"])
        self.assertIn("dob_invalid", caught.exception.message_dict["date_of_birth"])

    def test_a_stored_bad_name_is_reported_and_not_rewritten(self):
        owner = User.objects.create_user(username="person-data-owner", password="pass12345", role=User.Roles.LTF_ADMIN)
        club = Club.objects.create(name="Example Club", created_by=owner)
        member = Member.objects.create(
            club=club,
            first_name="Ada",
            last_name="Example",
            sex=Member.Sex.FEMALE,
            email="ada@example.test",
        )
        Member.all_objects.filter(pk=member.pk).update(last_name="ada@example.test", date_of_birth=date(1899, 12, 31))
        MemberPhone.objects.bulk_create([MemberPhone(member=member, number="12")])
        MemberEmail.objects.bulk_create([MemberEmail(member=member, email="not-an-email")])
        MemberAddress.objects.bulk_create(
            [MemberAddress(member=member, postal_code="12", country="LU")]
        )
        Person.objects.bulk_create([Person(club=club, first_name="Bea", last_name="www.example.test", sex=Person.Sex.FEMALE)])
        output = io.StringIO()
        call_command("check_person_data", stdout=output)
        text = output.getvalue()
        self.assertIn(f"Member {member.pk} last_name", text)
        self.assertIn(f"Member {member.pk} date_of_birth", text)
        self.assertIn("MemberPhone", text)
        self.assertIn("number", text)
        self.assertIn("MemberEmail", text)
        self.assertIn("MemberAddress", text)
        self.assertIn("postal_code", text)
        self.assertIn("Person", text)
        self.assertNotIn("ada@example.test", text)
        self.assertNotIn("www.example.test", text)
        self.assertNotIn("1899", text)
        member.refresh_from_db()
        self.assertEqual(member.last_name, "ada@example.test")


class ImportPersonDataTests(TestCase):
    def test_preview_marks_each_bad_field_and_commit_skips_the_row(self):
        owner = User.objects.create_user(username="import-person-owner", password="pass12345", role=User.Roles.LTF_ADMIN)
        club = Club.objects.create(name="Example Club", created_by=owner)
        parsed = {
            "sheets": [
                {
                    "key": "members",
                    "headers": ["last_name", "first_name", "email", "date_of_birth"],
                    "rows": [["ada@example.test", "Ada2", "not-an-email", "01.01.1890"]],
                    "key_row": False,
                }
            ],
            "numbers_included": False,
            "warnings": [],
        }
        report = check_upload(parsed, club.id, {})
        row = report["rows"][0]
        self.assertEqual(row["status"], "error")
        fields = {item["field"]: item["code"] for item in row["field_errors"]}
        self.assertEqual(fields["last_name"], "name_looks_like_email")
        self.assertEqual(fields["first_name"], "name_invalid")
        self.assertEqual(fields["email"], "email_invalid")
        self.assertEqual(fields["date_of_birth"], "dob_invalid")
        self.assertFalse(_status_ok({"codes": row["codes"], "action": "create"}))
        self.assertEqual(Member.objects.filter(club=club).count(), 0)
