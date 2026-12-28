# Encrypt the member social security number

Status: built. Steps 1 and 2 merged in #350 and #351. Production member social security numbers were encrypted on 8 Dec 2026. Step 3 points club data import matching at `ssn_key` and refuses `dob_mismatch`. Examples use `1893120105732` and invented names. The mask, the eye, and the lock already exist. This spec is conceal-ssn item (e).

## What changes

`MemberRecord.social_security_number` is a plain `CharField` of 20 characters (`backend/clubmgmt/models.py:168`). A database dump shows the number.

Store it with the existing `EncryptedTextField` (`backend/licenses/fields.py:81-98`). That field uses `FERNET_KEYS`. The first key encrypts (`backend/licenses/fields.py:24-28`). Every key is tried on read (`backend/licenses/fields.py:47-55`). This is the same field as an onboarding submission (`backend/clubmgmt/onboarding_models.py:156`) and a `MemberHealthNote` (`backend/clubmgmt/models.py:315-316`).

Do not add a library. Do not add a new kind of key. This document does not contain a key value. Do not use `EncryptedCharField`: when the key list is empty it stores the plaintext (`backend/licenses/fields.py:63-65`), and 20 characters cannot hold a Fernet token.

A blank `FERNET_KEYS` environment variable is not an empty list. The app derives one key from `DJANGO_SECRET_KEY` (`backend/config/settings.py:59-64` and `:524`). "Empty" means `_get_fernets()` returns nothing (`backend/licenses/fields.py:19-21`). Tests force that with `FERNET_KEYS=[]`. A save that writes a number then raises `MissingFernetKey`, the same as a health note (`backend/clubmgmt/models.py:318-324`) and an onboarding submission (`backend/clubmgmt/onboarding_models.py:179-184`). Child approval already refuses before it creates members (`backend/clubmgmt/onboarding_approve.py:84-86`). A save that does not touch the number still proceeds. An empty number stays empty and is not encrypted.

## One number, one person

This is set in stone. Uniqueness lives only on the HMAC. The plain column is not part of the rule once it holds ciphertext.

Fernet is not deterministic. Encrypting `1893120105732` twice does not produce the same stored text, so a unique constraint on the column would not catch a second copy, and `filter(social_security_number=...)` would not find the row. The HMAC already used for enrolments does not have that problem.

`ssn_hmac` is HMAC-SHA256 of the country, a newline, and the compact number, keyed with `DJANGO_SECRET_KEY` (`backend/members/ssn_identity.py:37-46`). It is not a hash of the number alone. An empty number has an empty HMAC. The same function already keys onboarding submissions and applicants (`backend/clubmgmt/onboarding_models.py:157-158` and `:284-285`).

Today the member rule is the constraint `clubmgmt_memberrecord_one_ssn` on the country plus the plain number (`backend/clubmgmt/migrations/0057_one_social_security_number.py:74-80`, `backend/clubmgmt/models.py:219-225`). `member_ssn_taken` looks up that plain pair (`backend/members/ssn_identity.py:49-57`). `MemberRecord.save` does the same lookup and turns a constraint error into `ssn_taken` (`backend/clubmgmt/models.py:202-216`).

After this work:

- Add `ssn_key` on `MemberRecord`, 64 characters, blank when there is no number.
- Drop `clubmgmt_memberrecord_one_ssn`.
- Add a unique constraint on `ssn_key` where it is not empty. The rule stays global, not per club, as it is now.
- `member_ssn_taken`, `assert_member_ssn_free`, and `MemberRecord.save` compare `ssn_key` only.
- `submission_ssn_taken` already compares `ssn_key` (`backend/members/ssn_identity.py:60-74`). A member and a pending enrolment still cannot share a number, because both sides call `ssn_hmac`.
- `check_duplicate_ssn` groups by `ssn_key` and still prints only a count and record ids (`backend/clubmgmt/management/commands/check_duplicate_ssn.py:9-28`). It must not decrypt a number to do that.
- Do not write the number with `QuerySet.update`. That skips encryption. Save through the model.
- Do not rotate `DJANGO_SECRET_KEY`. A new secret makes every existing HMAC look like a different number, and the unique rule stops matching the rows already stored.

The country stays a plain two-letter column. It is not the number. The HMAC input is the country plus the compact number.

## What each reader does after

The screens do not change. They already receive the number from Python. After the field change, the ORM decrypts on read. Nobody queries the ciphertext.

