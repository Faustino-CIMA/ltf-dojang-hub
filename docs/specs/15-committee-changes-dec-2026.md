# Committee changes, 9 December 2026

Status: spec only. No app code until this spec is merged and the maintainer says go. Nothing in this pull request changes the app, the database, or a dependency.

The LTF committee decided these seven points on 9 Dec 2026. Faustino decided the rest on 10 Dec 2026, including the signature name, the purge of stored health data, the re-exam year, and regenerating signed enrolment PDFs that already contain a health section. Nothing in this spec is still open.

The fourteen spec files already in `docs/specs/` have no number in the name. This file is number 15 so the next spec can follow it.

Examples are fake. Example Dojang, Lea Keller, and Ada Keller are not real people. Amounts such as 300.00 EUR are examples, not a club's fees.

Parent notes: [Club member onboarding](club-onboarding.md), [Enrolment PDF and Documents](enrolment-documents.md), [Media consent badge](media-consent-badge.md).

## In plain words

1. The health badge stays. It shows only the outcome of the Luxembourg contrôle médico-sportif, and only for a member marked Is competing. Every other health field and section is removed.
2. Before someone agrees or declines photo publishing, the form shows the official text of Articles 6(1)(a), 7, 8, and 13, then a short summary. Neither choice is pre-ticked. This build does not wait.
3. Written-out sex labels use the committee's words. Abbreviations and signs stay as they are.
4. Onboarding starts by picking a language, a language switch keeps what was typed, and each member can have a communication language.
5. Mandatory fields are marked, with a legend.
6. The signature step stops asking the person to type their name again, unless Faustino finds a legal reason to keep that.
7. The onboarding form shows the membership fee and the license fee as information. Nothing on that form creates an invoice. Decided 10 Dec 2026.

## Protected paths

None of the build pull requests below edit a protected file.

| File | Why this work leaves it alone |
| --- | --- |
| `backend/licenses/card_rendering.py` | A license card prints sex as `M` or `F`. That is an abbreviation. This spec does not change cards. |
| `backend/licenses/stripe_adapter.py` | No payment change. |
| `backend/clubs/display_dates.py` and `frontend/src/lib/date-display.ts` | Dates stay as they are. The enrolment PDF already calls the date helpers. Removing the health section edits the enrolment template, not these files. |
| `backend/imports/views.py`, `backend/setup/dates.py`, `frontend/src/lib/import-date-format.ts` | Import and export keep sex as `M` or `F`. They have no medical column. |
| `.github/workflows/protected-paths.yml`, `.github/scripts/protected-paths.js`, `.github/scripts/protected-paths.test.js`, `.github/CODEOWNERS` | Untouched. |

No pull request in this plan needs the `faustino-ok` label for the list above. Printing a written-out sex word on the license card would touch `card_rendering.py` and would need Faustino. This plan does not do that.

The médico-sportif reader is a separate rule, added 10 Dec 2026. It must not edit the card-verification files `frontend/src/lib/card-ocr.ts`, `frontend/src/lib/card-read.ts`, or `frontend/src/components/members/member-verify-screen.tsx`. Those files are not on the list above. Faustino still treats an edit to that verification path, or to the existing health-answer code when the change is not the removal described here, as a protected path: stop and ask, and do not add the files to the protected-path script in the same pull request, because that script is itself protected. A new reader module, and the removal of the old health questions, do not touch the CI list. The certificate pull request may add `pdf.js` and French tesseract data. It does not upgrade `tesseract.js`. This documentation pull request changes no package.

## How the work is split

Each build is its own pull request onto `develop`. None of them stacks. No lockfile and no package upgrade. Fake data only.

1. This spec. Documentation only.
2. Remove every health field except the contrôle médico-sportif outcome. Add that outcome, the Is competing flag, the badge, and the November reminder. Ship the purge command, including the step that regenerates stored enrolment PDFs. Do not run the delete or the regeneration in CI.
3. Written-out sex labels.
4. Onboarding language step, in-memory draft, and the member's communication language.
5. Required-field marks on onboarding. After 4, so the steps match.
6. Signature name. Approved. Remove the retype field and show the name read-only.
7. Fee display on the onboarding tab and the public join overview. Information only. No invoices.
8. Photo-publishing consent, with the official article text and the short summary. It does not wait until last. A code comment marks the copy for a later legal review. The screen ships as written.

Faustino decided to purge stored health data and to regenerate the signed enrolment PDFs that already contain a health section. The command is part of pull request 2. He runs the delete and the regeneration himself, after the dry-run counts, from the Coolify terminal. The pull request does not run them.

## 1. Health

The committee decided that no medical information about members may be collected. Faustino kept one exception on 10 Dec 2026: the outcome of the Luxembourg contrôle médico-sportif.

### What the code does today

There is no field named medication. Allergy is one row in a question list, not its own column.

Health questions. `HealthQuestion` (`backend/clubmgmt/onboarding_models.py`) is a federation catalogue. Migration `backend/clubmgmt/migrations/0051_health_question.py` creates it. `0052_seed_health_questions.py` seeds six codes, in order: `diabetes`, `epilepsy`, `asthma`, `heart_condition`, `allergy`, `other`. Only `other` allows a free-text note. A club cannot add a question. The public overview sends the list as `health_questions` (`backend/clubmgmt/onboarding_public.py`).

Join form. The adult wizard has a Health step (`frontend/src/components/join/adult-join-form.tsx`). The child form asks the same questions for the guardian, when they are also joining, and for each child (`frontend/src/components/join/child-join-form.tsx`). The person ticks "No to every question" or one or more conditions. "Other" requires a summary. Any answer requires a health-consent tick. The médico-sportif file is hidden, optional, or required from the club setting, and the page links to `https://sports.public.lu/fr/programs/medico-sportif.html`.

Join copy, in `Join` in `frontend/src/messages/{en,fr,de,lb}.json`: `wizardHealth`, `reviewHealth`, `healthTitle`, `healthNone`, `healthSummary`, `healthSummaryHint`, `healthConsent`, `medicoLink`, `medicoFile`, and the errors `summary_required`, `summary_refused`, `health_unknown`, `health_conflict`, `health_consent`, `medico_required`, `medico_invalid`.

API. `backend/clubmgmt/onboarding_adult.py` reads `health_codes`, `health_none`, `medical_summary`, `health_consent`, and the `medico` file. `backend/clubmgmt/onboarding_child.py` reads the same with a `guardian_` prefix and per-child fields. Unknown codes return `health_unknown`. Ticking none and a condition returns `health_conflict`. A summary without the consent tick returns `health_consent`.

Stored on the waiting application.

| Where | Fields | Migration |
| --- | --- | --- |
| `OnboardingSubmission` | `health_answers`, `medical_summary` (encrypted text), `medico_file` | `0049_onboarding_submission.py` |
| `OnboardingApplicant` (guardian or child) | `health_answers`, `medical_summary`, `medico_file` | `0058_onboarding_applicant.py` |
| `ClubOnboardingSettings.medico_requirement` | `hidden`, `optional`, or `required` | `0046_onboarding_settings.py` |

`health_consent` is a boolean inside the application JSON and the encrypted audit payload. It is not its own column.

After approval. `backend/clubmgmt/onboarding_approve.py` copies the answers onto `MemberHealthNote` (`health_answers`, `medical_summary`, one row per member). Migration `0059_member_health_note.py`. The plain `MemberRecord.medical_notes` text stays empty on that path. The médico file stays on the application. It is not copied onto the member.

Member record. `MemberRecord.medical_notes` is a plain `TextField`, created in `0001_club_management.py`. `MemberRecordSerializer` returns it. The club record panel edits it (`frontend/src/components/clubmgmt/member-club-record-panel.tsx`, copy key `medicalNotes`). Django admin on `MemberRecord` uses every field, so the notes box is on that form (`backend/clubmgmt/admin.py`).

Check-ups. `MedicalCheckup` is `checked_on`, `valid_until`, `notes`, and `created_at`, also from `0001_club_management.py`. `MedicalCheckupViewSet` and `MedicalCheckupSerializer` expose it. Django admin lists it. The same member panel can add a check-up and its notes.

Enrolment PDF. `backend/templates/clubmgmt/enrolment_pdf.html` has a Health section: each ticked condition, or "No known conditions", the summary, and "Medical certificate handed in" as Yes or No. The consent table can include "Health data processing". Labels live in `_ENROLMENT` in `backend/clubs/document_copy.py`: `health`, `health_none`, `condition`, `summary`, `medico`, `health_consent`. `backend/clubmgmt/enrolment_pdf.py` builds those rows from `HealthQuestion` and from the encrypted answers. A PDF already stored is not built again.

Export and import. The club data export does not write `medical_notes`. A test asserts the words are absent (`backend/members/test_club_data_household.py`). The import columns do not include health. Deleting a member already removes the health note and the médico file from storage (`backend/members/deletion.py`). The signed PDF is kept.

Club settings. The onboarding tab (`/dashboard/club/settings?tab=onboarding`, `frontend/src/components/clubmgmt/club-onboarding-settings.tsx`) has the médico-file requirement. The API is `medico_requirement` on `backend/clubmgmt/onboarding_views.py`.

The old health badge is not this badge. [Club member onboarding](club-onboarding.md) still describes health questions, a GDPR Article 9 tick, a médico-sportif file, and "Spec 2, Health Badge and Médico-sportif Tracking": a green, yellow, and red badge, a cleared-to-train flag, and category A check-ups, read from `MemberHealthNote`, and shown to coaches. That badge is not built. Faustino decided on 10 Dec 2026 that a badge stays, and that it shows only the official outcome of the Luxembourg contrôle médico-sportif. The questions, the file, the notes, the three colours, and coach access are not built. The health pull request adds a short note at the top of `club-onboarding.md` saying those sections are withdrawn by this spec. It does not rewrite the old sections.

