# Committee changes, 9 December 2026

Status: spec only. No app code until this spec is merged and the maintainer says go. Nothing in this pull request changes the app, the database, or a dependency.

The LTF committee decided these seven points on 9 Dec 2026. Each section says what the code does today, what should change, how to split the work, and how to test it. The decisions at the end are for Faustino. Each one has a recommended default. This spec does not choose the irreversible ones.

The fourteen spec files already in `docs/specs/` have no number in the name. This file is number 15 so the next spec can follow it.

Examples are fake. Example Dojang, Lea Keller, and Ada Keller are not real people. Amounts such as 300.00 EUR are examples, not a club's fees.

Parent notes: [Club member onboarding](club-onboarding.md), [Enrolment PDF and Documents](enrolment-documents.md), [Media consent badge](media-consent-badge.md).

## In plain words

1. The app stops collecting medical information about members.
2. Before someone agrees or declines photo publishing, they can open a short explanation of the relevant GDPR articles. Neither choice is pre-ticked.
3. Written-out sex labels use the committee's words. Abbreviations and signs stay as they are.
4. Onboarding starts by picking a language, a language switch keeps what was typed, and each member can have a communication language.
5. Mandatory fields are marked, with a legend.
6. The signature step stops asking the person to type their name again, unless Faustino finds a legal reason to keep that.
7. Club settings, on the onboarding tab, can say whether the join form shows the membership fee and the license fee. The first build only displays the figures. It does not create invoices.

## Protected paths

None of the build pull requests below edit a protected file.

| File | Why this work leaves it alone |
| --- | --- |
| `backend/licenses/card_rendering.py` | A license card prints sex as `M` or `F`. That is an abbreviation. This spec does not change cards. |
| `backend/licenses/stripe_adapter.py` | No payment change. |
| `backend/clubs/display_dates.py` and `frontend/src/lib/date-display.ts` | Dates stay as they are. The enrolment PDF already calls the date helpers. Removing the health section edits the enrolment template, not these files. |
| `backend/imports/views.py`, `backend/setup/dates.py`, `frontend/src/lib/import-date-format.ts` | Import and export keep sex as `M` or `F`. They have no medical column. |
| `.github/workflows/protected-paths.yml`, `.github/scripts/protected-paths.js`, `.github/scripts/protected-paths.test.js`, `.github/CODEOWNERS` | Untouched. |

No pull request in this plan needs the `faustino-ok` label. Printing a written-out sex word on the license card would touch `card_rendering.py` and would need Faustino. This plan does not do that.

## How the work is split

Each build is its own pull request onto `develop`. None of them stacks. No lockfile and no package upgrade. Fake data only.

1. This spec. Documentation only.
2. Stop collecting and showing health. Do not delete stored rows, files, or signed PDFs.
3. Photo-publishing consent: the panel, the required choice, and the stored timestamp and text version.
4. Written-out sex labels.
5. Onboarding language step, in-memory draft, and the member's communication language.
6. Required-field marks on onboarding. After 5, so the steps match.
7. Signature name, only after Faustino confirms the recommendation below.
8. Fee display on the onboarding tab and the public join overview. Display only.

A purge of stored health data is not in that list. It waits for Faustino. If he chooses a purge, the command that only prints counts comes first, and a second pull request does the delete only after he has read the counts.

## 1. No medical information

The committee decided that no medical information about members may be collected.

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

Spec 2 conflicts with this rule. [Club member onboarding](club-onboarding.md) still describes the health questions, the GDPR Article 9 tick, the médico-sportif file, and "Spec 2, Health Badge and Médico-sportif Tracking": a green, yellow, and red badge, a cleared-to-train flag, and category A check-ups, read from `MemberHealthNote`. That badge is not built. `MedicalCheckup` is only the date-and-notes model above. Spec 2 must not be built. The health-removal pull request adds a short note at the top of `club-onboarding.md` saying those health sections are withdrawn by this spec. It does not rewrite the old sections.

