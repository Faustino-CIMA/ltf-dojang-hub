import json
from datetime import timedelta
from io import StringIO

from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.models import User
from clubmgmt.models import MemberRecord
from clubs.models import Club
from licenses.fields import MissingFernetKey
from members.models import ClubDataImportBatch, ClubDataImportUpload
from members.ssn_countries import luxembourg_check_digits
from members.ssn_identity import member_ssn_taken, ssn_hmac

NUMBER = "1893120105732"


def _lu(body: str) -> str:
    return body + luxembourg_check_digits(body)


def _raw_number(pk: int) -> str:
    with connection.cursor() as cursor:
        cursor.execute(
            f"SELECT social_security_number FROM {MemberRecord._meta.db_table} WHERE id = %s",
            [pk],
        )
        return cursor.fetchone()[0] or ""


def _raw_snapshot(pk: int) -> str:
    with connection.cursor() as cursor:
        cursor.execute(
            f"SELECT snapshot FROM {ClubDataImportBatch._meta.db_table} WHERE id = %s",
            [pk],
        )
        value = cursor.fetchone()[0]
    return "" if value is None else str(value)


class EncryptMemberSsnTests(TestCase):
    def setUp(self):
        owner = User.objects.create_user(username="enc-owner", password="pass12345", role=User.Roles.LTF_ADMIN)
        self.club = Club.objects.create(name="Example Dojang", created_by=owner)
        self.other = _lu("19900101120")

    def _member(self, first: str):
        from members.models import Member

        return Member.objects.create(
            club=self.club,
            first_name=first,
            last_name="EXAMPLE",
            sex=Member.Sex.FEMALE,
            date_of_birth="1893-12-01",
        )

    def _record(self, first: str, number: str) -> MemberRecord:
        return MemberRecord.objects.create(
            member=self._member(first),
            social_security_country="LU",
            social_security_number=number,
        )

    def _plant(self, pk: int, number: str) -> None:
        with connection.cursor() as cursor:
            cursor.execute(
                f"UPDATE {MemberRecord._meta.db_table} SET social_security_number = %s WHERE id = %s",
                [number, pk],
            )

    def _batch(self, hours_ago: int) -> ClubDataImportBatch:
        upload = ClubDataImportUpload.objects.create(
            club=self.club,
            stored=ContentFile(b"{}", name="example.json"),
            file_format="json",
        )
        batch = ClubDataImportBatch.objects.create(club=self.club, upload=upload)
        ClubDataImportBatch.objects.filter(pk=batch.pk).update(
            created_at=timezone.now() - timedelta(hours=hours_ago)
        )
        payload = json.dumps([{"op": "update_member", "previous": {"social_security_number": NUMBER}}])
        with connection.cursor() as cursor:
            cursor.execute(
                f"UPDATE {ClubDataImportBatch._meta.db_table} SET snapshot = %s WHERE id = %s",
                [payload, batch.pk],
            )
        batch.refresh_from_db()
        return batch

    def test_round_trip_hides_the_number_and_the_check_still_matches(self):
        record = self._record("Ada", NUMBER)
        raw = _raw_number(record.pk)
        self.assertNotEqual(raw, NUMBER)
        self.assertNotIn(NUMBER, raw)
        record.refresh_from_db()
        self.assertEqual(record.social_security_number, NUMBER)
        self.assertEqual(record.ssn_key, ssn_hmac("LU", NUMBER))
        self.assertTrue(member_ssn_taken("LU", NUMBER, except_member_id=record.member_id) is False)
        self.assertTrue(member_ssn_taken("LU", NUMBER))

    def test_dry_run_writes_nothing_and_the_command_is_idempotent(self):
        record = self._record("Ada", NUMBER)
        self._plant(record.pk, NUMBER)
        self.assertEqual(_raw_number(record.pk), NUMBER)
        output = StringIO()
        call_command("encrypt_member_ssn", "--dry-run", stdout=output)
        text = output.getvalue()
        self.assertIn("left in the clear: 1", text)
        self.assertIn("duplicate groups: 0", text)
        self.assertNotIn(NUMBER, text)
        self.assertEqual(_raw_number(record.pk), NUMBER)
        call_command("encrypt_member_ssn", stdout=StringIO())
        hidden = _raw_number(record.pk)
        self.assertNotEqual(hidden, NUMBER)
        self.assertNotIn(NUMBER, hidden)
        record.refresh_from_db()
        self.assertEqual(record.social_security_number, NUMBER)
        again = StringIO()
        call_command("encrypt_member_ssn", stdout=again)
        self.assertIn("already encrypted: 1", again.getvalue())
        self.assertIn("left in the clear: 0", again.getvalue())
        self.assertNotIn(NUMBER, again.getvalue())
        self.assertEqual(_raw_number(record.pk), hidden)

    def test_no_key_refuses_and_a_save_that_skips_the_number_still_works(self):
        record = self._record("Ada", NUMBER)
        raw = _raw_number(record.pk)
        with override_settings(FERNET_KEYS=[]):
            with self.assertRaises(CommandError) as command:
                call_command("encrypt_member_ssn", "--dry-run", stdout=StringIO())
            self.assertIn("Encryption key is not configured.", str(command.exception))
            self.assertEqual(_raw_number(record.pk), raw)
            fresh = MemberRecord.objects.get(pk=record.pk)
            fresh.nationality_1 = "LU"
            fresh.save(update_fields=["nationality_1"])
            with self.assertRaises(MissingFernetKey):
                MemberRecord.objects.create(
                    member=self._member("Bea"),
                    social_security_country="LU",
                    social_security_number=self.other,
                )

    def test_a_duplicate_stops_without_writing_or_printing_the_number(self):
        ada = self._record("Ada", NUMBER)
        bea = self._record("Bea", self.other)
        self._plant(ada.pk, NUMBER)
        self._plant(bea.pk, NUMBER)
        output = StringIO()
        with self.assertRaises(CommandError) as caught:
            call_command("encrypt_member_ssn", stdout=output)
        text = output.getvalue() + str(caught.exception)
        self.assertIn("duplicate groups: 1", text)
        self.assertIn(str(ada.pk), text)
        self.assertIn(str(bea.pk), text)
        self.assertNotIn(NUMBER, text)
        self.assertNotIn(self.other, text)
        self.assertEqual(_raw_number(ada.pk), NUMBER)
        self.assertEqual(_raw_number(bea.pk), NUMBER)

    def test_snapshots_inside_the_window_are_encrypted_and_older_ones_are_cleared(self):
        recent = self._batch(1)
        stale = self._batch(80)
        self.assertIn(NUMBER, _raw_snapshot(recent.pk))
        output = StringIO()
        call_command("encrypt_member_ssn", "--dry-run", stdout=output)
        self.assertIn("snapshots to encrypt: 1", output.getvalue())
        self.assertIn("snapshots to clear: 1", output.getvalue())
        self.assertNotIn(NUMBER, output.getvalue())
        self.assertIn(NUMBER, _raw_snapshot(recent.pk))
        call_command("encrypt_member_ssn", stdout=StringIO())
        hidden = _raw_snapshot(recent.pk)
        self.assertNotIn(NUMBER, hidden)
        recent.refresh_from_db()
        self.assertEqual(recent.read_snapshot()[0]["previous"]["social_security_number"], NUMBER)
        self.assertEqual(_raw_snapshot(stale.pk), "")
        stale.refresh_from_db()
        self.assertEqual(stale.read_snapshot(), [])
