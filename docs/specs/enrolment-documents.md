# Enrolment PDF and Documents

Status: spec only. No app code until this spec is merged and the maintainer says go. Nothing in this pull request changes the app, the database, or a dependency.

Parent: [Club member onboarding](club-onboarding.md). The phone signature is [Phone signature hand-off](join-signature-handoff.md).

Examples are fake. Example Dojang and Lea Keller are not real people. `lea.keller@example.test` is not a real address.

## In plain words

Faustino decided on 3 Dec 2026 that a club hands its rules to the person on paper, in the dojang. The join form no longer asks them to tick “I accept the Règlement d'ordre intérieur…”, and it no longer shows a rules file or a rules link. Club settings no longer asks the club admin to upload a rules file or paste a rules link.

The rows already stored in `ClubRulesVersion` stay. There is no migration that deletes them, clears `is_current`, or drops the file column. An old signature that pointed at a version can still name that version. New applications simply do not ask for a new acceptance.

When a club admin approves an enrolment, the server writes a PDF of the signed form. The PDF includes the answers and the signature, whether that signature was drawn on the laptop pad or arrived from the phone. The file stays on this server. No third-party PDF service, no cloud signature product, and no copy of a minor’s form leaves the federation’s own infrastructure except when a club admin or a club coach downloads it and hands it over or emails it themselves.

Automatic email of that PDF is not part of this spec. That is a later decision.

A new Documents item, under Club settings, icon plus label, opens one page. The page is a card with a tab bar. The first tab is Enrolments: a table of those PDFs. Later tabs can be added without redesigning the bar.

## What comes off the screen

These pieces are removed from the interface only:

- The rules acceptance checkbox on the adult join wizard, including the sentence `I accept the Règlement d'ordre intérieur du {club}, version {version}`.
- The rules block on the public join overview (title, date, and the link to the file or the URL).
- The club-rules section on the Onboarding tab of club settings: the version list, the in-force date, the file picker, the link field, and Add version. Save no longer publishes a rules version.
- The “rules are not published” line where the phone code would be, and the `rules_missing` refusal on `POST .../signature-handoff/`. Creating a phone code no longer depends on a current `ClubRulesVersion`.
- The rules sentence on the phone signing page. The phone still shows the club name, the first name, and the pad.

These stay:

- `ClubRulesVersion` rows, files under `club-onboarding/rules/`, `is_current`, the hash, and the effective date.
- The signature pad, the typed name on the computer, and the phone hand-off.
- Health, address, médico-sportif file, and publication ticks, until a later spec changes publication. See [Media consent badge](media-consent-badge.md).

Copy in English, French, German, and Luxembourgish. French uses “licence” or “adhésion” as the rest of the app already does, not the American spelling. Red is only for an error.

## The PDF

Generated on approve, inside the approval transaction’s success path, on this server. Reuse the existing WeasyPrint adapter and the club letterhead in `licenses/pdf_utils.py`. Do not use the license-card renderer and do not add a PDF package.

The PDF is the fiche as signed:

- Club letterhead (name, logo, address).
- The adult’s last name, first name, date of birth, sex, nationality, address, phones, and the verified email.
- Publication ticks as they were on the form.
- Health answers and the short summary only as the approval record already stores them. They stay encrypted at rest. The PDF is a club document, not a public file.
- The signature image (laptop or phone) and the typed name.
- The UTC time, shown in Luxembourg as `DD.MM.YYYY HH:mm`.
- A line that the club rules were handed over in person, not ticked online.

Social security number: the PDF shows 13 bullets, the same mask as the review step. The full number stays only on the member record. The PDF is not served on a public URL. A club admin and a club coach of that club can download it.

The file is stored next to the submission, the same way the spec already planned a signed PDF, with a SHA-256 of the bytes. If `FERNET_KEYS` is missing, approval still refuses to store secrets, as it does today.

One PDF per approved adult. A child path, when it exists later, is one PDF per child. Each child’s PDF carries the guardian’s signature. This spec does not build the child path. There is no household PDF.

## Documents menu

The item sits in the club sidebar under the Club settings area. It is an icon plus a short label, in English, French, German, and Luxembourgish.

| Locale | Label |
| --- | --- |
| en | Documents |
| fr | Documents |
| de | Dokumente |
| lb | Dokumenter |

The page is one card. Inside it, a tab bar. The first tab is Enrolments (fr Adhésions, de Aufnahmen, lb Bäitrittsformulairen). The bar is the existing underline tabs, so a later tab is another entry, not a new page chrome.

The Enrolments table:

| Column | Content |
| --- | --- |
| Member | Last name, then first name. Example: KELLER Lea |
| Enrolled | The date the form was sent, `DD.MM.YYYY` |
| Approved | The date the club admin approved it, `DD.MM.YYYY` |
| File | A download button, icon plus the label Download |

Empty state: a sentence that no enrolment PDF has been generated yet. No member from another club. A club admin and a club coach of that club both see this menu and can download the file. LTF admin does not see another club’s PDFs from this menu unless they are acting as that club.

If an approval is undone, the PDF stays. The row is marked Withdrawn. The file is not deleted.

Download is the file. It is not a new public link.

The new member is not emailed the PDF by the app. The club downloads it and hands it over, or emails it from their own mail. The empty-state and the page hint say that in all four languages.

## Noted fix, not built in this spec

After a phone signature, the laptop currently shows two signing areas: the large pad, still empty, and under it the QR panel saying the signature was received. Faustino wants one signature on screen.

When this is built, as its own small fix and not as part of the PDF work:

- The drawing from the phone is shown in the main pad. The empty pad is not left beside it.
- The QR block shrinks to one line: “Signed on your phone at HH:mm”, Luxembourg time. Same shape in French, German, and Luxembourgish.
- Re-sign and Cancel QR stay on that line, icon plus label.
- A later stroke on the laptop replaces the phone drawing, and a later phone drawing replaces the laptop stroke. Last drawing wins, as the hand-off spec already says.

## Decisions (3 Dec 2026)

1. Club rules are handed out in person. The app does not present them and does not record an online acceptance.
2. Stored `ClubRulesVersion` data stays. No destructive migration.
3. The signed enrolment PDF is generated on this server when the club admin approves.
4. The club downloads the PDF and hands it over or emails it. The app does not send it automatically.
5. Documents is one menu item, one card, one tab bar, first tab Enrolments.
6. The phone-signature layout above is noted here and is not part of the first build of this spec.
7. A child enrolment is one PDF per child, not one PDF for the household. Each child’s PDF carries the guardian’s signature. Answered 3 Dec 2026, 16:24 Paris time.
8. A club admin and a club coach may both download an enrolment PDF. Answered 3 Dec 2026, 16:24 Paris time.
9. The social security number on the PDF is 13 bullets, the same mask as the review step. The full number stays only on the member record. Answered 3 Dec 2026, 16:24 Paris time.
10. Documents sits in the club sidebar under the Club settings area. Answered 3 Dec 2026, 16:24 Paris time.
11. If an approval is undone, the PDF is kept and marked withdrawn. It is not deleted. Answered 3 Dec 2026, 16:24 Paris time.

## Open questions

None. The questions from the first draft were answered on 3 Dec 2026.
