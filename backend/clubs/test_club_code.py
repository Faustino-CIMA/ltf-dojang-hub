"""Club codes are C1, C2, and so on. A deleted club does not free its code."""

from django.core.exceptions import ValidationError
from django.db.models import Max
from django.test import TestCase

from accounts.models import User
from clubs.club_code import code_from_club_id, format_club_code, sequence_floor
from clubs.models import Club, ClubCodeSequence


class ClubCodeTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="code-owner", password="pass12345", role=User.Roles.LTF_ADMIN
        )
        highest = Club.objects.aggregate(highest=Max("id"))["highest"] or 0
        ClubCodeSequence.objects.update_or_create(pk=1, defaults={"last_value": highest})
        self.floor = highest

    def test_new_clubs_are_numbered_without_leading_zeros(self):
        first = Club.objects.create(name="Example Dojang", created_by=self.owner)
        second = Club.objects.create(name="Other Dojang", created_by=self.owner)
        self.assertEqual(first.code, format_club_code(self.floor + 1))
        self.assertEqual(second.code, format_club_code(self.floor + 2))
        if self.floor == 0:
            self.assertEqual(first.code, "C01")
            self.assertEqual(second.code, "C02")

    def test_a_deleted_club_does_not_free_its_code(self):
        first = Club.objects.create(name="Example Dojang", created_by=self.owner)
        first.delete()
        nxt = Club.objects.create(name="Other Dojang", created_by=self.owner)
        self.assertNotEqual(nxt.code, first.code)
        self.assertEqual(nxt.code, format_club_code(self.floor + 2))

    def test_a_stored_code_cannot_be_changed(self):
        club = Club.objects.create(name="Example Dojang", created_by=self.owner)
        club.code = "C999"
        with self.assertRaises(ValidationError):
            club.save()
        club.refresh_from_db()
        self.assertEqual(club.code, format_club_code(self.floor + 1))

    def test_backfill_uses_the_id_and_the_highest_id(self):
        self.assertEqual(code_from_club_id(1), "C01")
        self.assertEqual(code_from_club_id(11), "C11")
        self.assertEqual(code_from_club_id(100), "C100")
        self.assertEqual(sequence_floor([1, 11, 2]), 11)
        self.assertEqual(sequence_floor([]), 0)
