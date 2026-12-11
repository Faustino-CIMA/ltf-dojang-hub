"""A synthetic club list is read in memory. The file and the conclusion words are not kept."""

import logging
from datetime import date
from io import BytesIO

from django.core.files.storage import default_storage
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.mfa import get_policy
from accounts.models import StaffMfaGrace, User
from clubs.models import Club
from members.models import Member

from .models import MedicoOutcome, MemberContact, MemberRecord, Person, PersonEmail

SSN = "1893120105732"


def _pdf(club_name: str, rows: list[str]) -> bytes:
    from reportlab.pdfgen import canvas

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)
    y = 800
    for line in (
        "Conclusions des examens médico-sportif",
        club_name,
        club_name,
        "Nom Prénom  Matricule  Date de naissance  Discipline(s)  Date de l'examen  Conclusion  Date de réexamen",
        *rows,
        "Service Médico-Sportif",
        "Page 1 of 1",
    ):
        pdf.drawString(40, y, line)
        y -= 18
    pdf.save()
    return buffer.getvalue()


def _open_grace(*users):
    policy = get_policy()
    if policy is not None:
        policy.shipped_on = timezone.localdate()
        policy.grace_days = 14
        policy.save(update_fields=["shipped_on", "grace_days"])
    StaffMfaGrace.objects.filter(user_id__in=[user.id for user in users]).delete()