These are not member medical records. Leave them.

- Emergency contacts. `MemberContact.is_emergency` and `is_primary`, the join contact rows, and the Emergency contacts section of the enrolment PDF. They are a name, a relation, and a phone. Recommended: keep them.
- The German social-security check that refuses a health-insurance card number (`health_card` in the join messages, `backend/members/ssn_countries.py`). That checks the number type. It does not store a diagnosis.
- `SubsidyCase.medical_fee` (`0010_subsidy_files_and_costs.py`). This is a money amount on a subsidy file, printed as "Frais medicaux". It is not a member's conditions, allergies, or certificate. Recommended: leave the amount. Renaming the label is a separate decision.
- Height and weight on competition teams. They are not a health questionnaire.

### What to change

Remove health from the join forms, the join API, the member club-record panel, Django admin, and PDFs generated from now on.

- The adult wizard drops the Health step. The child form drops the health and médico blocks. Emergency contacts stay.
- The API does not read `health_codes`, `health_none`, `medical_summary`, `health_consent`, or a médico file. If an old client still sends them, they are ignored and nothing is written. A new submission stores empty health columns and no médico file.
- Approval does not create a `MemberHealthNote`.
- The onboarding tab drops the médico requirement. The column can stay unused until a later purge.
- The member panel drops medical notes and check-ups. The serializer stops returning `medical_notes` and the check-up list. Django admin drops `MedicalCheckup` and hides `medical_notes`.
- A PDF generated after this change has no Health section and no "Health data processing" row. `enrolment_pdf.py` and `enrolment_pdf.html` change. `display_dates.py` does not.
- A PDF already stored is not rebuilt and not edited. The signed file stays byte for byte.
- The catalogue, the encrypted columns, `medical_notes`, `MedicalCheckup`, and the médico files stay on disk. Stopping collection is not the same as deleting what is already there.

### Data already stored

Two options. This spec does not pick one. Purging is irreversible.

- Keep the rows and files until a one-off command exists. The removal pull request does not delete them.
- Purge with a management command. The first version is `--dry-run` only. It prints counts and writes nothing. Counts, not values: submissions with a non-empty health answer, a non-empty summary, or a médico file; applicants the same way; `MemberHealthNote` rows; members with non-empty `medical_notes`; `MedicalCheckup` rows; médico files. No names, no answers, no file contents. A later command, and only after Faustino accepts those counts, clears the fields and deletes the médico files. It still does not rewrite a stored PDF.

Recommended default: keep the data. Ship the dry-run command only when Faustino asks for it. Do not delete in the removal pull request. Leave stored PDFs as the signed record.

### Tests

In `backend/clubmgmt/test_onboarding_adult.py` and `test_onboarding_child.py`: a submission with no health fields is accepted; health columns stay empty; a médico upload is not stored; emergency contacts are still stored. Approval does not create `MemberHealthNote`.

In `backend/clubmgmt/test_enrolment_pdf.py`: new HTML has no health heading and no certificate line, and it still has the emergency contact. An already stored PDF file is not opened for rewrite.

Frontend: the adult and child forms no longer render the health questions or the médico file. The onboarding settings test no longer finds the médico control. The four message catalogs drop the unused health keys together, so `npm run check:i18n` stays even. The German health-card social-security message stays.

The dry-run command, if it is built later, is tested with a fixture that has one health note and one empty member. The output is two counts. The database is unchanged afterwards.

## 2. Photo publishing consent

Before the person agrees or declines, show a short plain-language summary of the relevant GDPR articles, in English, French, German, and Luxembourgish. The articles are:

- Art. 6(1)(a), lawful basis: consent
- Art. 7, conditions for consent, including withdrawal at any time
- Art. 8, children. Luxembourg's age is 16, so a guardian consents for a minor
- Art. 13, information the club has to provide

Do not quote the article text. Cite the article and summarize it. The copy needs legal review.

### What the code does today