These are not member medical records. Leave them.

- Emergency contacts. `MemberContact.is_emergency` and `is_primary`, the join contact rows, and the Emergency contacts section of the enrolment PDF. They are a name, a relation, and a phone. Recommended: keep them.
- The German social-security check that refuses a health-insurance card number (`health_card` in the join messages, `backend/members/ssn_countries.py`). That checks the number type. It does not store a diagnosis.
- `SubsidyCase.medical_fee` (`0010_subsidy_files_and_costs.py`). This is a money amount on a subsidy file, printed as "Frais medicaux". It is not a member's conditions, allergies, or certificate. Recommended: leave the amount. Renaming the label is a separate decision.
- Height and weight on competition teams. They are not a health questionnaire.

### What Faustino decided (10 Dec 2026)

The health badge stays. It reflects only the outcome of the Luxembourg contrôle médico-sportif, as published on sports.public.lu and guichet.public.lu. Every other health-related field and section is removed from forms, the API, admin, exports, and the PDF.

Faustino described the real document on 10 Dec 2026, in words only. No value from that sample is copied here. The examples below are synthetic.

The official document is not a certificate for one member. It is a one-page A4 PDF list, which can run to more pages, titled "Conclusions des examens médico-sportif". The Service Médico-Sportif (Ministère des Sports, Strassen) issues it to the club. The file is generated: Creator "Designer 6.4", Producer "Adobe Experience Manager forms output". It has a text layer. Read that layer with pdf.js on the device, or with pdfminer or pdftotext on the server, in memory. OCR with the existing tesseract.js is only the fallback for a photo or a scan. The frontend does not depend on pdf.js today, so that pull request may add it. It does not upgrade tesseract.js. The reader is a new module. It does not edit `frontend/src/lib/card-ocr.ts`.

The header, top right, is the club name and the club's postal address. The title is followed by the club name again. The table columns, in order, are "Nom Prénom" (LASTNAME Firstname), "Matricule" (the 13-digit Luxembourg number), "Date de naissance" (`DD/MM/YYYY`), "Discipline(s)" (for example TAEKWONDO), "Date de l'examen" (`DD/MM/YYYY`), "Conclusion" (Apte, Apte temporairement, Inapte temporairement, or Inapte), and "Date de réexamen", which is a year only, for example 2027. One row per athlete. The footer has the Service Médico-Sportif address, phone, an email at sp.etat.lu, and the website, plus the issue date (`DD/MM/YYYY`, bottom left) and "Page x of y".

The words the reader looks for, and does not show:

| Digit | Conclusion on the list | English meaning, not shown |
| --- | --- | --- |
| 0 | Apte | fit |
| 1 | Apte temporairement | temporarily fit |
| 2 | Inapte temporairement | temporarily unfit |
| 3 | Inapte | unfit |

Store only the digit, the examination date, and the re-exam year. No diagnosis, no note, no summary, no matricule, and no file. One current row per member. A new result replaces the old one. Faustino confirmed on 10 Dec 2026 that a result is valid until 31 December of the re-exam year. The badge returns to an outline on 1 January of the next year.

The main flow is a club admin uploading the list for their club.

1. Accept it only when the title, the Service Médico-Sportif footer, and those column headers are present, and the club name in the header and after the title matches the uploading club. Metadata may support that check. A file that has the title, the footer, and the headers is not refused only because the metadata is missing. Any other file is refused. No row is read from it.
2. Match each row to a member by the matricule, through `ssn_hmac` in `backend/members/ssn_identity.py` and `MemberRecord.ssn_key`. The lookup is the HMAC of `LU` and the compact 13 digits. The matricule is not stored and not logged. The date of birth on the row must be the same calendar day as the member. A match with a different date of birth is not applied.
3. Accept a row only when Discipline(s) contains TAEKWONDO, compared without regard to case. Any other discipline is skipped. It is not an unmatched member.
4. Store the digit, "Date de l'examen", and the re-exam year.
5. Show a preview: how many rows matched, how many taekwondo rows did not match, and for each match the member id and a badge colour. Not the conclusion word, not the matricule, and not the name taken from the file. The admin confirms. Until then nothing is written to the member. The file bytes are dropped as soon as the preview is built. Confirm writes the digits. Cancel writes nothing. Either way the file is not kept.
6. A member, or a guardian for one minor, may upload the same list. Only the row for that member is applied, and only after the same document checks and the same club-name check. Every other row is ignored and never stored. The answer says whether their row was applied. It does not say how many other rows were on the list.
7. Unmatched taekwondo rows are a count only. No names.

A read of the whole file fails, and nothing is stored, when the title, the footer, or the column headers are missing, or the club name does not match. A single row is skipped, and counted unmatched if it is taekwondo, when the conclusion is missing or not exactly one of the four, the examination date or the re-exam year is missing or ambiguous, or the matricule is not 13 digits. The message does not repeat a name, a matricule, a conclusion, or a digit. Nothing from the failed read is kept as a suggestion.

A club admin or LTF, and only they, get a manual fallback when the file cannot be parsed. The control offers the digits 0, 1, 2, and 3 and the colours, the examination date, and the re-exam year. Not the words. The form is empty. A member or a guardian has no manual entry.

Reading on the device uses pdf.js for a text layer. A photo or a scan uses tesseract.js. If the device cannot read it, the server may read the bytes in memory only. It does not write them to disk, to storage, or to a log, and it drops them before the response is sent. The preview, if the server built it, holds member ids and colours only.

The examination stays mandatory only for a competition licence, from age 7 up to and including 50, on the Luxembourg date. Nothing already in the app is that switch.

- `Member.primary_license_role` and `secondary_license_role` include Athlete (`backend/members/models.py`). That is the function printed on a licence. It is not a declaration that this person competes this season, and changing it would change the licence.
- `ClubTeam` is kyorugi or poomsae, and `ClubTeamMembership` is athlete or coach (`backend/clubmgmt/teams.py`). That roster is one team. A member can compete without a current team row, and a team row can be for one event.
- `License` and licence orders mean a licence was bought. `LicenseType` has a name and a code, and no competition flag. Holding a licence is not the same as competing.
- Do not reuse those. Add `Member.is_competing`, default false.

The control is a checkbox or switch near the top of the member page (`frontend/src/app/[locale]/dashboard/club/members/[id]/page.tsx`) and of the edit panel (`member-form-panel.tsx`). The labels are: en "Is competing", fr "Participe à la compétition", de "Nimmt an Wettkämpfen teil", lb "Hëlt u Competitioune deel". A club admin of that club can set it. The member cannot. A coach cannot. A view-only desk cannot.

When a club admin turns it on, and the member is aged 7 through 50, the member is told that a médico-sportif examination is now mandatory for a competition licence. The notice is in the app, and an email goes out in the member's communication language, or the club language, or English. The email and the notice link to https://guichet.public.lu. For a minor, the email goes to the legal guardians instead of the child: contacts whose relation is mother, father, or guardian and who have an email. The language is the minor's communication language. If no guardian has an email, nothing is emailed and the screen says so. Turning the flag off sends nothing.

The badge is shown only when Is competing is on. Age does not hide it. A competing member under 7 or over 50 still has the badge, and does not get the mandatory-exam notice. Everyone with the flag off has no badge.

The badge colour, for the people who may see it:

| State | Badge |
| --- | --- |
| No row | Outline, no fill |
| Digit 0, and 31 December of the re-exam year is today or later | Green |
| Digit 1 or 2, and 31 December of the re-exam year is today or later | Amber |
| Digit 3, and 31 December of the re-exam year is today or later | Red |
| On 1 January of the next year, or any later day | Outline again, whatever the digit was |

The end date is 31 December of the re-exam year. Faustino confirmed that on 10 Dec 2026. On 1 January of the next year the badge is an outline again.

Red is normally reserved for form errors. Using red for digit 3 is a deliberate exception, decided on 10 Dec 2026. The outcome is never shown as text: not in the interface, not in exports, not on a PDF, not in an email, not in the API for anyone who is not a club admin or LTF, and not in a log. The member and their guardian receive a colour only, not the digit and not the word. Club admins and LTF may receive the digit, because they type it, and they still do not receive the word. The examination date may be shown as `DD.MM.YYYY`, and the re-exam year as a year, to the same people who may see the colour. An outlined badge does not say "expired".

Who may see the colour: the member, a guardian of that member, the club admins of that member's club, and LTF. A guardian is a signed-in person linked as guardian, mother, or father, or the guardian on the child enrolment. A coach, finance, and any other club do not see the badge. Someone outside that list does not get a grey placeholder.

Even this digit is arguably health data under GDPR Art. 9. This spec does not quote that article. The lawful basis is the licence obligation, not consent. The certificate itself is not kept.

### November reminder

A Celery beat job runs on 1 November at 06:10, Europe/Luxembourg. `CELERY_TIMEZONE` is already that zone, and `CELERY_BEAT_SCHEDULE` in `backend/config/settings.py` is where the other jobs live. The new entry is not a protected path.

The job is idempotent per club per year. A row for that club and that year is written first. A second run the same year finds the row and sends nothing again. It emails each club admin, using `send_resend_email` in `backend/accounts/email_utils.py`, the same path as the other club mail. It also opens one in-app notice for the club, a new kind on `AdminNotice`, which today only has picture review and picture rejected. The email links to a page for that club.

The page lists competing members aged 7 through 50 who need an exam. A member needs an exam when any of these is true: there is no outcome row, 31 December of the re-exam year has passed, the re-exam year is the coming year or earlier, or the digit is 1 or 2. On 1 November the coming year is the next calendar year. In November 2026, a re-exam year of 2027 or earlier is on the list. The list shows the member's name and the badge colour. It does not show the conclusion word or the digit.

