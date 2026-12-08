# Conceal the social security number

Status: as built on develop, 7 Dec 2026. What follows is in the repo unless a gap is marked. Examples are not real people. The copy keeps saying social security number. It does not call the card an identity card.

## Mask

The mask is a fixed 13 bullets, `•••••••••••••`, with no visible digit. An empty value stays empty. The length does not follow the stored number, and letters are not left visible either.

`backend/members/ssn_mask.py:1-15` and `frontend/src/lib/mask-secret.ts:1-14`.

Last-four was rejected. A Luxembourg matricule is the birth date plus five digits (`backend/members/ssn_mask.py:3-5`). Showing the last digits, or a mask whose length follows the stored value, gives most of the number away. The same mask is used for Luxembourg, Germany, France, and Belgium.

A masked value is never written back. On the member serializer a value made only of bullets is dropped on update, and cleared on create (`backend/members/serializers.py:317-323`). The club-record serializer drops it the same way (`backend/clubmgmt/serializers.py:198-202`).

## Who receives it

The member API adds the number only on retrieve, and only as the mask (`backend/members/serializers.py:609-630`). The field is write-only, so a list does not include it (`backend/members/serializers.py:191-195` and the early return at `615-616`). The club-record API always returns the mask (`backend/clubmgmt/serializers.py:191-196`).

Who may see that mask, and who may reveal the stored number:

- The member themself, including a minor account on their own record (`backend/members/serializers.py:90-95`).
- An LTF admin (`backend/members/serializers.py:96-97`, through `is_ltf_manager`).
- A club admin of that member's club (`backend/members/serializers.py:98`).

A coach and a finance desk do not get the field on retrieve (`backend/members/test_member_identity.py:66-71`). Reveal is `POST /api/members/<id>/social-security-number/reveal/` (`backend/members/views.py:116-135`, called from `frontend/src/lib/member-verification.ts:41-46`). A staff reveal is audited as `member.social_security_shown` with the actor and the member, and the log does not contain the number (`backend/members/views.py:123-130`, `backend/members/test_member_identity.py:169-177`). The member opening their own number is not an audit event (`backend/members/views.py:120-123`, `backend/members/test_member_identity.py:186-190`). A coach receives 403 (`backend/members/test_member_identity.py:178-180`). Finance uses the same gate and receives 403 (`backend/members/views.py:120-122`).

## The field

`SecretNumberField` (`frontend/src/components/members/secret-number-field.tsx`) is the shared control.

- Eye while hidden, EyeOff while visible, with the label beside the icon (`secret-number-field.tsx:105-109`).
- Show number / Hide number, Afficher le numéro / Masquer le numéro, Nummer anzeigen / Nummer verbergen, Nummer weisen / Nummer verstoppen (`frontend/src/messages/en.json:6110-6111`, `fr.json:6110-6111`, `de.json:6110-6111`, `lb.json:6110-6111`). `aria-pressed` is true while the number is visible.
- It hides again after 30 seconds (`secret-number-field.tsx:13` and `60-66`), and when the member id changes (`49-52`). A second press hides it at once (`72-74`).
- The button is absent when `canReveal` is false (`105` and `secret-number-field.test.tsx:106-118`). The club member form and the club-record panel pass `canReveal` (`member-form-panel.tsx:603-614`, `member-club-record-panel.tsx:935-946`). The server still refuses a coach or a finance desk.
- A labelled `FieldLock` sits beside the label (`secret-number-field.tsx:103`, `field-lock.tsx:11-18`). Locked / Verrouillé / Gesperrt / Gespaart, and Can be edited / Peut être modifié / Kann geändert werden / Kann geännert ginn (`en.json:6108-6109` and the same keys in fr, de, and lb). The icon is not a button. It uses the foreground and muted tokens, not red.
- The same lock is on last name, first name, sex, date of birth, and the country of the number (`member-form-panel.tsx:416-420`, `438-442`, `460-464`, `546-550`, `568-572`).

While the mask is showing, the input is read-only, so a paste does not store the bullets (`secret-number-field.tsx:93-94` and `112-124`). Editing happens only while the number is revealed and the field is unlocked.

## Where it appears