Social media is one tick, `MemberRecord.publish_social`, from the publish-social change. Web page is `publish_webpage`. Print is `publish_print`. All three default to false, so "not asked" and "declined" look the same. There is no timestamp and no text version.

The join form (`adult-join-form.tsx`, `child-join-form.tsx`) shows Photo and film as three checkboxes, all off, plus Select all and Clear. Copy keys: `publicationTitle`, `publicationSelectAll`, `publicationClear`, `publishSocial`, `publishWebpage`, `publishPrint`. The old network names `publishFacebook`, `publishInstagram`, `publishX`, and `publishTiktok` are still in the catalogs. The form sends `publish_social`, `publish_webpage`, and `publish_print`. A child can differ from a sibling. Approval copies the booleans onto that member's club record. The enrolment PDF lists the three as Yes or No. The badge spec is [Media consent badge](media-consent-badge.md). The badge is not part of this change.

`publication_social_allowed` in `backend/clubmgmt/publication.py` treats a stored join file as allowed when `publish_social` is true, or when all four old network keys are present and true.

### What to change

The panel sits next to the single social consent, not instead of web page and print. Web page and print stay optional ticks, still off until chosen.

The social control is two choices, Agree and Decline. Neither is selected when the step opens. The person cannot continue until they pick one. A checkbox that starts off is not enough, because that stores a decline without a choice.

An expandable panel next to that control starts closed. Opening it shows the four short summaries, each with its article number. The public page does not say "needs legal review". That mark stays in this spec and in a comment next to the message keys, for the lawyer. The strings below are drafts, not quotations, and they are not ready for members until the review changes or accepts them.

Draft, needs legal review.

| | English | French | German | Luxembourgish |
| --- | --- | --- | --- | --- |
| Art. 6(1)(a) | The club publishes a photo only if you agree. You can join without agreeing. | Le club publie une photo seulement si vous êtes d'accord. Vous pouvez adhérer sans être d'accord. | Der Verein veröffentlicht ein Foto nur, wenn Sie zustimmen. Sie können auch ohne Zustimmung Mitglied werden. | De Club verëffentlecht eng Foto nëmmen, wann Dir averstan sidd. Dir kënnt Member ginn, ouni d'accord ze sinn. |
| Art. 7 | You can refuse. You can take the agreement back later, and the club then stops using the photo for this purpose. | Vous pouvez refuser. Vous pouvez retirer votre accord plus tard, et le club cesse alors d'utiliser la photo dans ce but. | Sie können ablehnen. Sie können die Zustimmung später zurücknehmen. Der Verein nutzt das Foto dann nicht mehr für diesen Zweck. | Dir kënnt refuséieren. Dir kënnt d'Zoustëmmung méi spéit zréckzéien. De Club benotzt d'Foto duerno net méi fir dësen Zweck. |
| Art. 8 | In Luxembourg, a person under 16 does not agree alone. A parent or legal guardian agrees for them. | Au Luxembourg, une personne de moins de 16 ans ne consent pas seule. Un parent ou le responsable légal consent pour elle. | In Luxemburg stimmt eine Person unter 16 Jahren nicht allein zu. Ein Elternteil oder der gesetzliche Vertreter stimmt für sie zu. | Zu Lëtzebuerg stëmmt eng Persoun ënner 16 Joer net eleng zou. Elteren oder de gesetzleche Vertrieder stëmmen fir si zou. |
| Art. 13 | This club is responsible. The purpose is to publish the photo on the club's social media. You can ask what is kept and ask for it to be removed. | Ce club est responsable. Le but est de publier la photo sur ses réseaux sociaux. Vous pouvez demander ce qui est conservé et demander de le retirer. | Dieser Verein ist verantwortlich. Der Zweck ist die Veröffentlichung des Fotos in den sozialen Medien des Vereins. Sie können fragen, was gespeichert ist, und die Löschung verlangen. | Dëse Club ass verantwortlech. Den Zweck ass, d'Foto op de soziale Medie vum Club ze verëffentlechen. Dir kënnt froen, wat gespäichert ass, a froen, et ewechzehuelen. |