Every row starts selected. The admin can clear some. Members already reminded this season show the date and start unselected. The admin's click sends one email per selected member, in that member's communication language. For a minor, the emails go to the legal guardians instead, and the child is not emailed. Nothing on this page is sent by the November job. The job only reaches the club admins.

Each send stores the date on that member, who sent it, and the season year. The page can show "last reminded". A second click does not mail someone again unless the admin selects them.

Tests use Example Dojang and KELLER Lea only. No real address. The job run twice in one year writes one club row and one admin email. The list for a digit of 0 and a re-exam year after the coming year is empty. A digit of 1 is listed, with a colour and without the word. Sending records the date. A minor's email goes to the guardian address `lea.keller@example.test` and not to the child.

### What to change

Remove the other health fields from the join forms, the join API, the member club-record panel, Django admin, exports, and PDFs generated from now on. Add the outcome and the badge beside that removal.

- The adult wizard drops the Health step. The child form drops the health and médico blocks. Emergency contacts stay.
- The API does not read `health_codes`, `health_none`, `medical_summary`, `health_consent`, or a médico file. If an old client still sends them, they are ignored and nothing is written. A new submission stores empty health columns and no médico file. Approval does not create a `MemberHealthNote`.
- The onboarding tab drops the médico requirement. The column can stay unused until a later purge.
- The member panel drops medical notes and the old check-up notes. The serializer stops returning `medical_notes` and `MedicalCheckup`. Django admin hides `medical_notes` and drops the `MedicalCheckup` screen.
- A new model, one row per member, holds `outcome` as a digit 0 to 3, `examined_on`, and `reexam_year`. There is no text column, no matricule column, and no file column. The club data export does not gain a health column. It already omits `medical_notes`.
- A PDF generated after this change has no Health section and no "Health data processing" row. The outcome is not printed on it. `enrolment_pdf.py` and `enrolment_pdf.html` change. `display_dates.py` is called for the date and is not edited. `card_rendering.py` is not edited.
- A PDF already stored is regenerated by the purge, as below. It is not edited in place.
- The old catalogue, the encrypted columns, `medical_notes`, `MedicalCheckup`, and the médico files stay on disk. Removing them from the screens is not the same as deleting what is already there. `Member.is_competing` is a new boolean. No licence column is added.

### Data already stored

Faustino decided on 10 Dec 2026 to purge it, and to regenerate every stored signed enrolment PDF so the health section is gone. The purge of the fields is irreversible. It does not touch the new outcome row (`outcome`, `examined_on`, `reexam_year`). It does not touch `SubsidyCase.medical_fee`, which is a money amount. It does not touch `HealthQuestion`, which is the old question list and holds no person's answer. A later migration may drop that unused table. The command does not.

The regenerated file is not byte-identical to the signed original, and its hash will not match the hash that was stored when the person signed. Faustino accepted that. The committee decision is that health data must not remain on file. The new page still shows the drawn signature, the signer name, the signing date, and the audit lines, and a footer line says when the file was replaced and why. The old bytes are deleted from storage after the new file is stored.

What the command clears:

| Where | What |
| --- | --- |
| `MemberHealthNote` | The row. `health_answers` and `medical_summary` go with it. |
| `MemberRecord.medical_notes` | Set to empty. The member row stays. |
| `MedicalCheckup` | The row, including `checked_on`, `valid_until`, and `notes`. |
| `OnboardingSubmission` | `health_answers` and `medical_summary` set to empty. `medico_file` deleted from storage, then the field cleared. |
| `OnboardingApplicant` | The same three: answers, summary, and `medico_file`. |
| `OnboardingSubmission.application` | Remove health keys if they are present: `health_codes`, `health_none`, `medical_summary`, `health_consent`, and the same keys with a `guardian_` prefix, including those keys inside a child object. Leave every other key. |
| `OnboardingSubmission.audit_payload` | Decrypt, remove `health_consent` if it is present, encrypt again. Do not log the plaintext. |

The signature file and `ssn_key` stay. The signed PDF is replaced by the regeneration step below. `pdf_sha256` becomes the hash of the new file.

The command is `purge_health_data`.

- `python manage.py purge_health_data --dry-run` prints counts only. It writes nothing. Counts, not names, not answers, not file paths, not matricules. One number per line of the table above, plus a line for storage files deleted (zero on a dry-run).
- With neither `--dry-run` nor `--confirm`, it refuses and writes nothing.
- `--dry-run` never deletes, even if `--confirm` is on the same line.
- `python manage.py purge_health_data --confirm` is the delete. Faustino runs that single line in the Coolify terminal of the backend service, after he has read the dry-run. The pull request does not run it. CI does not run it.
- The delete is safe to run again. A second `--confirm` finds empty fields and missing files, prints zeros, deletes nothing further, and exits 0. There is no undo inside the command.

The dry-run test uses one health note, one non-empty `medical_notes`, one check-up, one submission with a fake médico file, and one applicant. The output is those counts. The database is unchanged. A run with no flag exits without writing. `--confirm` in the test database clears those rows and the fake médico file, and a second `--confirm` prints zeros.

### Regenerating the stored PDFs

This is a step of the same command, not a second product. It runs only when `--regenerate-pdfs` is set.

`python manage.py purge_health_data --regenerate-pdfs --dry-run` prints how many stored enrolment PDFs would be rewritten, and their submission or applicant ids. No names, no file paths, no health text. It writes nothing.

`python manage.py purge_health_data --regenerate-pdfs --confirm` re-renders each stored PDF from the data still on the row, with the current template, which has no health section. It keeps the drawn signature image, the signer name, the signing date, and the audit lines. It adds a footer line in the document language. English: "Regenerated on 10.12.2026 without health data (committee decision 9 Dec 2026)". The date is the day the command runs, in Luxembourg, as `DD.MM.YYYY`. French: "Régénéré le 10.12.2026 sans données de santé (décision du comité du 9 déc. 2026)". German: "Neu erstellt am 10.12.2026 ohne Gesundheitsdaten (Beschluss des Komitees vom 9. Dez. 2026)". Luxembourgish: "Regeneréiert den 10.12.2026 ouni Gesondheetsdonnéeën (Décisioun vum Comité vum 9. Dez. 2026)".

The new bytes are stored, the old file is deleted from storage, `pdf_sha256` is set to the hash of the new bytes, and `regenerated_at` is set. That timestamp is a new column on `OnboardingSubmission` and on `OnboardingApplicant`, because each of those can hold a PDF. A row that already has `regenerated_at` is skipped. A second `--confirm` prints zeros and does not render again. With neither `--dry-run` nor `--confirm`, the command refuses. `--dry-run` does not write, even if `--confirm` is on the same line. Faustino runs the confirm line in the Coolify terminal after he has read the counts. CI does not run it.

A test builds a synthetic stored PDF, runs the confirm, and checks that the new HTML has no health heading, still names the signer, still has the signature, and contains the regenerated line. The stored hash is the hash of the new bytes. A second run does not change `regenerated_at`.

### Tests

In `backend/clubmgmt/test_onboarding_adult.py` and `test_onboarding_child.py`: a submission with no health fields is accepted; health columns stay empty; a médico upload is not stored; emergency contacts are still stored. Approval does not create `MemberHealthNote`.

In `backend/clubmgmt/test_enrolment_pdf.py`: new HTML has no health heading, no certificate line, and no outcome word, and it still has the emergency contact. A stored PDF is rewritten only by `purge_health_data --regenerate-pdfs --confirm`.

Tests use a synthetic PDF generated in the test, with this layout and no real sample. Club Example Dojang. One row: KELLER Lea, matricule `1893120105732`, date of birth `01/12/1893` (the date that fixture encodes), discipline TAEKWONDO, examination `02/03/2026`, conclusion Apte, re-exam year 2027. A second taekwondo row uses a matricule that belongs to nobody. A third row is another sport. The title, the Service Médico-Sportif footer, the column headers, and "Page 1 of 1" are on the page. Nothing from a real list is committed.

The preview for Example Dojang reports one match, the member id, and green. It reports one unmatched taekwondo row, with no name. The other sport is not in that count. The response does not contain `1893120105732`, "Apte", or "KELLER". Confirm stores digit 0, examination `2026-03-02`, and re-exam year 2027. The upload is not in storage. A log capture does not contain the matricule, the word, the digit, or the file bytes. A list whose club name is a different club stores nothing. A member upload applies only the row whose `ssn_key` is theirs. A date of birth `02/12/1893` on that matricule stores nothing.

An admin manual entry of digit 3, with an examination date and a re-exam year, sets the digit without a file. A coach receives no badge and no digit. The export file does not contain the digit.

The badge is present when Is competing is on, including at age 6 and at age 51. It is absent when the flag is off. Turning the flag on at age 30 sends the notice and the email. Turning it on at age 6 does not. A minor's email is addressed to the guardian. Digit 0 is green, digits 1 and 2 are amber, digit 3 is red, and on 1 January of the year after `reexam_year` the badge is an outline. No rendered string is Apte, fit, or the other words.

Frontend: the adult and child forms no longer render the health questions or the médico file. The onboarding settings test no longer finds the médico control. The message catalogs do not add the four conclusion words. They drop the unused health keys together, so `npm run check:i18n` stays even. The German health-card social-security message stays. The words Apte, Apte temporairement, Inapte temporairement, and Inapte live only in the reader, next to the digits.

The dry-run and the confirm path are tested as written under "Data already stored". The test database is the only place `--confirm` runs.

## 2. Photo publishing consent

Before the person agrees or declines, show the official text of Articles 6(1)(a), 7, 8, and 13 of Regulation (EU) 2016/679, then a short plain-language summary. Faustino decided on 10 Dec 2026 to use that real wording and to build it now. It does not wait. A comment in the code, not a sentence on the screen, says `pending legal review`. The screen ships as written.

