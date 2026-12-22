import json
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import User
from clubmgmt.models import Family, FamilyMember, FamilyRebateRule, MemberAddress, MemberContact, MemberEmail, MemberRecord, Person
from clubs.models import Club
from members.club_data_import import check_upload, parse_upload, suggest_field
from members.models import Member
from members.test_verification import _open_grace
from modules.codes import build_payload, sign_payload
from modules.entitlements import install_id_str, redeem_product_code, set_club_assignment
from modules.registry import CLUB_MANAGEMENT_MODULE_ID


def _file(body: dict) -> SimpleUploadedFile:
    return SimpleUploadedFile("household.json", json.dumps(body).encode(), content_type="application/json")


def _body() -> dict:
    return {
        "members": [
            {
                "member_ref": "m-0001",
                "last_name": "EXAMPLE",
                "first_name": "Ada",
                "sex": "F",
                "date_of_birth": "1990-01-02",
                "ltf_licenseid": "LTF-EX-0001",
                "emails": [{"email": "ada@example.test", "use_for_invoice": "true"}],
                "phones": [{"number": "+352621000000", "label": "mobile"}],
                "addresses": [
                    {
                        "street": "Rue Factice",
                        "house_number": "12",
                        "postal_code": "1234",
                        "locality": "Musterstadt",
                        "country": "LU",
                        "use_for_invoice": "true",
                    }
                ],
                "contacts": [
                    {"person_ref": "p-0001", "relation": "mother", "is_emergency": "true", "is_primary": "true"}
                ],
            }
        ],
        "people": [
            {
                "person_ref": "p-0001",
                "last_name": "EXAMPLE",
                "first_name": "Noor",
                "sex": "F",
                "emails": [{"email": "noor@example.test", "use_for_invoice": "false"}],
                "phones": [{"number": "+352621000001", "label": "mobile"}],
            }
        ],
        "families": [
            {
                "family_ref": "f-0001",
                "name": "EXAMPLE household",
                "invoice_member_ref": "m-0001",
                "bill_to_person_ref": "p-0001",
                "delivery": "email",
                "members": [{"member_ref": "m-0001", "sort_order": "1"}],
            }
        ],
        "rebate_rules": [
            {"member_rank": "2", "percent_off": "10.00", "amount_off": "", "applies_to_later": "true"}
        ],
    }