The text version is a short id, `photo-social-2026-12-09`. If the lawyer changes a sentence, the id changes. The database stores the id, not a copy of the four paragraphs.

Store, on the application and then on `MemberRecord`:

- `publish_social`: true only when they chose Agree
- `publication_social_at`: the time of the choice, UTC, shown in Luxembourg as `DD.MM.YYYY HH:mm`
- `publication_social_text_version`: the id above

Empty timestamp means this version of the text was not shown. Existing members keep their current boolean and an empty timestamp. Do not invent a past consent.

On a child application the guardian chooses for each child. An adult applicant chooses for themselves. A guardian who is also joining chooses once for themselves and once for each child. The first build does not add a separate choice for a 16 or 17 year old on the child path. The guardian already signs that form.

Taking the choice back uses the tick that is already on the member's club record. Saving a different social choice writes a new timestamp and the current text version. This pull request does not add a new public withdrawal page.

The enrolment PDF keeps a Yes or No line for social media. It can add the date of the choice when a timestamp exists. It does not paste the article summaries. A PDF already stored is not rebuilt.

### Tests

Adult and child submits with no social choice return a field error and store nothing. Agree stores true, a timestamp, and `photo-social-2026-12-09`. Decline stores false with the same timestamp and version. Web page and print can still be false. An existing member with `publish_social` false and an empty timestamp is unchanged by migration. Saving the club record from false to true sets a new timestamp. The join form test finds neither choice selected on first render, and finds the article numbers inside the closed panel's content. The four catalogs have the same new keys. No test looks for a quotation of the regulation.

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

The person is asked to type their last name and first name again next to the signature. The recommendation is to show that name from the member or the guardian, read-only, unless there is a legal reason to keep the retyping.

### Why it works this way

The onboarding spec of 27 Nov 2026 (`a178fcfc`, [Club member onboarding](club-onboarding.md), section 4) defines the signature as a simple electronic signature: a drawn signature plus the signer's name, matching the adult or the guardian on the form. It does not cite a statute that requires the name to be typed a second time. It says "in the eIDAS sense of a drawn signature plus the signer's name".

The check landed on 30 Nov 2026 in `cbb57277` ("Store an adult join application with a drawn signature."). `_names_match` in `backend/clubmgmt/onboarding_adult.py` splits the typed string into last name then first name, normalizes both, and compares them with the form. A mismatch returns `signer_mismatch`. The child path uses the same helper against the guardian (`onboarding_child.py`).

The typed string is not what is stored. The audit payload saves `signer_name` as the form's last name and first name. A test asserts the raw typed value is not inside the application JSON (`test_onboarding_adult.py`). The enrolment PDF prints that stored name.

The phone pad does not ask for the name. [Phone signature hand-off](join-signature-handoff.md), decided 1 Dec 2026, keeps the typed name on the computer. The hint on the computer is `signerHint`: draw the signature, then type the last name and first name as they are above. The label is `signerName`.

So the retype is a product check that the signer is the person already named on the form. The stored name is the form's name either way. Nothing in the repository quotes a law that requires the person to type it again.

### What to change, if Faustino agrees

On the signature step, show the name read-only: last name, then first name, the same order as today. Adult: the applicant. Child: the guardian. They correct a mistake by going back to the name step. There is no text field, no `signer_name` on the submit, and no `signer_mismatch`. The audit still stores the form's name. The drawn signature stays required. The phone page stays without a name field. The PDF already prints the stored name, so its layout does not change.

If Faustino wants the retype kept, this pull request is not opened. The check and the hint stay.

### Tests

Only if the change is approved. An adult submit with no `signer_name` and a drawn signature is accepted, and the audit name is the form name. A child submit stores the guardian's name. The form shows the name as text, not as an input. `signer_mismatch` is not returned.

## 7. Fees on the onboarding tab