English, French, and German quote the Official Journal text of CELEX 32016R0679. The source link on the panel is the EUR-Lex page for that CELEX in the same language. Luxembourgish has no official text. The Luxembourgish block is our translation, labeled unofficial, and it links the official French and German pages. Article 6 is quoted only at paragraph 1 and point (a). Articles 7, 8, and 13 are quoted in full. The wording below is that text, including its punctuation. Line breaks inside a point are only for reading.

### What the code does today

Social media is one tick, `MemberRecord.publish_social`, from the publish-social change. Web page is `publish_webpage`. Print is `publish_print`. All three default to false, so "not asked" and "declined" look the same. There is no timestamp and no text version.

The join form (`adult-join-form.tsx`, `child-join-form.tsx`) shows Photo and film as three checkboxes, all off, plus Select all and Clear. Copy keys: `publicationTitle`, `publicationSelectAll`, `publicationClear`, `publishSocial`, `publishWebpage`, `publishPrint`. The old network names `publishFacebook`, `publishInstagram`, `publishX`, and `publishTiktok` are still in the catalogs. The form sends `publish_social`, `publish_webpage`, and `publish_print`. A child can differ from a sibling. Approval copies the booleans onto that member's club record. The enrolment PDF lists the three as Yes or No. The badge spec is [Media consent badge](media-consent-badge.md). The badge is not part of this change.

`publication_social_allowed` in `backend/clubmgmt/publication.py` treats a stored join file as allowed when `publish_social` is true, or when all four old network keys are present and true.

### What to change

The panel sits next to the single social consent, not instead of web page and print. Web page and print stay optional ticks, still off until chosen.

The social control is two choices, Agree and Decline. Neither is selected when the step opens. The person cannot continue until they pick one. A checkbox that starts off is not enough, because that stores a decline without a choice.

An expandable panel next to that control starts closed. Opening it shows the official articles, the source link, and then the short summary. The message catalogs carry a code comment `pending legal review` above those strings. The rendered panel does not say that.

The text version is `photo-social-32016R0679`. The database stores the id, not a second copy of the articles.

#### English

Source: https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32016R0679

Article 6(1)(a). Lawfulness of processing. 1. Processing shall be lawful only if and to the extent that at least one of the following applies: (a) the data subject has given consent to the processing of his or her personal data for one or more specific purposes;

Article 7. Conditions for consent. 1. Where processing is based on consent, the controller shall be able to demonstrate that the data subject has consented to processing of his or her personal data. 2. If the data subject's consent is given in the context of a written declaration which also concerns other matters, the request for consent shall be presented in a manner which is clearly distinguishable from the other matters, in an intelligible and easily accessible form, using clear and plain language. Any part of such a declaration which constitutes an infringement of this Regulation shall not be binding. 3. The data subject shall have the right to withdraw his or her consent at any time. The withdrawal of consent shall not affect the lawfulness of processing based on consent before its withdrawal. Prior to giving consent, the data subject shall be informed thereof. It shall be as easy to withdraw as to give consent. 4. When assessing whether consent is freely given, utmost account shall be taken of whether, inter alia, the performance of a contract, including the provision of a service, is conditional on consent to the processing of personal data that is not necessary for the performance of that contract.

Article 8. Conditions applicable to child's consent in relation to information society services. 1. Where point (a) of Article 6(1) applies, in relation to the offer of information society services directly to a child, the processing of the personal data of a child shall be lawful where the child is at least 16 years old. Where the child is below the age of 16 years, such processing shall be lawful only if and to the extent that consent is given or authorised by the holder of parental responsibility over the child. Member States may provide by law for a lower age for those purposes provided that such lower age is not below 13 years. 2. The controller shall make reasonable efforts to verify in such cases that consent is given or authorised by the holder of parental responsibility over the child, taking into consideration available technology. 3. Paragraph 1 shall not affect the general contract law of Member States such as the rules on the validity, formation or effect of a contract in relation to a child.

Article 13. Information to be provided where personal data are collected from the data subject. 1. Where personal data relating to a data subject are collected from the data subject, the controller shall, at the time when personal data are obtained, provide the data subject with all of the following information: (a) the identity and the contact details of the controller and, where applicable, of the controller's representative; (b) the contact details of the data protection officer, where applicable; (c) the purposes of the processing for which the personal data are intended as well as the legal basis for the processing; (d) where the processing is based on point (f) of Article 6(1), the legitimate interests pursued by the controller or by a third party; (e) the recipients or categories of recipients of the personal data, if any; (f) where applicable, the fact that the controller intends to transfer personal data to a third country or international organisation and the existence or absence of an adequacy decision by the Commission, or in the case of transfers referred to in Article 46 or 47, or the second subparagraph of Article 49(1), reference to the appropriate or suitable safeguards and the means by which to obtain a copy of them or where they have been made available. 2. In addition to the information referred to in paragraph 1, the controller shall, at the time when personal data are obtained, provide the data subject with the following further information necessary to ensure fair and transparent processing: (a) the period for which the personal data will be stored, or if that is not possible, the criteria used to determine that period; (b) the existence of the right to request from the controller access to and rectification or erasure of personal data or restriction of processing concerning the data subject or to object to processing as well as the right to data portability; (c) where the processing is based on point (a) of Article 6(1) or point (a) of Article 9(2), the existence of the right to withdraw consent at any time, without affecting the lawfulness of processing based on consent before its withdrawal; (d) the right to lodge a complaint with a supervisory authority; (e) whether the provision of personal data is a statutory or contractual requirement, or a requirement necessary to enter into a contract, as well as whether the data subject is obliged to provide the personal data and of the possible consequences of failure to provide such data; (f) the existence of automated decision-making, including profiling, referred to in Article 22(1) and (4) and, at least in those cases, meaningful information about the logic involved, as well as the significance and the envisaged consequences of such processing for the data subject. 3. Where the controller intends to further process the personal data for a purpose other than that for which the personal data were collected, the controller shall provide the data subject prior to that further processing with information on that other purpose and with any relevant further information as referred to in paragraph 2. 4. Paragraphs 1, 2 and 3 shall not apply where and insofar as the data subject already has the information.

#### French

Source: https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX:32016R0679

Article 6, paragraphe 1, point a). Licéité du traitement. 1. Le traitement n'est licite que si, et dans la mesure où, au moins une des conditions suivantes est remplie: a) la personne concernée a consenti au traitement de ses données à caractère personnel pour une ou plusieurs finalités spécifiques;

Article 7. Conditions applicables au consentement. 1. Dans les cas où le traitement repose sur le consentement, le responsable du traitement est en mesure de démontrer que la personne concernée a donné son consentement au traitement de données à caractère personnel la concernant. 2. Si le consentement de la personne concernée est donné dans le cadre d'une déclaration écrite qui concerne également d'autres questions, la demande de consentement est présentée sous une forme qui la distingue clairement de ces autres questions, sous une forme compréhensible et aisément accessible, et formulée en des termes clairs et simples. Aucune partie de cette déclaration qui constitue une violation du présent règlement n'est contraignante. 3. La personne concernée a le droit de retirer son consentement à tout moment. Le retrait du consentement ne compromet pas la licéité du traitement fondé sur le consentement effectué avant ce retrait. La personne concernée en est informée avant de donner son consentement. Il est aussi simple de retirer que de donner son consentement. 4. Au moment de déterminer si le consentement est donné librement, il y a lieu de tenir le plus grand compte de la question de savoir, entre autres, si l'exécution d'un contrat, y compris la fourniture d'un service, est subordonnée au consentement au traitement de données à caractère personnel qui n'est pas nécessaire à l'exécution dudit contrat.

Article 8. Conditions applicables au consentement des enfants en ce qui concerne les services de la société de l'information. 1. Lorsque l'article 6, paragraphe 1, point a), s'applique, en ce qui concerne l'offre directe de services de la société de l'information aux enfants, le traitement des données à caractère personnel relatives à un enfant est licite lorsque l'enfant est âgé d'au moins 16 ans. Lorsque l'enfant est âgé de moins de 16 ans, ce traitement n'est licite que si, et dans la mesure où, le consentement est donné ou autorisé par le titulaire de la responsabilité parentale à l'égard de l'enfant. Les États membres peuvent prévoir par la loi un âge inférieur pour ces finalités pour autant que cet âge inférieur ne soit pas en-dessous de 13 ans. 2. Le responsable du traitement s'efforce raisonnablement de vérifier, en pareil cas, que le consentement est donné ou autorisé par le titulaire de la responsabilité parentale à l'égard de l'enfant, compte tenu des moyens technologiques disponibles. 3. Le paragraphe 1 ne porte pas atteinte au droit général des contrats des États membres, notamment aux règles concernant la validité, la formation ou les effets d'un contrat à l'égard d'un enfant.