| Surface | On develop | Where |
| --- | --- | --- |
| Join review | Masked, 13 bullets. The person still types their own number on the earlier step. | `frontend/src/components/join/adult-join-form.tsx:586` and `:416` |
| Enrolment PDF | 13 bullets. The file is encrypted at rest. | `backend/clubmgmt/enrolment_pdf.py:25` and `:174`; `backend/clubmgmt/onboarding_models.py:183-184` |
| Documents list | Omitted. Names and dates only. | `backend/clubmgmt/enrolment_pdf.py:99-122` |
| Club CSV, XLSX, and JSON | Omitted. The member columns do not include the number. The export audit records `social_security_numbers: false`. | `backend/members/club_data_export.py:24-37`; `backend/members/club_data_views.py:129` |
| Club PDF | The 13-bullet mask, one line per member who has a number. | `backend/members/club_data_export.py:424-429` and `:865-867`; `backend/members/tasks.py:37-41` |
| Member's own CSV, XLSX, and JSON | The full number. | `backend/members/club_data_export.py:1015-1018` |
| Member's own PDF | The 13-bullet mask. | `backend/members/club_data_export.py:1002-1004` |
| Import preview | Masked. | `backend/members/club_data_import.py:915` and `:985-991` |
| Import undo snapshot | The full previous number, in a JSON field on the server, for 72 hours. | `backend/members/club_data_import_commit.py:21` and `:245`; `backend/members/models.py:697` |
| Audit log | A key that matches `social_security` is dropped. `ssn_changed` stays, as a boolean, without the number. | `backend/ops/audit_redact.py:8-18` |
| Licence cards | Not printed. | `backend/licenses/card_rendering.py` does not read the number |
| Letterheads | Not printed. | `backend/licenses/pdf_utils.py` does not read the number |
| Emails | No template includes the number. | No HTML template under `backend/templates` contains it |
| Member lists | Omitted. | `backend/members/serializers.py:615-616`. The club members page has no such column |

## Still in the clear

These are gaps. They are not mistakes in the mask above.

- The Subsidies page shows the youth national id in an editable box, and the dossier API returns it in full (`frontend/src/app/[locale]/dashboard/club/subsidies/page.tsx:794-802`, `backend/clubmgmt/subsidies.py:234`). The ministry CSV and XLSX write that same full value (`backend/clubmgmt/subsidies.py:712-728` and `:822-835`).
- Django admin lists a member record without the number (`backend/clubmgmt/admin.py:21-23`). The change form is the default model form, so the plaintext field is on that page.
- A club admin's "Download member data" has no switch. Spreadsheet and JSON omit the number. The PDF uses the mask. There is no audited way to include the full number on purpose.
- The member's own screens do not use `SecretNumberField` yet. Reveal already works on the API for that member, and a self-reveal is not audited (`backend/members/views.py:120-123`). The eye control is only on the club member form and the club-record panel. Faustino decided on 7 Dec 2026 that the member's own record must have it. That is remaining work (d), not an optional extra.

## Encryption

Onboarding submissions store the number with `FERNET_KEYS` (`backend/clubmgmt/onboarding_models.py:156`, `backend/licenses/fields.py:81-88`). The enrolment PDF file is encrypted the same way (`backend/clubmgmt/onboarding_models.py:183-184`).

`MemberRecord.social_security_number` is still a plain `CharField` (`backend/clubmgmt/models.py:167`). The import undo snapshot keeps the previous number in plaintext JSON for 72 hours (`backend/members/models.py:697`, `backend/members/club_data_import_commit.py:21` and `:245`).

## Decisions (7 Dec 2026)

Faustino decided:

1. The ministry youth CSV and XLSX keep the full number. The Subsidies page and the dossier API mask it, with the same reveal control for a club admin and an LTF admin. That reveal is audited and does not log the number.
2. Club-admin "Download member data" stays masked by default. A deliberate, audited option may include the full number. A member downloading their own data keeps the full number. Today that full number is already in the member's own CSV, XLSX, and JSON. Their own PDF stays masked.
3. A member must be able to see their own number on their own record. The control is `SecretNumberField`: Eye and EyeOff, hide after 30 seconds, using `POST /api/members/<id>/social-security-number/reveal/`. That endpoint already allows the member themself. A self-reveal stays unaudited, as it is today (`backend/members/views.py:120-123`, `backend/members/test_member_identity.py:186-190`). Decided 7 Dec 2026, 16:37.

## Remaining work

Each item is its own small pull request. This file does not build them.

- (a) Subsidies screen and dossier API: mask the number, and add the reveal control for a club admin and an LTF admin, audited. The ministry file stays in full.
- (b) Django admin: the MemberRecord change form masks or hides the number.
- (c) Staff download: mask by default, with an audited option to include the full number.
- (d) Required: `SecretNumberField` on the member's own record. Eye and EyeOff, hide after 30 seconds, using the existing reveal endpoint. No audit event for a self-reveal. Decided 7 Dec 2026, 16:37.
- (e) Encrypt `MemberRecord.social_security_number` at rest. Spec: `docs/specs/ssn-encryption.md`. The mask, the eye, and the lock do not wait for that.

Import and export rules stay in the data-exchange spec (PR #248, `docs/specs/data-exchange.md`). The table above is only so a later change does not put the full number back into a preview, a club spreadsheet, a club PDF, or the audit log.