| Place | Today | After |
| --- | --- | --- |
| Mask | 13 bullets, `•••••••••••••`. A value of only bullets is not saved (`backend/members/ssn_mask.py:8-20`, `backend/members/serializers.py:333-339`, `backend/clubmgmt/serializers.py:191-202`). | Same. The mask is applied after decrypt. |
| Eye | `POST /api/members/<id>/social-security-number/reveal/` returns the stored number (`backend/members/views.py:116-135`). Staff reveal is audited without the number. A member opening their own number is not audited. | Same. The view reads the decrypted field. |
| Member retrieve | The list omits the number. Retrieve adds the mask for the member, an LTF admin, or a club admin of that club (`backend/members/serializers.py:207-211` and `:625-646`). A coach and finance do not get the field. | Same. |
| Subsidies page and dossier | Masked (`backend/clubmgmt/subsidies.py:712-723`). | Same. |
| Ministry CSV and XLSX | The full number (`backend/clubmgmt/subsidies.py:234`, `:733-741`, `:842-849`). | Same. The file is built from the decrypted value. |
| Staff "Download member data" | Masked unless `include_number=1`. That choice is audited as `numbers_included`, without the number (`backend/members/club_data_views.py:239-267`, `backend/members/club_data_export.py:996-1024`). | Same. |
| Member's own download | Full number in CSV, XLSX, and JSON. PDF stays masked (`backend/members/club_data_export.py:996-1007`). | Same. |
| Club spreadsheet and JSON | The number is not a column (`backend/members/club_data_export.py:24-37`). | Same. Do not add it. |
| Club PDF | 13 bullets (`backend/members/club_data_export.py:424-429` and `:861-867`). | Same. |
| Django admin | The change form shows the mask. A masked submit keeps the stored number. The list does not include the field. The history page does not contain the number (`backend/clubmgmt/admin.py:26-61`). | Same. Keep a single-line input. Do not add `search_fields` on the number. Checksum and `ssn_taken` still run on the typed value (`backend/clubmgmt/admin.py:39-55`). |
| Checksum, sex, date of birth | `validate_ssn` and `birth_agrees` run on the plaintext before save (`backend/members/ssn_countries.py:216-219` and `:256-263`). Card check and "mark verified without a card" read the stored number in Python (`backend/members/verification.py:310-318` and `:564-593`). | Same. They never search the column. |
| Search and filters | The member list searches name, email, licence, and belt (`backend/members/views.py:249-258`). It does not search the number. Filters are active and issue, not the number. | Same. Typing `1893120105732` into search must not find the member. |
| Import | Preview is masked. Matching uses `ssn_hmac` and `ssn_key`. Stored numbers are not loaded or decrypted to match a row. | Same. Preview stays masked. A clash is still `ssn_taken`. A date of birth that does not match the date in the number is `dob_mismatch` and the row is not saved (`docs/specs/data-exchange.md`). |
| Import undo snapshot | The previous number sits in plaintext JSON for 72 hours (`backend/members/models.py:672` and `:698`, `backend/members/club_data_import_commit.py:21` and `:252`). Undo is refused after that, but the JSON is not deleted. | Encrypted with the same `EncryptedTextField` and `FERNET_KEYS`. No plaintext number in a snapshot. See Existing rows. |
| Licence cards and letterheads | They do not read the number. | Do not touch those files. |
| Enrolment PDF | Already 13 bullets, and the submission is already encrypted. | Approval copies the decrypted applicant number onto the member record, which then encrypts it and sets `ssn_key`. |

## Existing rows

Changing the column to text does not encrypt the bytes already stored. A plaintext value that no key can decrypt is returned as itself (`backend/licenses/fields.py:55`), so the app still reads old rows until they are rewritten.

Do the rewrite in a management command, not inside the migration. The migration adds `ssn_key`, swaps the unique constraint, and widens the column. It is not reversible: a Fernet token does not fit in 20 characters, and this work must not write the number back in the clear. The reverse operation refuses.

The command:

- Refuses, and writes nothing, when the key list is empty. The message is "Encryption key is not configured."
- Walks member records in batches of 200, by primary key.
- For a row that is still plaintext, checks the number, writes `ssn_key`, and saves through the model so the field encrypts.
- Skips a row the current keys already decrypt.
- Stops with a non-zero status if two rows share an HMAC. It prints the count and the record ids. It does not delete or merge.
- `--dry-run` prints counts only and writes nothing.
- Encrypts an import snapshot that is still inside the 72-hour undo window, by saving it through `EncryptedTextField`.
- Clears a snapshot older than 72 hours. Undo is already refused (`backend/members/club_data_import_commit.py:21`), so those copies are purged. They are not left as plaintext and they are not kept as ciphertext.