Article 13. Informations à fournir lorsque des données à caractère personnel sont collectées auprès de la personne concernée. 1. Lorsque des données à caractère personnel relatives à une personne concernée sont collectées auprès de cette personne, le responsable du traitement lui fournit, au moment où les données en question sont obtenues, toutes les informations suivantes: a) l'identité et les coordonnées du responsable du traitement et, le cas échéant, du représentant du responsable du traitement; b) le cas échéant, les coordonnées du délégué à la protection des données; c) les finalités du traitement auquel sont destinées les données à caractère personnel ainsi que la base juridique du traitement; d) lorsque le traitement est fondé sur l'article 6, paragraphe 1, point f), les intérêts légitimes poursuivis par le responsable du traitement ou par un tiers; e) les destinataires ou les catégories de destinataires des données à caractère personnel, s'ils existent; et f) le cas échéant, le fait que le responsable du traitement a l'intention d'effectuer un transfert de données à caractère personnel vers un pays tiers ou à une organisation internationale, et l'existence ou l'absence d'une décision d'adéquation rendue par la Commission ou, dans le cas des transferts visés à l'article 46 ou 47, ou à l'article 49, paragraphe 1, deuxième alinéa, la référence aux garanties appropriées ou adaptées et les moyens d'en obtenir une copie ou l'endroit où elles ont été mises à disposition. 2. En plus des informations visées au paragraphe 1, le responsable du traitement fournit à la personne concernée, au moment où les données à caractère personnel sont obtenues, les informations complémentaires suivantes qui sont nécessaires pour garantir un traitement équitable et transparent: a) la durée de conservation des données à caractère personnel ou, lorsque ce n'est pas possible, les critères utilisés pour déterminer cette durée; b) l'existence du droit de demander au responsable du traitement l'accès aux données à caractère personnel, la rectification ou l'effacement de celles-ci, ou une limitation du traitement relatif à la personne concernée, ou du droit de s'opposer au traitement et du droit à la portabilité des données; c) lorsque le traitement est fondé sur l'article 6, paragraphe 1, point a), ou sur l'article 9, paragraphe 2, point a), l'existence du droit de retirer son consentement à tout moment, sans porter atteinte à la licéité du traitement fondé sur le consentement effectué avant le retrait de celui-ci; d) le droit d'introduire une réclamation auprès d'une autorité de contrôle; e) des informations sur la question de savoir si l'exigence de fourniture de données à caractère personnel a un caractère réglementaire ou contractuel ou si elle conditionne la conclusion d'un contrat et si la personne concernée est tenue de fournir les données à caractère personnel, ainsi que sur les conséquences éventuelles de la non-fourniture de ces données; f) l'existence d'une prise de décision automatisée, y compris un profilage, visée à l'article 22, paragraphes 1 et 4, et, au moins en pareils cas, des informations utiles concernant la logique sous-jacente, ainsi que l'importance et les conséquences prévues de ce traitement pour la personne concernée. 3. Lorsqu'il a l'intention d'effectuer un traitement ultérieur des données à caractère personnel pour une finalité autre que celle pour laquelle les données à caractère personnel ont été collectées, le responsable du traitement fournit au préalable à la personne concernée des informations au sujet de cette autre finalité et toute autre information pertinente visée au paragraphe 2. 4. Les paragraphes 1, 2 et 3 ne s'appliquent pas lorsque, et dans la mesure où, la personne concernée dispose déjà de ces informations.

#### German

Source: https://eur-lex.europa.eu/legal-content/DE/TXT/?uri=CELEX:32016R0679

Artikel 6 Absatz 1 Buchstabe a. Rechtmäßigkeit der Verarbeitung. (1) Die Verarbeitung ist nur rechtmäßig, wenn mindestens eine der nachstehenden Bedingungen erfüllt ist: a) Die betroffene Person hat ihre Einwilligung zu der Verarbeitung der sie betreffenden personenbezogenen Daten für einen oder mehrere bestimmte Zwecke gegeben;

Artikel 7. Bedingungen für die Einwilligung. (1) Beruht die Verarbeitung auf einer Einwilligung, muss der Verantwortliche nachweisen können, dass die betroffene Person in die Verarbeitung ihrer personenbezogenen Daten eingewilligt hat. (2) Erfolgt die Einwilligung der betroffenen Person durch eine schriftliche Erklärung, die noch andere Sachverhalte betrifft, so muss das Ersuchen um Einwilligung in verständlicher und leicht zugänglicher Form in einer klaren und einfachen Sprache so erfolgen, dass es von den anderen Sachverhalten klar zu unterscheiden ist. Teile der Erklärung sind dann nicht verbindlich, wenn sie einen Verstoß gegen diese Verordnung darstellen. (3) Die betroffene Person hat das Recht, ihre Einwilligung jederzeit zu widerrufen. Durch den Widerruf der Einwilligung wird die Rechtmäßigkeit der aufgrund der Einwilligung bis zum Widerruf erfolgten Verarbeitung nicht berührt. Die betroffene Person wird vor Abgabe der Einwilligung hiervon in Kenntnis gesetzt. Der Widerruf der Einwilligung muss so einfach wie die Erteilung der Einwilligung sein. (4) Bei der Beurteilung, ob die Einwilligung freiwillig erteilt wurde, muss dem Umstand in größtmöglichem Umfang Rechnung getragen werden, ob unter anderem die Erfüllung eines Vertrags, einschließlich der Erbringung einer Dienstleistung, von der Einwilligung zu einer Verarbeitung von personenbezogenen Daten abhängig ist, die für die Erfüllung des Vertrags nicht erforderlich sind.

Artikel 8. Bedingungen für die Einwilligung eines Kindes in Bezug auf Dienste der Informationsgesellschaft. (1) Gilt Artikel 6 Absatz 1 Buchstabe a bei einem Angebot von Diensten der Informationsgesellschaft, das einem Kind direkt gemacht wird, so ist die Verarbeitung der personenbezogenen Daten des Kindes rechtmäßig, wenn das Kind das sechzehnte Lebensjahr vollendet hat. Hat das Kind noch nicht das sechzehnte Lebensjahr vollendet, so ist diese Verarbeitung nur rechtmäßig, sofern und soweit diese Einwilligung durch den Träger der elterlichen Verantwortung für das Kind oder mit dessen Zustimmung erteilt wird. Die Mitgliedstaaten können durch Rechtsvorschriften zu diesen Zwecken eine niedrigere Altersgrenze vorsehen, die jedoch nicht unter dem vollendeten dreizehnten Lebensjahr liegen darf. (2) Der Verantwortliche unternimmt unter Berücksichtigung der verfügbaren Technik angemessene Anstrengungen, um sich in solchen Fällen zu vergewissern, dass die Einwilligung durch den Träger der elterlichen Verantwortung für das Kind oder mit dessen Zustimmung erteilt wurde. (3) Absatz 1 lässt das allgemeine Vertragsrecht der Mitgliedstaaten, wie etwa die Vorschriften zur Gültigkeit, zum Zustandekommen oder zu den Rechtsfolgen eines Vertrags in Bezug auf ein Kind, unberührt.

Artikel 13. Informationspflicht bei Erhebung von personenbezogenen Daten bei der betroffenen Person. (1) Werden personenbezogene Daten bei der betroffenen Person erhoben, so teilt der Verantwortliche der betroffenen Person zum Zeitpunkt der Erhebung dieser Daten Folgendes mit: a) den Namen und die Kontaktdaten des Verantwortlichen sowie gegebenenfalls seines Vertreters; b) gegebenenfalls die Kontaktdaten des Datenschutzbeauftragten; c) die Zwecke, für die die personenbezogenen Daten verarbeitet werden sollen, sowie die Rechtsgrundlage für die Verarbeitung; d) wenn die Verarbeitung auf Artikel 6 Absatz 1 Buchstabe f beruht, die berechtigten Interessen, die von dem Verantwortlichen oder einem Dritten verfolgt werden; e) gegebenenfalls die Empfänger oder Kategorien von Empfängern der personenbezogenen Daten und f) gegebenenfalls die Absicht des Verantwortlichen, die personenbezogenen Daten an ein Drittland oder eine internationale Organisation zu übermitteln, sowie das Vorhandensein oder das Fehlen eines Angemessenheitsbeschlusses der Kommission oder im Falle von Übermittlungen gemäß Artikel 46 oder Artikel 47 oder Artikel 49 Absatz 1 Unterabsatz 2 einen Verweis auf die geeigneten oder angemessenen Garantien und die Möglichkeit, wie eine Kopie von ihnen zu erhalten ist, oder wo sie verfügbar sind. (2) Zusätzlich zu den Informationen gemäß Absatz 1 stellt der Verantwortliche der betroffenen Person zum Zeitpunkt der Erhebung dieser Daten folgende weitere Informationen zur Verfügung, die notwendig sind, um eine faire und transparente Verarbeitung zu gewährleisten: a) die Dauer, für die die personenbezogenen Daten gespeichert werden oder, falls dies nicht möglich ist, die Kriterien für die Festlegung dieser Dauer; b) das Bestehen eines Rechts auf Auskunft seitens des Verantwortlichen über die betreffenden personenbezogenen Daten sowie auf Berichtigung oder Löschung oder auf Einschränkung der Verarbeitung oder eines Widerspruchsrechts gegen die Verarbeitung sowie des Rechts auf Datenübertragbarkeit; c) wenn die Verarbeitung auf Artikel 6 Absatz 1 Buchstabe a oder Artikel 9 Absatz 2 Buchstabe a beruht, das Bestehen eines Rechts, die Einwilligung jederzeit zu widerrufen, ohne dass die Rechtmäßigkeit der aufgrund der Einwilligung bis zum Widerruf erfolgten Verarbeitung berührt wird; d) das Bestehen eines Beschwerderechts bei einer Aufsichtsbehörde; e) ob die Bereitstellung der personenbezogenen Daten gesetzlich oder vertraglich vorgeschrieben oder für einen Vertragsabschluss erforderlich ist, ob die betroffene Person verpflichtet ist, die personenbezogenen Daten bereitzustellen, und welche mögliche Folgen die Nichtbereitstellung hätte und f) das Bestehen einer automatisierten Entscheidungsfindung einschließlich Profiling gemäß Artikel 22 Absätze 1 und 4 und — zumindest in diesen Fällen — aussagekräftige Informationen über die involvierte Logik sowie die Tragweite und die angestrebten Auswirkungen einer derartigen Verarbeitung für die betroffene Person. (3) Beabsichtigt der Verantwortliche, die personenbezogenen Daten für einen anderen Zweck weiterzuverarbeiten als den, für den die personenbezogenen Daten erhoben wurden, so stellt er der betroffenen Person vor dieser Weiterverarbeitung Informationen über diesen anderen Zweck und alle anderen maßgeblichen Informationen gemäß Absatz 2 zur Verfügung. (4) Die Absätze 1, 2 und 3 finden keine Anwendung, wenn und soweit die betroffene Person bereits über die Informationen verfügt.