@override_settings(DEBUG=True)
class MedicoListTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = User.objects.create_user(username="list-owner", password="pass12345", role=User.Roles.LTF_ADMIN)
        self.admin = User.objects.create_user(username="list-admin", password="pass12345", role=User.Roles.CLUB_ADMIN)
        self.club = Club.objects.create(name="Example Dojang", created_by=self.owner)
        self.club.admins.add(self.admin)
        _open_grace(self.owner, self.admin)
        self.member = Member.objects.create(
            club=self.club,
            first_name="Lea",
            last_name="Keller",
            date_of_birth=date(1893, 12, 1),
        )
        MemberRecord.objects.create(
            member=self.member,
            social_security_country="LU",
            social_security_number=SSN,
        )
        self.header = {"HTTP_X_DESK": f"club_admin:{self.club.id}"}
        self.file = _pdf(
            "Example Dojang",
            [
                "KELLER Lea  1893120105732  01/12/1893  TAEKWONDO  02/03/2026  Apte  2027",
                "NOBODY Else  1000000000000  01/01/1990  TAEKWONDO  02/03/2026  Apte  2027",
                "OTHER Sport  2000000000000  01/01/1990  FOOTBALL  02/03/2026  Apte  2027",
            ],
        )

    def _preview(self, data=None, **params):
        self.client.force_authenticate(user=self.admin)
        query = "&".join(f"{key}={value}" for key, value in params.items()) or f"club={self.club.id}"
        return self.client.post(
            f"/api/club-management/medico-list/preview/?{query}",
            {"file": _upload(data if data is not None else self.file)},
            format="multipart",
            **self.header,
        )

    def test_preview_matches_one_row_and_confirm_stores_the_digit(self):
        logs = _capture()
        response = self._preview(club=self.club.id)
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual(body["matched"], 1)
        self.assertEqual(body["unmatched"], 1)
        self.assertEqual(
            body["rows"],
            [
                {
                    "member_id": self.member.id,
                    "last_name": "KELLER",
                    "first_name": "Lea",
                    "colour": "green",
                }
            ],
        )
        text = response.content.decode()
        self.assertNotIn(SSN, text)
        self.assertNotIn("Apte", text)
        self.assertIn("KELLER", text)
        self.assertFalse(MedicoOutcome.objects.exists())
        saved = self.client.post(
            "/api/club-management/medico-list/confirm/",
            {"token": body["token"]},
            format="json",
            **self.header,
        )
        self.assertEqual(saved.status_code, 200, saved.content)
        row = MedicoOutcome.objects.get(member=self.member)
        self.assertEqual(row.outcome, 0)
        self.assertEqual(row.examined_on.isoformat(), "2026-03-02")
        self.assertEqual(row.reexam_year, 2027)
        captured = _captured(logs)
        logging.getLogger().removeHandler(logs)
        self.assertNotIn(SSN, captured)
        self.assertNotIn("Apte", captured)
        self.assertNotIn("%PDF", captured)

    def test_a_different_club_name_stores_nothing(self):
        other = _pdf("Other Dojang", ["KELLER Lea  1893120105732  01/12/1893  TAEKWONDO  02/03/2026  Apte  2027"])
        # The title block still needs the name twice. Other Dojang is written twice by _pdf.
        response = self._preview(other, club=self.club.id)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"], "club_mismatch")
        self.assertFalse(MedicoOutcome.objects.exists())
        self.assertNotIn(SSN, response.content.decode())

    def test_a_different_birth_date_stores_nothing(self):
        shifted = _pdf(
            "Example Dojang",
            ["KELLER Lea  1893120105732  02/12/1893  TAEKWONDO  02/03/2026  Apte  2027"],
        )
        response = self._preview(shifted, club=self.club.id)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["matched"], 0)
        self.assertEqual(response.json()["unmatched"], 1)
        self.client.post(
            "/api/club-management/medico-list/confirm/",
            {"token": response.json()["token"]},
            format="json",
            **self.header,
        )
        self.assertFalse(MedicoOutcome.objects.exists())

    def test_a_member_upload_applies_only_their_row(self):
        login = User.objects.create_user(username="list-member", password="pass12345", role=User.Roles.MEMBER)
        self.member.user = login
        self.member.save(update_fields=["user"])
        other = Member.objects.create(
            club=self.club, first_name="Max", last_name="Keller", date_of_birth=date(1971, 10, 2)
        )
        MemberRecord.objects.create(
            member=other,
            social_security_country="LU",
            social_security_number="1971100213046",
        )
        listed = _pdf(
            "Example Dojang",
            [
                "KELLER Lea  1893120105732  01/12/1893  TAEKWONDO  02/03/2026  Apte  2027",
                "KELLER Max  1971100213046  02/10/1971  TAEKWONDO  02/03/2026  Inapte  2027",
            ],
        )
        self.client.force_authenticate(user=login)
        response = self.client.post(
            f"/api/club-management/medico-list/preview/?member={self.member.id}",
            {"file": _upload(listed)},
            format="multipart",
            HTTP_X_DESK="member",
        )
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertTrue(body["applied"])
        self.assertEqual(body["colour"], "green")
        self.assertNotIn("unmatched", body)
        self.assertNotIn("1971100213046", response.content.decode())
        self.assertNotIn("Inapte", response.content.decode())
        self.client.post(
            "/api/club-management/medico-list/confirm/",
            {"token": body["token"]},
            format="json",
            HTTP_X_DESK="member",
        )
        self.assertEqual(MedicoOutcome.objects.get(member=self.member).outcome, 0)
        self.assertFalse(MedicoOutcome.objects.filter(member=other).exists())

    def test_a_guardian_upload_applies_only_the_child(self):
        guardian = User.objects.create_user(username="list-guardian", password="pass12345", role=User.Roles.MEMBER)
        person = Person.objects.create(club=self.club, first_name="Lea", last_name="Keller", user=guardian)
        PersonEmail.objects.create(person=person, email="lea.keller@example.test")
        MemberContact.objects.create(member=self.member, person=person, relation="mother")
        self.client.force_authenticate(user=guardian)
        response = self.client.post(
            f"/api/club-management/medico-list/preview/?member={self.member.id}",
            {"file": _upload(self.file)},
            format="multipart",
            HTTP_X_DESK="member",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["colour"], "green")
        self.assertNotIn("unmatched", response.json())
        self.client.post(
            "/api/club-management/medico-list/confirm/",
            {"token": response.json()["token"]},
            format="json",
            HTTP_X_DESK="member",
        )
        self.assertEqual(MedicoOutcome.objects.get(member=self.member).outcome, 0)

    def test_the_file_is_not_stored(self):
        from unittest.mock import patch

        with patch.object(default_storage, "save", side_effect=AssertionError("stored")):
            response = self._preview(club=self.club.id)
        self.assertEqual(response.status_code, 200, response.content)


def _upload(data: bytes):
    from django.core.files.uploadedfile import SimpleUploadedFile

    return SimpleUploadedFile("list.pdf", data, content_type="application/pdf")


def _capture():
    handler = logging.Handler()
    handler.records = []

    def emit(record):
        handler.records.append(record)

    handler.emit = emit
    logging.getLogger().addHandler(handler)
    return handler


def _captured(handler) -> str:
    return "\n".join(record.getMessage() for record in handler.records)