`ClubDataImportBatch.snapshot` is a JSON field today (`backend/members/models.py:698`). It becomes an `EncryptedTextField`. New imports write the snapshot that way. The previous number is never stored in the clear.

Dry-run output looks like this, with no number in it:

`member records with a number: 12. already encrypted: 0. left in the clear: 12. duplicate groups: 0. snapshots to encrypt: 1. snapshots to clear: 3.`

Until that command finishes, a database dump can still contain a plaintext number on a member row the command has not reached, or in a snapshot it has not encrypted or cleared.

## Keys and backups

To rotate a Fernet key later, put the new key first in `FERNET_KEYS` and keep the old key in the list. New saves use the first key. Old rows still open with a later key (`backend/licenses/fields.py:24-28` and `:47-55`). Remove the old key only after a rewrite has saved every row with the new key. That later rotation is not this rollout.

This rollout, in order:

1. Merge the HMAC pull request and the encryption pull request.
2. Deploy.
3. In Coolify, set `FERNET_KEYS` with a new key first and the key the app currently derives from `DJANGO_SECRET_KEY` still in the list. Do not drop the derived key. This spec does not write either value.
4. Redeploy, so the running app uses that list.
5. On the backend terminal, with no `docker` prefix: `python manage.py encrypt_member_ssn --dry-run`
6. Then the same line without `--dry-run`.

`DJANGO_SECRET_KEY` is not rotated in this work. The HMAC from #340 depends on it. The rewrite is this one-off command, not a data migration, and it is irreversible.

A database dump of the column is ciphertext after the command. Restoring it needs the same `FERNET_KEYS` the app used, including the derived key while it is still in the list. The HMAC cannot be turned back into the number. A dump taken before the command is still plaintext and must be kept as secret as the key. The command never prints a number, and neither does a migration.

## Risks

- Shipping the encrypted column before `ssn_key` is unique lets two members store the same number. The HMAC constraint lands first.
- `QuerySet.update` on the number writes plaintext. The app and the command save through the model.
- From the deploy until the command finishes, old rows are still readable in a dump.
- A blank `FERNET_KEYS` on Coolify already encrypts onboarding with a key derived from the secret. Pointing `FERNET_KEYS` at a new key without keeping that derived key makes those rows, and any member rows encrypted with it, unreadable.
- Until the command finishes, a snapshot can still hold a plaintext number. After it, in-window snapshots are ciphertext and older snapshots are empty.

## Decisions

Decided 8 Dec 2026. Nothing here is still open.

1. The 72-hour import undo snapshot is encrypted with the same `EncryptedTextField` and `FERNET_KEYS`. The command encrypts snapshots still inside that window and clears older ones. No plaintext number remains in a snapshot.
2. Before the command, production sets an explicit `FERNET_KEYS` in Coolify. The new key is first. The key derived from `DJANGO_SECRET_KEY` stays in the list. No key value is written in this spec.
3. `DJANGO_SECRET_KEY` is not rotated in this work. The HMAC from #340 depends on it.
4. The rewrite is the one-off Coolify command above, not an automatic data migration. It is irreversible.
5. The country column stays plaintext.

## Build order

This file is the docs pull request. The code is three later pull requests, each from `develop`, not stacked.

1. Add `ssn_key`, write it on every save, and move `member_ssn_taken`, `MemberRecord.save`, and the unique constraint off the plain column. The column stays plaintext. Tests use `1893120105732`.
2. Switch the member column to `EncryptedTextField`, and store the import snapshot with the same field. A save that writes a number refuses when the key list is empty. Add `encrypt_member_ssn` with `--dry-run`. The command encrypts member rows, encrypts snapshots still inside 72 hours, and clears older snapshots. Do not run it from the migration.
3. Point import matching at `ssn_key`. A row whose date of birth does not match the date encoded in the number is `dob_mismatch` and is not saved, the same `birth_agrees` check as the join form (`docs/specs/data-exchange.md`). Tests still cover the mask, the eye, the ministry file, `include_number`, the admin form, the checksum, and that search does not find `1893120105732`.