#### Luxembourgish, unofficial translation

There is no official Luxembourgish version of Regulation (EU) 2016/679. The panel says that in Luxembourgish, and it links the official French and German texts above. The translation below is ours.

Artikel 6, Paragraph 1, Punkt a). Rechtméissegkeet vun der Veraarbechtung. (1) D'Veraarbechtung ass nëmme rechtméisseg, wann op d'mannst eng vun de folgende Konditiounen erfëllt ass: a) déi betraffe Persoun huet hir Zoustëmmung zu der Veraarbechtung vun hire perséinlechen Donnéeë fir een oder méi bestëmmt Zwecker ginn;

Artikel 7. Konditioune fir d'Zoustëmmung. (1) Wann d'Veraarbechtung op enger Zoustëmmung berout, muss de Verantwortlechen noweise kënnen, datt déi betraffe Persoun an d'Veraarbechtung vun hire perséinlechen Donnéeën agewilligt huet. (2) Gëtt d'Zoustëmmung an enger schrëftlecher Erklärung, déi och aner Saache betrëfft, da muss d'Demande kloer vun deenen anere Saachen getrennt sinn, verständlech a liicht zougänglech, a kloer an einfacher Sprooch. En Deel vun där Erklärung, deen géint dëst Reglement verstéisst, bind net. (3) Déi betraffe Persoun huet d'Recht, hir Zoustëmmung zu all Moment zréckzezéien. Den Zréckzuch beréiert net d'Rechtméissegkeet vun der Veraarbechtung, déi op der Zoustëmmung virum Zréckzuch berout huet. Si gëtt doriwwer informéiert, ier si zoustëmmt. Den Zréckzuch muss esou einfach sinn wéi d'Zoustëmmung. (4) Fir ze beurteelen, ob d'Zoustëmmung fräi gouf, muss besonnesch gekuckt ginn, ob d'Erfëllung vun engem Vertrag, och eng Déngschtleeschtung, vun enger Zoustëmmung ofhängeg ass, déi fir dee Vertrag net néideg ass.

Artikel 8. Konditioune fir d'Zoustëmmung vun engem Kand bei Déngschter vun der Informatiounsgesellschaft. (1) Gëllt Artikel 6, Paragraph 1, Punkt a), bei engem Offer vun Déngschter vun der Informatiounsgesellschaft, dat engem Kand direkt gemaach gëtt, da ass d'Veraarbechtung vun den Donnéeë vum Kand rechtméisseg, wann d'Kand op d'mannst 16 Joer al ass. Ass d'Kand méi jonk wéi 16 Joer, ass dës Veraarbechtung nëmme rechtméisseg, souwäit d'Zoustëmmung vum Titulaire vun der elterlecher Responsabilitéit ginn oder autoriséiert gëtt. D'Memberstaate kënnen duerch Gesetz e méi nidderegen Alter virgesinn, deen awer net ënner 13 Joer läit. (2) De Verantwortlechen mécht raisonnabel Efforten, fir an deem Fall nozekucken, datt d'Zoustëmmung vum Titulaire vun der elterlecher Responsabilitéit gouf, mat de verfügbare technesche Mëttelen. (3) Paragraph 1 beréiert net dat allgemengt Vertragsrecht vun de Memberstaaten, besonnesch d'Reegelen iwwer d'Gëltegkeet, d'Zoustaneekommen oder d'Wierkung vun engem Vertrag géintiwwer engem Kand.

Artikel 13. Informatiounen, déi ze ginn sinn, wann perséinlech Donnéeën bei der betraffener Persoun gesammelt ginn. (1) Wann perséinlech Donnéeën iwwer eng betraffe Persoun bei där Persoun gesammelt ginn, gëtt de Verantwortlechen hir, am Moment wou d'Donnéeën erfaasst ginn, all dës Informatiounen: a) d'Identitéit an d'Kontaktangaben vum Verantwortlechen an, wann et zoutrefft, vu sengem Vertrieder; b) wann et zoutrefft, d'Kontaktangaben vum Dateschutzbeoptraagten; c) d'Zwecker vun der Veraarbechtung an d'Rechtsgrondlag; d) wann d'Veraarbechtung op Artikel 6, Paragraph 1, Punkt f), berout, déi berechtegt Interessie vum Verantwortlechen oder vun engem Drëtten; e) d'Empfänger oder d'Kategorie vun Empfänger, wann et der gëtt; f) wann et zoutrefft, datt de Verantwortleche virhuet, Donnéeën an en Drëttland oder un eng international Organisatioun ze iwwerdroen, an ob et eng Adequatiounsdecisioun vun der Kommissioun gëtt oder net, oder, bei den Iwwerdroungen no den Artikelen 46 oder 47 oder Artikel 49, Paragraph 1, zweeten Ënnerparagraph, e Verweis op déi passend Garantien a wéi een eng Kopie kritt oder wou se leien. (2) Zousätzlech gëtt de Verantwortlechen, am selwechte Moment, déi weider Informatiounen, déi fir eng fair an transparent Veraarbechtung néideg sinn: a) wéi laang d'Donnéeë gehale ginn, oder, wann dat net méiglech ass, d'Critèren fir déi Dauer; b) d'Recht, Zougang, Berichtigung, Läschung oder Aschränkung ze verlaangen, der Veraarbechtung ze widderspriechen, an d'Donnéeën ze porten; c) wann d'Veraarbechtung op Artikel 6, Paragraph 1, Punkt a), oder Artikel 9, Paragraph 2, Punkt a), berout, d'Recht, d'Zoustëmmung zu all Moment zréckzezéien, ouni d'Rechtméissegkeet vun der Veraarbechtung virum Zréckzuch ze beréieren; d) d'Recht, bei enger Opsiichtsautoritéit ze reklaméieren; e) ob d'Donnéeën gesetzlech oder vertraglech verlaangt sinn oder fir e Vertrag néideg sinn, ob d'Persoun se gi muss, a wat geschitt, wann se se net gëtt; f) ob et eng automatesch Decisioun, och Profiling, no Artikel 22, Paragraphe 1 a 4, gëtt, an da nëtzlech Informatiounen iwwer d'Logik an d'Konsequenze fir d'Persoun. (3) Wann de Verantwortleche d'Donnéeën fir en aneren Zweck weiderveraarbechte wëll, informéiert hien d'Persoun virdrun iwwer dee Zweck a gëtt déi weider relevant Informatiounen aus Paragraph 2. (4) D'Paragraphe 1, 2 a 3 gëlle net, souwäit d'Persoun dës Informatiounen scho huet.

#### Plain-language summary

This summary sits under the official text. It is not a substitute for it.

| | English | French | German | Luxembourgish |
| --- | --- | --- | --- | --- |
| Art. 6(1)(a) | The club publishes a photo only if you agree. You can join without agreeing. | Le club publie une photo seulement si vous êtes d'accord. Vous pouvez adhérer sans être d'accord. | Der Verein veröffentlicht ein Foto nur, wenn Sie zustimmen. Sie können auch ohne Zustimmung Mitglied werden. | De Club verëffentlecht eng Foto nëmmen, wann Dir averstan sidd. Dir kënnt Member ginn, ouni d'accord ze sinn. |
| Art. 7 | You can refuse. You can take the agreement back later, and the club then stops using the photo for this purpose. | Vous pouvez refuser. Vous pouvez retirer votre accord plus tard, et le club cesse alors d'utiliser la photo dans ce but. | Sie können ablehnen. Sie können die Zustimmung später zurücknehmen. Der Verein nutzt das Foto dann nicht mehr für diesen Zweck. | Dir kënnt refuséieren. Dir kënnt d'Zoustëmmung méi spéit zréckzéien. De Club benotzt d'Foto duerno net méi fir dësen Zweck. |
| Art. 8 | In Luxembourg, a person under 16 does not agree alone. A parent or legal guardian agrees for them. | Au Luxembourg, une personne de moins de 16 ans ne consent pas seule. Un parent ou le responsable légal consent pour elle. | In Luxemburg stimmt eine Person unter 16 Jahren nicht allein zu. Ein Elternteil oder der gesetzliche Vertreter stimmt für sie zu. | Zu Lëtzebuerg stëmmt eng Persoun ënner 16 Joer net eleng zou. Elteren oder de gesetzleche Vertrieder stëmmen fir si zou. |
| Art. 13 | This club is responsible. The purpose is to publish the photo on the club's social media. You can ask what is kept and ask for it to be removed. | Ce club est responsable. Le but est de publier la photo sur ses réseaux sociaux. Vous pouvez demander ce qui est conservé et demander de le retirer. | Dieser Verein ist verantwortlich. Der Zweck ist die Veröffentlichung des Fotos in den sozialen Medien des Vereins. Sie können fragen, was gespeichert ist, und die Löschung verlangen. | Dëse Club ass verantwortlech. Den Zweck ass, d'Foto op de soziale Medie vum Club ze verëffentlechen. Dir kënnt froen, wat gespäichert ass, a froen, et ewechzehuelen. |

Store, on the application and then on `MemberRecord`:

- `publish_social`: true only when they chose Agree
- `publication_social_at`: the time of the choice, UTC, shown in Luxembourg as `DD.MM.YYYY HH:mm`
- `publication_social_text_version`: the id above

Empty timestamp means this version of the text was not shown. Existing members keep their current boolean and an empty timestamp. Do not invent a past consent.

On a child application the guardian chooses for each child. An adult applicant chooses for themselves. A guardian who is also joining chooses once for themselves and once for each child. The first build does not add a separate choice for a 16 or 17 year old on the child path. The guardian already signs that form.

