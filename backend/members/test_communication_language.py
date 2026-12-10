from django.test import SimpleTestCase

from clubs.models import Club
from members.competing import _language
from members.models import Member


class MemberLanguageTests(SimpleTestCase):
    def test_a_blank_language_uses_the_club_and_a_choice_wins(self):
        club = Club(communication_language="de")
        blank = Member(communication_language="", club=club)
        french = Member(communication_language="fr", club=club)
        self.assertEqual(_language(blank), "de")
        self.assertEqual(_language(french), "fr")
