"""Rewrite stored social security numbers with the existing Fernet key.

The command is one-off and irreversible. It prints counts and record ids only.
"""

from collections import defaultdict
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from cryptography.fernet import InvalidToken

from clubmgmt.models import MemberRecord
from licenses.fields import _get_fernets
from members.club_data_import_commit import UNDO_HOURS
from members.models import ClubDataImportBatch
from members.ssn_countries import SsnError
from members.ssn_identity import normalized_ssn, ssn_hmac

BATCH = 200


def _encrypted(raw: str) -> bool:
    if not raw:
        return False
    for fernet in _get_fernets():
        try:
            fernet.decrypt(raw.encode("utf-8"))
            return True
        except InvalidToken:
            continue
    return False


def _rows(table: str, columns: str):
    last = 0
    while True:
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT {columns} FROM {table} WHERE id > %s ORDER BY id LIMIT %s",
                [last, BATCH],
            )
            batch = cursor.fetchall()
        if not batch:
            return
        yield batch
        last = batch[-1][0]


def _aware(value):
    if isinstance(value, str):
        value = parse_datetime(value)
    if value is not None and timezone.is_naive(value):
        return timezone.make_aware(value, timezone.get_current_timezone())
    return value


class Command(BaseCommand):
    help = "Encrypt member social security numbers and import undo snapshots. Numbers are not printed."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        if not _get_fernets():
            raise CommandError("Encryption key is not configured.")
        dry_run = bool(options["dry_run"])
        with_number, already, plain, clashes = self._members()
        encrypt_snapshots, clear_snapshots = self._snapshots()
        self.stdout.write(
            "member records with a number: "
            f"{with_number}. already encrypted: {already}. left in the clear: {len(plain)}. "
            f"duplicate groups: {len(clashes)}. snapshots to encrypt: {len(encrypt_snapshots)}. "
            f"snapshots to clear: {len(clear_snapshots)}."
        )
        for index, ids in enumerate(clashes, start=1):
            self.stdout.write(
                f"duplicate group {index}: count {len(ids)} ids {','.join(str(item) for item in ids)}"
            )
        if clashes:
            raise CommandError("Duplicate social security numbers exist. Nothing was written.")
        if dry_run:
            return
        with transaction.atomic():
            for pk in sorted(plain):
                record = MemberRecord.objects.get(pk=pk)
                record.save()
            for pk in encrypt_snapshots:
                batch = ClubDataImportBatch.objects.get(pk=pk)
                batch.store_snapshot(batch.read_snapshot())
                batch.save(update_fields=["snapshot"])
            for pk in clear_snapshots:
                ClubDataImportBatch.objects.filter(pk=pk).update(snapshot="")

    def _members(self):
        table = MemberRecord._meta.db_table
        with_number = 0
        already = 0
        plain = {}
        existing = {
            pk: key
            for pk, key in MemberRecord.objects.exclude(ssn_key="").values_list("pk", "ssn_key")
        }
        grouped = defaultdict(list)
        for pk, key in existing.items():
            grouped[key].append(pk)
        for batch in _rows(table, "id, social_security_number, social_security_country"):
            for pk, raw, country in batch:
                if not raw:
                    continue
                with_number += 1
                if _encrypted(raw):
                    already += 1
                    continue
                try:
                    chosen, compact = normalized_ssn(country, raw)
                except SsnError as exc:
                    raise CommandError(
                        f"Record {pk} has a social security number that cannot be normalized ({exc.ssn_code}). "
                        "The number was not printed. Nothing was written."
                    ) from exc
                key = ssn_hmac(chosen, compact)
                plain[pk] = key
                grouped[key].append(pk)
        clashes = []
        seen = set()
        for ids in grouped.values():
            unique = tuple(sorted(set(ids)))
            if len(unique) > 1 and unique not in seen:
                seen.add(unique)
                clashes.append(list(unique))
        return with_number, already, plain, clashes

    def _snapshots(self):
        table = ClubDataImportBatch._meta.db_table
        encrypt_ids = []
        clear_ids = []
        now = timezone.now()
        for batch in _rows(table, "id, snapshot, created_at"):
            for pk, raw, created in batch:
                if raw is None:
                    continue
                text = raw if isinstance(raw, str) else str(raw)
                if text.strip() in {"", "[]", "null"}:
                    continue
                open_window = now < _aware(created) + timedelta(hours=UNDO_HOURS)
                if open_window and not _encrypted(text):
                    encrypt_ids.append(pk)
                elif not open_window:
                    clear_ids.append(pk)
        return encrypt_ids, clear_ids
