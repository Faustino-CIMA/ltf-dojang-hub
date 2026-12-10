from django.test import SimpleTestCase
from django.utils.translation import override

from members.models import Member


class SexLabelTests(SimpleTestCase):
    def test_the_stored_letter_stays_and_admin_uses_the_committee_words(self):
        self.assertEqual(Member.Sex.MALE, "M")
        self.assertEqual(Member.Sex.FEMALE, "F")
        with override("en"):
            self.assertEqual(str(Member.Sex.MALE.label), "Male")
            self.assertEqual(str(Member.Sex.FEMALE.label), "Female")
        with override("fr"):
            self.assertEqual(str(Member.Sex.MALE.label), "Masculin")
            self.assertEqual(str(Member.Sex.FEMALE.label), "Féminin")
        with override("de"):
            self.assertEqual(str(Member.Sex.MALE.label), "Männlich")
            self.assertEqual(str(Member.Sex.FEMALE.label), "Weiblich")
        with override("lb"):
            self.assertEqual(str(Member.Sex.MALE.label), "Männlech")
            self.assertEqual(str(Member.Sex.FEMALE.label), "Weiblech")