@override_settings(
    DEBUG=True,
    MODULE_CODE_PUBLIC_KEY="",
    MODULE_CODE_PRIVATE_KEY="",
    CELERY_TASK_ALWAYS_EAGER=True,
    CELERY_TASK_EAGER_PROPAGATES=True,
)
class HouseholdImportTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_user(username="house-import", password="pass12345", role=User.Roles.CLUB_ADMIN)
        self.ltf = User.objects.create_user(username="house-ltf", password="pass12345", role=User.Roles.LTF_ADMIN)
        _open_grace(self.admin, self.ltf)
        self.club = Club.objects.create(name="Example Club", city="Luxembourg", created_by=self.admin)
        self.club.admins.add(self.admin)
        self.member = Member.objects.create(
            club=self.club,
            first_name="Ada",
            last_name="EXAMPLE",
            sex=Member.Sex.FEMALE,
            ltf_licenseid="LTF-EX-0001",
        )
        token = sign_payload(build_payload(module_ids=[CLUB_MANAGEMENT_MODULE_ID], install_id=install_id_str()))
        redeem_product_code(token)
        set_club_assignment(club=self.club, module_id=CLUB_MANAGEMENT_MODULE_ID, enabled=True, user=self.ltf)
        self.header = {"HTTP_X_DESK": f"club_admin:{self.club.id}"}
        self.client.force_authenticate(user=self.admin)

    def test_a_household_file_is_saved_and_can_be_undone(self):
        self.assertEqual(suggest_field("members", "usual_name"), "ignore")
        self.assertEqual(suggest_field("members", "Preferred name"), "ignore")
        uploaded = self.client.post(
            "/api/club-data/import/",
            {"file": _file(_body())},
            format="multipart",
            **self.header,
        )
        self.assertEqual(uploaded.status_code, 201, uploaded.content[:400])
        checked = self.client.post(
            f"/api/club-data/import/{uploaded.data['id']}/dry-run/",
            {"mapping": {}, "actions": {}},
            format="json",
            **self.header,
        )
        self.assertEqual(checked.status_code, 200, checked.content[:500])
        self.assertEqual(checked.data["counts"]["error"], 0, checked.data["rows"])
        self.assertGreater(checked.data["counts"]["create"], 0)
        self.assertEqual(MemberEmail.objects.count(), 0)
        committed = self.client.post(
            f"/api/club-data/import/{uploaded.data['id']}/commit/",
            {"mapping": {}, "actions": {}},
            format="json",
            **self.header,
        )
        self.assertEqual(committed.status_code, 202, committed.content[:400])
        self.assertEqual(committed.data["status"], "succeeded", committed.data)
        self.assertTrue(MemberEmail.objects.filter(member=self.member, email="ada@example.test", use_for_invoice=True).exists())
        address = MemberAddress.objects.get(member=self.member)
        self.assertTrue(address.use_for_invoice)
        self.assertEqual(MemberRecord.objects.get(member=self.member).invoice_delivery, MemberRecord.InvoiceDelivery.EMAIL)
        contact = MemberContact.objects.get(member=self.member)
        self.assertEqual(contact.relation, "mother")
        self.assertTrue(contact.is_emergency)
        self.assertEqual(contact.person.first_name, "Noor")
        family = Family.objects.get(club=self.club, name="EXAMPLE household")
        self.assertEqual(family.bill_to_person_id, contact.person_id)
        self.assertEqual(FamilyMember.objects.get(family=family).sort_order, 1)
        self.assertEqual(FamilyRebateRule.objects.get(club=self.club).percent_off, Decimal("10.00"))
        undone = self.client.post(
            f"/api/club-data/import/batches/{committed.data['id']}/undo/",
            {"batch_id": str(committed.data["id"])},
            format="json",
            **self.header,
        )
        self.assertEqual(undone.status_code, 200, undone.content[:300])
        self.assertEqual(MemberEmail.objects.filter(member=self.member).count(), 0)
        self.assertEqual(MemberContact.objects.filter(member=self.member).count(), 0)
        self.assertFalse(Family.objects.filter(club=self.club).exists())
        self.assertFalse(Person.objects.filter(club=self.club).exists())

    def test_without_club_management_the_household_sheets_are_skipped(self):
        set_club_assignment(club=self.club, module_id=CLUB_MANAGEMENT_MODULE_ID, enabled=False, user=self.ltf, reason="Closed")
        uploaded = self.client.post(
            "/api/club-data/import/",
            {"file": _file(_body())},
            format="multipart",
            **self.header,
        )
        self.assertEqual(uploaded.status_code, 201, uploaded.content[:300])
        checked = self.client.post(
            f"/api/club-data/import/{uploaded.data['id']}/check/",
            {"mapping": {}, "actions": {}},
            format="json",
            **self.header,
        )
        self.assertEqual(checked.status_code, 200, checked.content[:400])
        self.assertIn("families", [item["sheet"] for item in checked.data["warnings"]])
        self.assertFalse(any(row["sheet"] == "families" for row in checked.data["rows"]))

    def test_a_row_names_this_clubs_member_and_not_another_clubs(self):
        other = Club.objects.create(name="Other Club", city="Luxembourg", created_by=self.admin)
        Member.objects.create(
            club=other,
            first_name="Noor",
            last_name="SECRET",
            sex=Member.Sex.FEMALE,
            ltf_licenseid="LTF-OTHER",
        )
        body = {
            "members": [
                {
                    "member_ref": "LTF-EX-0001",
                    "last_name": "WRONG",
                    "first_name": "Name",
                    "sex": "F",
                    "ltf_licenseid": "LTF-EX-0001",
                    "addresses": [
                        {
                            "street": "Rue Factice",
                            "house_number": "12",
                            "postal_code": "1234",
                            "locality": "Musterstadt",
                            "country": "LU",
                        }
                    ],
                    "grades": [{"from_grade": "", "to_grade": "9th Kup", "promotion_date": "2020-01-02"}],
                },
                {
                    "member_ref": "LTF-OTHER",
                    "last_name": "",
                    "first_name": "",
                    "sex": "F",
                    "ltf_licenseid": "LTF-OTHER",
                    "addresses": [
                        {
                            "street": "Rue Factice",
                            "house_number": "1",
                            "postal_code": "1234",
                            "locality": "Musterstadt",
                            "country": "LU",
                        }
                    ],
                },
            ]
        }
        report = check_upload(parse_upload(json.dumps(body).encode(), "json"), self.club.id, {})
        packed = json.dumps(report)
        self.assertNotIn("SECRET", packed)
        self.assertNotIn("Noor", packed)
        addresses = [row for row in report["rows"] if row["sheet"] == "addresses"]
        own = next(row for row in addresses if row["preview"]["member_ref"] == "LTF-EX-0001")
        self.assertEqual(own["preview"]["member_last_name"], "EXAMPLE")
        self.assertEqual(own["preview"]["member_first_name"], "Ada")
        self.assertEqual(own["preview"]["member_known"], "yes")
        foreign = next(row for row in addresses if row["preview"]["member_ref"] == "LTF-OTHER")
        self.assertEqual(foreign["preview"]["member_known"], "no")
        self.assertEqual(foreign["preview"]["member_last_name"], "")
        self.assertEqual(foreign["preview"]["member_first_name"], "")
        grade = next(row for row in report["rows"] if row["sheet"] == "grades")
        self.assertEqual(grade["preview"]["member_last_name"], "EXAMPLE")
        self.assertEqual(grade["preview"]["member_first_name"], "Ada")

    def _commit(self, body):
        uploaded = self.client.post("/api/club-data/import/", {"file": _file(body)}, format="multipart", **self.header)
        self.assertEqual(uploaded.status_code, 201, uploaded.content[:400])
        committed = self.client.post(
            f"/api/club-data/import/{uploaded.data['id']}/commit/",
            {"mapping": {}, "actions": {}},
            format="json",
            **self.header,
        )
        self.assertEqual(committed.status_code, 202, committed.content[:400])
        self.assertEqual(committed.data["status"], "succeeded", committed.data)
        return committed

    def test_the_only_address_is_the_invoice_address_when_post_is_the_only_delivery(self):
        committed = self._commit(
            {
                "members": [
                    {
                        "member_ref": "m-0001",
                        "last_name": "EXAMPLE",
                        "first_name": "Ada",
                        "ltf_licenseid": "LTF-EX-0001",
                        "addresses": [
                            {
                                "street": "rue Principale",
                                "house_number": "87",
                                "postal_code": "9190",
                                "locality": "Vichten",
                                "country": "LU",
                                "use_for_invoice": "false",
                            }
                        ],
                    }
                ]
            }
        )
        address = MemberAddress.objects.get(member=self.member)
        self.assertTrue(address.use_for_invoice)
        self.assertEqual(MemberRecord.objects.get(member=self.member).invoice_delivery, MemberRecord.InvoiceDelivery.POST)
        undone = self.client.post(
            f"/api/club-data/import/batches/{committed.data['id']}/undo/",
            {"batch_id": str(committed.data["id"])},
            format="json",
            **self.header,
        )
        self.assertEqual(undone.status_code, 200, undone.content[:300])
        self.assertFalse(MemberAddress.objects.filter(member=self.member).exists())
        self.assertEqual(MemberRecord.objects.get(member=self.member).invoice_delivery, MemberRecord.InvoiceDelivery.EMAIL)

    def test_a_family_post_delivery_is_stored_on_the_member_and_marks_the_only_address(self):
        self.member.email = "ada@example.test"
        self.member.save(update_fields=["email"])
        self._commit(
            {
                "members": [
                    {
                        "member_ref": "m-0001",
                        "last_name": "EXAMPLE",
                        "first_name": "Ada",
                        "ltf_licenseid": "LTF-EX-0001",
                        "addresses": [
                            {
                                "street": "rue Principale",
                                "house_number": "87",
                                "postal_code": "9190",
                                "locality": "Vichten",
                                "country": "LU",
                            }
                        ],
                    }
                ],
                "families": [
                    {
                        "family_ref": "f-0001",
                        "name": "EXAMPLE",
                        "invoice_member_ref": "m-0001",
                        "delivery": "post",
                    }
                ],
            }
        )
        self.assertTrue(MemberAddress.objects.get(member=self.member).use_for_invoice)
        self.assertEqual(MemberRecord.objects.get(member=self.member).invoice_delivery, MemberRecord.InvoiceDelivery.POST)



    def _seed_register(self):
        from clubmgmt.models import LuxembourgRegisteredStreet

        LuxembourgRegisteredStreet.objects.create(postal_code="1234", locality="Musterstadt", street="Rue de l'Église")
        LuxembourgRegisteredStreet.objects.create(postal_code="1234", locality="Musterstadt", street="Route d'Arlon")
        LuxembourgRegisteredStreet.objects.create(postal_code="1234", locality="Musterstadt", street="Rue des Jardins")
        LuxembourgRegisteredStreet.objects.create(postal_code="5678", locality="Beispill", street="Avenue de la Gare")

    def _address_report(self, street, locality="Musterstadt", postal="1234", country="LU", actions=None):
        body = {
            "members": [
                {
                    "member_ref": "LTF-EX-0001",
                    "last_name": "EXAMPLE",
                    "first_name": "Ada",
                    "sex": "F",
                    "ltf_licenseid": "LTF-EX-0001",
                    "addresses": [
                        {
                            "street": street,
                            "house_number": "12",
                            "postal_code": postal,
                            "locality": locality,
                            "country": country,
                        }
                    ],
                }
            ]
        }
        return check_upload(parse_upload(json.dumps(body).encode(), "json"), self.club.id, {}, actions or {})

    def test_caclr_corrects_a_luxembourg_address_and_can_keep_the_entered_value(self):
        self._seed_register()
        exact = self._address_report("Rue de l'Église")
        exact_row = next(row for row in exact["rows"] if row["sheet"] == "addresses")
        self.assertNotIn("caclr_corrected", exact_row["codes"])
        self.assertEqual(exact_row["preview"]["street"], "Rue de l'Église")

        accent = self._address_report("Rue de l'Eglise", locality="")
        accent_row = next(row for row in accent["rows"] if row["sheet"] == "addresses")
        self.assertIn("caclr_corrected", accent_row["codes"])
        self.assertEqual(accent_row["preview"]["street"], "Rue de l'Église")
        self.assertEqual(accent_row["preview"]["entered_street"], "Rue de l'Eglise")
        self.assertEqual(accent_row["status"], "warning")

        abbreviated = self._address_report("Rte d'Arlon")
        self.assertEqual(next(row for row in abbreviated["rows"] if row["sheet"] == "addresses")["preview"]["street"], "Route d'Arlon")

        typo = self._address_report("Rue de l'Eglse", locality="Musterstadt")
        self.assertEqual(next(row for row in typo["rows"] if row["sheet"] == "addresses")["preview"]["street"], "Rue de l'Église")

        kept = self._address_report("Rue de l'Eglise", actions={"__caclr_keep:addresses:3": "1"})
        kept_row = next(row for row in kept["rows"] if row["sheet"] == "addresses")
        self.assertIn("caclr_kept", kept_row["codes"])
        self.assertEqual(kept_row["preview"]["street"], "Rue de l'Eglise")

        ambiguous = self._address_report("Rue de", locality="Musterstadt")
        ambiguous_row = next(row for row in ambiguous["rows"] if row["sheet"] == "addresses")
        self.assertIn("caclr_unmatched", ambiguous_row["codes"])
        self.assertEqual(ambiguous_row["status"], "warning")

        unknown = self._address_report("Rue Introuvable")
        unknown_row = next(row for row in unknown["rows"] if row["sheet"] == "addresses")
        self.assertIn("caclr_unmatched", unknown_row["codes"])
        self.assertEqual(unknown_row["status"], "warning")
        self.assertTrue(unknown_row["preview"].get("caclr_suggestions"))

        foreign = self._address_report("Rue de l'Eglise", country="DE", postal="12345")
        foreign_row = next(row for row in foreign["rows"] if row["sheet"] == "addresses")
        self.assertNotIn("caclr_corrected", foreign_row["codes"])
        self.assertEqual(foreign_row["preview"]["street"], "Rue de l'Eglise")

    def test_commit_saves_the_corrected_luxembourg_street(self):
        self._seed_register()
        committed = self._commit(
            {
                "members": [
                    {
                        "member_ref": "LTF-EX-0001",
                        "last_name": "EXAMPLE",
                        "first_name": "Ada",
                        "sex": "F",
                        "ltf_licenseid": "LTF-EX-0001",
                        "addresses": [
                            {
                                "street": "Rue de l'Eglise",
                                "house_number": "12",
                                "postal_code": "1234",
                                "locality": "Musterstadt",
                                "country": "LU",
                            }
                        ],
                    }
                ]
            }
        )
        self.assertEqual(committed.status_code, 202)
        self.assertEqual(MemberAddress.objects.get(member=self.member).street, "Rue de l'Église")

class InvoiceEnvelopeTests(SimpleTestCase):
    def test_lines_match_the_screen_block(self):
        from clubmgmt.billing import _pdf_address_lines

        lines = _pdf_address_lines(
            {
                "street": "rue Principale",
                "house_number": "87",
                "line2": "",
                "postal_code": "9190",
                "locality": "Vichten",
                "country": "LU",
            },
            "de",
        )
        self.assertEqual(lines, ["87, rue Principale", "L-9190 Vichten", "Luxemburg"])
        french = _pdf_address_lines(
            {
                "street": "rue Principale",
                "house_number": "87",
                "postal_code": "9190",
                "locality": "Vichten",
                "country": "LU",
            },
            "fr",
        )
        self.assertEqual(french[-1], "Luxembourg")
        luxembourgish = _pdf_address_lines(
            {
                "street": "rue Principale",
                "house_number": "87",
                "postal_code": "9190",
                "locality": "Vichten",
                "country": "LU",
            },
            "lb",
        )
        self.assertEqual(luxembourgish[-1], "Lëtzebuerg")