Taking the choice back uses the tick that is already on the member's club record. Saving a different social choice writes a new timestamp and the current text version. This pull request does not add a new public withdrawal page.

The enrolment PDF keeps a Yes or No line for social media. It can add the date of the choice when a timestamp exists. It does not paste the article summaries. A PDF already stored is not rebuilt.

### Tests

Adult and child submits with no social choice return a field error and store nothing. Agree stores true, a timestamp, and `photo-social-32016R0679`. Decline stores false with the same timestamp and version. Web page and print can still be false. An existing member with `publish_social` false and an empty timestamp is unchanged by migration. Saving the club record from false to true sets a new timestamp. The join form test finds neither choice selected on first render. The English panel contains "the data subject has given consent to the processing of his or her personal data for one or more specific purposes". The French panel contains "la personne concernée a consenti au traitement de ses données à caractère personnel pour une ou plusieurs finalités spécifiques". The Luxembourgish panel says the translation is unofficial and links the French and German EUR-Lex pages. The rendered panel does not contain "pending legal review". The source comment above the strings does. The four catalogs have the same new keys.

## 3. Sex labels

When sex is written out, and not abbreviated or shown as a sign: German Männlich / Weiblich, French Masculin / Féminin, Luxembourgish Männlech / Weiblech, English Male / Female.

### What the code does today

The stored value is `M` or `F` on `Member.sex` (`backend/members/models.py`, `Sex.MALE` and `Sex.FEMALE`). The Django labels are the English gettext strings "Male" and "Female". `backend/locale/{fr,de,lb}/LC_MESSAGES/django.po` do not translate those two strings, so Django admin shows the English words.

Written out in the interface:

| Place | Catalog | French today | Luxembourgish today | German and English |
| --- | --- | --- | --- | --- |
| Join form options | `Join` | Homme / Femme | Männlech / Weiblech | Already the committee's words |
| Member form, member page, team desk | `ClubAdmin` | Homme / Femme | Mann / Fra | Already the committee's words |
| LTF staff panel | `LtfAdmin` | Hommes / Femmes | Mann / Fra | Already the committee's words |
| Enrolment PDF | `_ENROLMENT` in `document_copy.py` (`sex_m`, `sex_f`) | Homme / Femme | Männlech / Weiblech | Already the committee's words |

Call sites: `adult-join-form.tsx`, `child-join-form.tsx`, `member-form-panel.tsx`, `frontend/src/app/[locale]/dashboard/club/members/[id]/page.tsx`, `ltf-staff-panel.tsx`, `club-teams-desk.tsx`. The team roster (`team-roster.tsx`) shows ♀ or ♂ and uses the written-out word only as the accessible name. `frontend/src/components/ui/sex-mark.tsx` shows the sign. The caller passes the accessible name.

Not written out, so they stay:

- License cards. `backend/licenses/card_registry.py` describes `member.sex` as "Member sex value (M/F)". `card_rendering.py` prints that `M` or `F`. Protected. Do not edit.
- Export and import. `backend/members/club_data_export.py` writes `member.sex` and a column title Sex / Sexe / Geschlecht. The values stay `M` and `F`. The import hint `fix_sex` already says Masculin or Féminin, Männlich or Weiblich, and Männlech or Weiblech.

### What to change

Change the written-out words that are wrong. French join, club admin, and the PDF become Masculin / Féminin. French LTF admin becomes Masculin / Féminin, singular, because the control is one person. Luxembourgish club admin and LTF admin become Männlech / Weiblech. Add the two Django strings to the French, German, and Luxembourgish catalogs so admin matches. German and English interface strings stay. Signs and `M` / `F` stay. A new PDF uses the corrected words. A stored PDF is not rebuilt.

### Tests

A join render in French shows Masculin and does not show Homme as the option. A club-admin render in Luxembourgish shows Männlech. An enrolment PDF fixture in French contains Masculin. A card test still expects `M` or `F`. Export still writes `F`, not a word.

## 4. Onboarding language

Switching language in the middle of the form currently drops every value. The first step should pick the language. The draft stays in memory only. Each member gets a communication language, taken from that choice and editable later, for emails and documents sent to that member.

### What the code does today

`LanguageSwitcher` (`frontend/src/components/language-switcher.tsx`) calls `router.push` with the same path and the new locale. The join overview and the phone signing page mount that switcher. The wizard state in `adult-join-form.tsx` and `child-join-form.tsx` is React state on the page. The page lives under `app/[locale]/`, so the navigation remounts it and the state is gone. Nothing is written to `localStorage` or `sessionStorage`. A refresh already clears the draft. That part stays.

[Club member onboarding](club-onboarding.md) already asked for a language choice on step 1, kept for the visit in memory only. The switcher does not do that, because it leaves the page.

The wizard itself starts at About you. It has no language step. Locale comes from the URL.

`Club.communication_language` (`backend/clubs/models.py`, migration `backend/clubs/migrations/0009_club_active_and_language.py`) is the club's language. `resolve_document_language` in `backend/clubs/document_copy.py` uses an explicit locale, otherwise the club, otherwise English. There is no language on `Member` or `MemberRecord`. The enrolment PDF uses the club language, not the language the person was reading.

The join-code email already takes the locale of the request (`backend/clubmgmt/onboarding_code.py`).

### What to change

The wizard's first step is the language: English, French, German, Luxembourgish, shown as the names the switcher already uses. The person picks one before any personal field. That choice is the locale for the rest of the visit and the value stored on the member at approval.

A later switch, on that form, must keep the draft. Keep a module-level map in the join client code, keyed by the join token. Before the locale navigation, write the draft into the map. After the new page mounts, read it back. A full reload constructs the map again, empty, so a refresh still clears the draft. Do not use `localStorage` or `sessionStorage`. Do not put the social security number or the signature image anywhere but that in-memory map, and do not log it.

Add `Member.communication_language`, a short code, blank until set. Blank means "use the club language", so existing members do not all become English. Approval of an adult or a child writes the language chosen on that form. A guardian who is also joining gets the same choice. The member form can edit it later. Copy in English, French, German, and Luxembourgish.

`resolve_document_language` gains an optional member. For a document or email addressed to that member, the member's language wins when it is set, then the club's, then English. Club mail still uses `Club.communication_language`.

The first code pull request does four things: the language step, the in-memory draft, the new field and its editor, and the enrolment PDF language for PDFs generated from then on. A stored PDF is not rebuilt. A follow-up, still unstacked, passes the member into the other member-addressed emails. It does not change club-addressed mail.

### Tests

A unit test writes a last name into the draft map, reads it back for the same token, and reads nothing for another token. The join modules do not reference `localStorage` or `sessionStorage`. After approval, `Member.communication_language` is the locale of the form. A member with a blank language still resolves to the club language. A French choice on a German-speaking club produces a new enrolment PDF whose title is "Fiche d'adhésion". An old stored PDF file is untouched.

## 5. Required fields

Mark mandatory fields with an asterisk and add a legend. If every field on the form is mandatory, show an info line on the first step instead of asterisks. Apply this to onboarding, and name the other forms that should follow.

### What the code does today

Join labels have no asterisk. The error appears when the person presses Next. Red stays the error colour. The asterisk is not an error, so it uses the normal text colour.

Adult form, what is required today (`aboutError`, `addressError`, `rulesError` in `adult-join-form.tsx`, and the same checks in `onboarding_adult.py`):

| Step | Required | Not required |
| --- | --- | --- |
| About | Last name, first name, date of birth, sex, nationality, social security country, social security number, and at least one of home phone or mobile | The other phone. Emergency contacts, unless a row was started, in which case that row must be complete. Email is shown and is not editable. |
| Address | Street, house number, postal code, locality | Address line 2. Country defaults to LU. |
| Health | Goes away with section 1. Until then, nothing is required if the step is left empty. | |
| Consents and signature | The social choice, once section 2 is built. The drawn signature. The médico file only when the club requires it, until section 1 removes it. | Web page and print. Photo, unless the club requires it. |

The child form matches that shape: guardian name, mobile, and relation; each child's name, date of birth, sex, nationality, and social security number; one shared address; one signature. Emergency contacts stay optional. "I am also joining" stays off and optional.

No onboarding step is a form on which every field is mandatory, and the form as a whole is not either. The all-required info line is therefore not the one this form uses.

### What to change

On onboarding, put an asterisk on each mandatory label and one legend at the top of the form: "Fields marked with * are required." French: "Les champs marqués d'un * sont obligatoires." German: "Felder mit * sind Pflichtfelder." Luxembourgish: "Felder mat * sinn obligatoresch."

The two phones are a pair. Neither phone label gets an asterisk. One line says at least one phone is required. A started emergency row still uses asterisks on the fields of that row. Line 2 and the optional photo do not.

The language step is one required choice. It does not use the all-required line, because the rest of the form has optional fields. The legend covers it.

The info line, for a form where every field is mandatory, is: "Every field on this form is required." French: "Tous les champs de ce formulaire sont obligatoires." German: "Alle Felder in diesem Formular sind Pflichtfelder." Luxembourgish: "All Felder an dësem Formulaire sinn obligatoresch." It sits on the first step, and that form does not also sprinkle asterisks.

Other forms, in a later unstacked pull request, not in the onboarding one:

- The club member create and edit panel (`member-form-panel.tsx`). It mixes required and optional fields, so it gets asterisks and the legend.
- The LTF staff panel (`ltf-staff-panel.tsx`). Same rule.
- Import stays a spreadsheet. The column titles and the row errors stay as they are.
- A dialog that is one required reason, such as cancelling an invoice, already says the reason is required. Leave it.

### Tests