On `/dashboard/club/settings?tab=onboarding`, add settings for whether the join form shows the membership fee, and whether the club charges a license fee. When the membership fee is shown, show the yearly amount, the number of billings, and the exact amount of each invoice. 300 EUR a year with 2 billings means two invoices of 150 EUR. An amount that does not divide evenly is handled in cents, and the remainder goes on the last invoice. The license fee, when charged, shows its amount.

The first build displays these figures. It does not create invoices.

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

Say clearly on the tab, in all four languages, that this is what the applicant sees, and that issuing invoices is still done from the fee screens. Also say that today's invoices still charge the full yearly amount on each billing. The split on the form is the explanation the committee asked to show. It is not yet how `billing.py` divides a year. Changing that division is a later decision, not this build.

Alternative, if Faustino wants the numbers typed on this tab even when they differ from the billed fee: store `membership_fee_year_amount` and `membership_billings_per_year` on `ClubOnboardingSettings`, and a separate license amount. The form shows those, and the invoice engine ignores them. That can show 150 EUR while the real invoice is 300 EUR. Not recommended.

Alternative, if the amount on this tab should be the billed amount: saving it writes `MembershipFeePrice` or `ClubLicenseFeePrice`, and saving the count writes `MembershipBilling` rows. That changes what a later invoice will charge, even though this pull request still creates no invoice. Not in the first build.

### Tests

Overview for a club with an active fee of 300.00 and two billing rows includes two amounts of 150.00. A fee of 100.00 and three rows includes 33.33, 33.33, and 33.34. The sum equals the yearly amount. With the switch off, the payload's fee list is empty and the page does not show 300.00. No `Invoice` is created. `billing.py` tests that already expect the full yearly amount on an installment still pass, because this pull request does not change that function.

## Build order

The numbered list in "How the work is split" is the order to open them. 3, 4, and 8 do not depend on each other. 6 comes after 5. 7 waits for the signature decision. 2 should land before anyone starts the health badge, because Spec 2 conflicts with section 1.

## Decisions for Faustino

Recommended defaults are the ones to use if he does not say otherwise. The purge is the one that must not be assumed.

1. Stored health data. Recommended: keep it. The removal pull request does not delete rows, médico files, or signed PDFs. A `--dry-run` command that prints counts only is a later pull request, and only if he asks. A delete command waits until he has accepted the counts.
2. Spec 2, the health badge and médico-sportif tracking. Recommended: do not build it. The health-removal pull request marks those sections of the onboarding spec as withdrawn.
3. Subsidy `medical_fee`. Recommended: leave the money amount. It is not a member's medical record.
4. Emergency contacts. Recommended: keep them.
5. Photo consent covers social media only. Web page and print stay optional and off until ticked. Recommended.
6. The public form does not show the words "needs legal review". The lawyer reviews the draft table above before the consent pull request is merged. Recommended.
7. Store the text version id, not a copy of the four paragraphs. Existing members are not backfilled with a timestamp. Recommended.
8. A guardian chooses photo consent for each child. The first build does not add a separate choice for a 16 or 17 year old on the child path. Recommended.
9. Sex. Change written-out words only. Leave `M` and `F`, the signs, and the license card. Recommended.
10. Communication language lives on `Member`, blank until set. Blank still means the club language. The enrolment PDF for a new approval uses the member's choice. Other member emails follow in a later pull request. Recommended.
11. The join draft is a module-level map. Refresh clears it. No `localStorage` and no `sessionStorage`. Recommended.
12. Asterisks and the legend on onboarding first. The member form and the LTF staff form follow in their own pull request. Recommended.
13. Signature. Show the form's name read-only and stop the retype. No legal requirement to retype it was found in the specs or the code. If he wants it kept, pull request 7 is not opened.
14. Fee display reads the existing fee, price, and billing rows. It does not store a second price and does not create invoices. `billing.py` keeps charging the full yearly amount on each installment until a later decision. Recommended.
15. A club with several membership fees sees each fee, each split by the same billing count. Recommended.