The adult about step shows an asterisk on last name and the legend, and it does not show the all-required sentence. Home phone has no asterisk. The four catalogs share the new keys. A render of the member form is not part of this pull request.

## 6. Signature name

Faustino decided on 10 Dec 2026 to remove the retype. The signature step shows the name read-only. Pull request 6 is approved and is no longer open.

### Why it works this way

The onboarding spec of 27 Nov 2026 (`a178fcfc`, [Club member onboarding](club-onboarding.md), section 4) defines the signature as a simple electronic signature: a drawn signature plus the signer's name, matching the adult or the guardian on the form. It does not cite a statute that requires the name to be typed a second time. It says "in the eIDAS sense of a drawn signature plus the signer's name".

The check landed on 30 Nov 2026 in `cbb57277` ("Store an adult join application with a drawn signature."). `_names_match` in `backend/clubmgmt/onboarding_adult.py` splits the typed string into last name then first name, normalizes both, and compares them with the form. A mismatch returns `signer_mismatch`. The child path uses the same helper against the guardian (`onboarding_child.py`).

The typed string is not what is stored. The audit payload saves `signer_name` as the form's last name and first name. A test asserts the raw typed value is not inside the application JSON (`test_onboarding_adult.py`). The enrolment PDF prints that stored name.

The phone pad does not ask for the name. [Phone signature hand-off](join-signature-handoff.md), decided 1 Dec 2026, keeps the typed name on the computer. The hint on the computer is `signerHint`: draw the signature, then type the last name and first name as they are above. The label is `signerName`.

So the retype is a product check that the signer is the person already named on the form. The stored name is the form's name either way. Nothing in the repository quotes a law that requires the person to type it again.

### What to change

On the signature step, show the name read-only: last name, then first name, the same order as today. Adult: the applicant. Child: the guardian. They correct a mistake by going back to the name step. There is no text field, no `signer_name` on the submit, and no `signer_mismatch`. The audit still stores the form's name. The drawn signature stays required. The phone page stays without a name field. The PDF already prints the stored name, so its layout does not change.

### Tests

An adult submit with no `signer_name` and a drawn signature is accepted, and the audit name is the form name. A child submit stores the guardian's name. The form shows the name as text, not as an input. `signer_mismatch` is not returned.

## 7. Fees on the onboarding tab

On `/dashboard/club/settings?tab=onboarding`, add settings for whether the join form shows the membership fee, and whether the club charges a license fee. When the membership fee is shown, show the yearly amount, the number of billings, and the exact amount of each invoice. 300 EUR a year with 2 billings means two invoices of 150 EUR. An amount that does not divide evenly is handled in cents, and the remainder goes on the last invoice. The license fee, when charged, shows its amount.

Faustino decided on 10 Dec 2026 that this is information only. The onboarding form shows the amounts. Nothing on that form creates an invoice.

### What the code does today

The public overview already lists every active membership fee for the current year, and the license fee when its amount is greater than zero (`_fees` and `_license_fee` in `backend/clubmgmt/onboarding_public.py`). The join overview prints them (`frontend/src/components/join/club-join-overview.tsx`). There is no switch to hide them. There is no per-invoice split. A year with two billings is not shown as two halves.

The models, in `backend/clubmgmt/models.py`:

| Model | Role |
| --- | --- |
| `MembershipFee` | Name, amount, year, active flag, per club. A club can have several, for example adult and youth. |
| `MembershipFeePrice` | A later price from a date. `amount_for_year` is the price the invoice uses. |
| `MembershipBilling` | How many times the club bills that year (`sequence`), a label, and which one of those bills also carries the license fee (`charges_license_fee`). No rows means one billing. |
| `ClubLicenseFee` | One row per club. Name and amount. Not rebated. Charged once per member, on the billing marked for it. |
| `ClubLicenseFeePrice` | A later license price, the same way as the membership price. |

`household_plan` in `backend/clubmgmt/billing.py` puts the full yearly amount on the invoice line. It does not divide by the number of billings. Two billings today mean two invoices of the full year amount, if the club issues both, not two halves. The license fee is added whole, on one installment.

The onboarding tab today has the public link, invites, the equipment note, and the médico requirement. It does not edit fees. Fees are edited on the existing fee screens. Approval can still generate a membership invoice from those screens' data. That tick is not the join form, and this spec does not change it.

### What to change

Recommended shape, so the form and the invoices cannot drift apart:

- `ClubOnboardingSettings.show_membership_fees`, default true. True keeps today's overview. False sends an empty fee list to the public page even when the club has fees.
- `ClubOnboardingSettings.show_license_fee`, default true. False hides the license fee. An amount of zero or no `ClubLicenseFee` row already hides it.
- The yearly amount is `MembershipFeePrice.amount_for_year` for each active fee. The number of billings is the number of `MembershipBilling` rows for the current year, or 1 when there are none. The onboarding tab shows that preview and does not store a second price.
- The overview, when the switch is on, shows each fee by name, the yearly total, and one line per invoice. Example, fake: Adult · 300.00 EUR a year · 2 invoices of 150.00 EUR.
- The license fee is one amount, not split. Example: License fee · 25.00 EUR.
- Nothing in this pull request calls `create_membership_invoice` or writes an `Invoice`.

Cents. Convert the yearly amount to cents. `base` is the cents divided by the number of billings, ignoring the remainder. The first invoices are `base` cents. The last invoice is `base` plus the remainder, so the sum equals the yearly amount.

| Yearly | Billings | Shown |
| --- | --- | --- |
| 300.00 EUR | 2 | 150.00 and 150.00 |
| 100.00 EUR | 3 | 33.33, 33.33, and 33.34 |
| 10.00 EUR | 3 | 3.33, 3.33, and 3.34 |

Say clearly on the tab, in all four languages, that this is what the applicant sees, and that issuing invoices is still done from the fee screens. Also say that today's invoices still charge the full yearly amount on each billing. The split on the form is information. It does not change `billing.py`. A second stored price, and a save that writes `MembershipFeePrice` or `MembershipBilling` from this tab, are not part of this build. Faustino closed those options on 10 Dec 2026: the form shows the amounts, and nothing creates invoices.

### Tests

Overview for a club with an active fee of 300.00 and two billing rows includes two amounts of 150.00. A fee of 100.00 and three rows includes 33.33, 33.33, and 33.34. The sum equals the yearly amount. With the switch off, the payload's fee list is empty and the page does not show 300.00. No `Invoice` is created. `billing.py` tests that already expect the full yearly amount on an installment still pass, because this pull request does not change that function.

## Build order

The numbered list in "How the work is split" is the order to open them. Sex labels, the language step, fee display, and photo-publishing consent do not depend on each other. Required-field marks come after the language step. The signature pull request is approved. The health pull request adds the contrôle médico-sportif badge and the certificate reader, and it does not wait on the old Spec 2. Photo-publishing consent is not last.

## Decisions (10 Dec 2026)

Faustino decided these.

1. The health badge stays, and only for a member whose Is competing flag is on. Club admins set that flag. The member does not. Turning it on tells a member aged 7 through 50, or a minor's guardians, that the médico-sportif exam is mandatory, in the app and by email, with a link to guichet.public.lu. On 1 November a job tells each club's admins once per year. The admin then chooses who receives a reminder. Nothing is emailed to members by the job. The examination stays mandatory from age 7 up to and including 50. The médico-sportif file is a club list, "Conclusions des examens médico-sportif", not a certificate for one person. A club admin uploads it. The app checks the title, the Service Médico-Sportif footer, the column headers, and the club name, reads each TAEKWONDO row, matches the matricule through `ssn_key` without storing or logging it, and cross-checks the date of birth. A member or a guardian may upload the same list, and only their row is applied. The file is discarded after the preview. Store only a digit, 0 Apte, 1 Apte temporairement, 2 Inapte temporairement, 3 Inapte, plus the examination date and the re-exam year. The outcome is never shown as text. The preview shows member ids and a badge colour, and unmatched rows as a count only. The badge is an outline with no data, green for 0, amber for 1 and 2, red for 3, and an outline again on 1 January after the re-exam year. Red for digit 3 is a deliberate exception to the rule that red is for errors. The colour is visible to the member, their guardian, the club admins, and LTF. Text comes from pdf.js, pdfminer, or pdftotext, in memory. OCR is only for a photo or a scan. The reader does not edit the card-verification files. That edit would be treated as a protected path.
2. Photo consent uses the official English, French, and German text of Articles 6(1)(a), 7, 8, and 13 from CELEX 32016R0679, with the EUR-Lex link, then the short summary. Luxembourgish is our unofficial translation and links the official French and German texts. A code comment says `pending legal review`. The screen ships as written. This item is not built last.
3. Fees on the onboarding form are information only. The form shows the amounts. Nothing creates invoices.

4. The signature step no longer asks for the name again. The name already on the form is shown read-only. Pull request 6 is in scope.
5. Stored health data is purged by `purge_health_data`. `--dry-run` prints counts only. The delete is `python manage.py purge_health_data --confirm`, run by Faustino in the Coolify terminal after he has read the counts. It refuses to run without `--confirm`, it is irreversible, and it is safe to run again.
6. A result is valid until 31 December of the re-exam year. The badge returns to an outline on 1 January of the next year.
7. Signed enrolment PDFs that already contain a health section are regenerated without that section. `python manage.py purge_health_data --regenerate-pdfs --dry-run` prints counts and ids. `python manage.py purge_health_data --regenerate-pdfs --confirm` re-renders each file from the stored data with the current template, keeps the drawn signature, the signer name, the signing date, and the audit lines, adds a footer line in the document language, stores the new hash and `regenerated_at`, and deletes the old file. A row that already has `regenerated_at` is skipped. The new file is not byte-identical to the signed original. That was accepted because the health section must not remain on file, and the signature and the audit of who signed, and when, stay on the new page.
