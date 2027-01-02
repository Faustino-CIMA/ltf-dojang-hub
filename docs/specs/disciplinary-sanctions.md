# Disciplinary license suspension and revocation

Status: Phase 1/2 is live. This page is the product rule, including the open-ended ban, the SSN identity of a sanction, and the club filter on the draft panel.

Faustino decided the product points on 30 Dec 2026. Nothing in this spec is still open. Defaults that were not named in that review are marked **decided default**.

The work is two phases:

- **Phase 1/2.** Disciplinary sanctions, right of defense, appeal, and the public verify page.
- **Phase 2/2.** Member and athlete complaints, including a complaint against a club member or an LTF committee member.

Phase 2/2 is not built in Phase 1/2. The case row, the parties, the documents, and the exclusion of the subject are built in Phase 1/2 so Phase 2/2 adds a filing path without rewriting Phase 1/2.

Examples are fake. Example Dojang, KELLER Lea, and `lea.keller@example.test` are not real people.

Parent notes: [Invoice cancellation](invoice-cancellation-and-member-removal.md), [Import and export](data-exchange.md), [Committee changes](15-committee-changes-dec-2026.md). Emails follow `docs/email-and-invoice-rules.md`. Screens follow `docs/ui-design-rules.md`. English UI uses `license`. French uses `licence` (`docs/i18n-glossary.md`).

## In plain words

LTF opens a disciplinary case on a member. From the notice until the case is closed, the member's license shows an **Investigation** badge. Hover or click says **Competing prohibited**. The badge does not show the facts of the case. A draft that has not been notified shows no badge.

The member, or the guardian of a minor, is told the facts, the proposed sanction, and the deadline to answer. On opening, LTF may tick **suspend immediately**, or **suspend automatically after the defense deadline** if the case is still unresolved, or neither and decide by hand after defense closes.

After defense, LTF may suspend the license until a date, or revoke it. A revocation ban on new licenses defaults to 90 days, can be changed on the case, and LTF can lift it at any time. LTF may also choose an open-ended ban that stays in force until LTF closes it with a written reason. The sanction follows the person: the case stores the HMAC of the social security number, never the plain number, and every license block matches that key as well as the member id. While the license is suspended or revoked, the card and the public QR page say the license is not valid. They do not say why. When a temporary suspension ends, the same license becomes Active again if it is still inside its dates, or Expired if those dates have passed. A revoked license stays revoked. After the ban ends or is lifted, the club may order a new license. The revoked license fee stays paid. Disciplinary revocation does not write a credit note.

The subject may appeal. The license stays suspended or revoked during the appeal unless LTF lifts it.

## What the code does today

There is no disciplinary case, complaint, defense, appeal, or suspension.

`License.Status` is `pending`, `active`, `expired`, `revoked` (`backend/licenses/models.py`). `revoked` is already used by finance cancellation (`backend/licenses/cancellations.py`) and by LTF staff revoke (`backend/members/ltf_staff.py`). History events are `issued`, `renewed`, `status_changed`, `expired`, `revoked`, `payment_linked` (`LicenseHistoryEvent`). `unique_active_license_per_member_group` applies only to `status="active"`. `find_conflicting_licenses` in `backend/licenses/policy.py` treats only pending and active as blockers, so a revoked license does not block a new order.

Ordering goes through `validate_member_license_order`: single club order (`OrderCreateSerializer` in `backend/licenses/serializers.py`), club batch (`ClubOrderViewSet.batch` and `ClubOrderBatchSerializer` in `backend/licenses/views.py`), and eligibility. Direct create is `LicenseViewSet.perform_create`. Direct edit is `LicenseViewSet.perform_update`, LTF Admin only. Club data import creates licenses in `_apply_licence` (`backend/members/club_data_import_commit.py`) and accepts any `License.Status`. LTF member import (`backend/imports/views.py`) writes member license IDs, not `License` rows. Staff licenses are `issue_staff_license` (`backend/members/ltf_staff.py`). Payment activation is `apply_payment_and_activate` (`backend/licenses/services.py`) and `activate_eligible_paid_licenses` (`backend/licenses/tasks.py`).

Expiry is `expire_outdated_licenses` (`backend/licenses/history.py`), daily at 03:11. Paid pending licenses activate hourly (`CELERY_BEAT_SCHEDULE` in `backend/config/settings.py`). There is no job that restores a license, and no job that suspends after a defense deadline.

The card QR is `{FRONTEND_BASE_URL}/verify-license/{license.id}` (`_default_validation_url` in `backend/licenses/card_rendering.py`). That file is a protected path. There is no frontend route and no API for `/verify-license/`. `resolve_printable_license` picks an active license, otherwise the newest pending one. Print job create (`PrintJobCreateSerializer` in `backend/licenses/card_serializers.py`) does not refuse a revoked license by status. Card preview is `GET /api/members/{id}/license-card-preview/` (`backend/members/views.py`).

Roles are `User.Roles` and `DeskGrant.Desk`: `ltf_admin`, `ltf_finance`, `club_admin`, `coach`, `member` (`backend/accounts/models.py`). Access follows the desk on the request (`holds_desk` in `backend/accounts/desks.py`). Club committee membership already exists: `Committee` with `scope` `club` or `federation`, and `CommitteeMandate` with roles including `committee_member` (`backend/clubmgmt/models.py`). Club offices do not open a desk (`backend/accounts/offices.py`). Federation offices open desks through `OfficeDeskMap`. Seeded map: president → LTF Admin full, treasurer → LTF Finance full (`backend/accounts/migrations/0010_seed_office_map.py`). A Club Admin is `Club.admins` / `clubs_administered`. Bank books need a unique current office (`can_record_club_payments` in `backend/clubmgmt/access.py`). Case-document access in this spec uses any active club mandate, including `committee_member`.

A minor is under 18 (`is_underage_member` in `backend/members/age.py`). Guardians are `MemberContact` rows with relation `mother`, `father`, or `guardian`. Minor mail already uses `User.guardian_notice_email`. There is no parent login (`docs/specs/member-user-accounts.md`). Notices are `AdminNotice` (`backend/members/models.py`). The envelope is `AdminNoticeBell`. Member notices today are picture rejected and médico exam (`member_rejection_notices` in `backend/members/notices.py`).

Secrets use `EncryptedTextField` and `encrypt_bytes` / `decrypt_bytes` (`backend/licenses/fields.py`). Onboarding stores encrypted files the same way (`OnboardingSubmission._store_encrypted`). Versioned PDFs already exist as `ClubRulesVersion`. Federation settings live on the singleton `FederationProfile` (`load_federation_profile` in `backend/clubs/models.py`). System mail goes through `render_system_email` (`backend/accounts/email_layout.py`), stacked LB, EN, DE, FR.

`StatusBadge` (`frontend/src/components/ui/status-badge.tsx`) is a chip with a label. A hover or click note uses the existing `InfoHint` beside that chip (`docs/ui-design-rules.md` §4).

## Roles and confidentiality

Enforce this on the queryset and the API. Hiding a button is not the rule. A 404 is used when the caller must not learn that the case exists.

| Who | License status, Investigation badge, sanction dates | Case list | Case documents and defense | Open, decide, suspend, revoke, appeal, lift |
| --- | --- | --- | --- | --- |
| Disciplinary desk, full | Yes | Yes, except own case | Yes, except own case | Yes, except own case |
| LTF Admin, on day one and whenever no Disciplinary desk is granted | Yes | Yes, except own case | Yes, except own case | Yes, except own case |
| LTF Finance | Status, badge, and dates only | No | No | No |
| Club Admin of that club, no active club mandate | Status, badge, and dates only | No | No | No |
| Club Admin of that club, with an active club `CommitteeMandate` | Yes | Cases of members of that club, except own case | Yes, own club only | No |
| Subject, adult member desk | Own status, badge, and dates | Own case, after notice | Own notice, defense, and appeal | Submit defense and appeal only |
| Guardian of a minor subject | Child's status, badge, and dates | Child's case, after notice | Notice, defense, and appeal for that child | Submit defense and appeal only |
| Coach, other club | Status, badge, and dates. No case facts | No | No | No |
| Public QR | Valid or not valid, year, type name | No | No | No |

The Investigation badge and the note **Competing prohibited** are not case facts. Anyone who may already see the license may see that badge. The public QR page does not show the badge.

Conflict of interest: if the signed-in user's `Member` or linked `Person` is the subject, or in Phase 2/2 the complainant, every disciplinary queryset excludes that case, including for LTF Admin and the Disciplinary desk. The same person cannot download documents, extend a deadline, record a decision, review an appeal, or lift a sanction. Tests use a real `Authorization: Token` header.

Club committee membership is already modeled. Phase 1/2 does not add a new flag. A committee member who is not a Club Admin does not receive case documents. A staff member with no club has no club-committee visibility.

Add desk `disciplinary` on `DeskGrant.Desk`. **Decided default:** LTF Admins operate the desk on day one. Mapping a Disciplinary Committee office later uses `OfficeDeskMap` and does not require a data rewrite. `OfficeDeskMap` already keys by office string.

## Data model and Phase 2/2 readiness

New app `backend/disciplinary/`. Do not put case text on `License`.

**`DisciplinarySettings`** — singleton, loaded with `get_or_create`, never bare `create`. Fields:

- `defense_days`, default 14
- `revocation_ban_days`, default 90
- `appeal_days`, default 14 (**decided default**)
- optional current regulation version

**`DisciplinaryRegulationVersion`** — versioned PDF, same shape as `ClubRulesVersion`: `version`, `effective_on`, encrypted file, `sha256`, `is_current`. Empty until LTF uploads one.

**`DisciplinaryCase`**

| Field | Purpose |
| --- | --- |
| `kind` | `disciplinary` in Phase 1/2. `complaint` reserved for Phase 2/2 |
| `status` | `draft`, `notified`, `defense_open`, `defense_closed`, `decided`, `appeal_open`, `appeal_decided`, `closed`, `withdrawn` |
| `subject_member` | The member the case is about. Required |
| `subject_club` | Snapshot of the club at open. Empty for LTF staff with no club |
| `complainant_member`, `complainant_person`, `complainant_user` | Empty in Phase 1/2. Phase 2/2 fills one of them |
| `opened_by`, `opened_at` | Who opened it |
| `summary` | Encrypted facts shown in the notice |
| `proposed_sanction` | `none`, `suspension`, `revocation` |
| `suspend_immediately` | Provisional suspension from notice |
| `auto_suspend_after_defense` | Suspend after the defense deadline if still unresolved |
| `defense_days` | Copied from settings, then overridable |
| `defense_due_on` | Luxembourg date |
| `notified_at`, `defense_closed_at`, `decided_at` | |
| `decision` | `no_sanction`, `suspension`, `revocation` |
| `decision_reason` | Encrypted |
| `suspension_starts_on`, `suspension_ends_on` | Inclusive Luxembourg dates |
| `revocation_ban_until` | Last day a new license is blocked. Copied from `revocation_ban_days` at decision, then editable. Empty when the ban is open-ended |
| `revocation_ban_mode` | `fixed` or `open_ended`. Stored explicitly. A null `revocation_ban_until` is not the open-ended flag |
| `subject_ssn_key` | HMAC of the subject's social security number at open, or as soon as a number is saved. Empty when none is on file |
| `previous_ssn_keys` | Earlier HMAC keys kept after the member's number changes, so the old key still matches |
| `appeal_days`, `appeal_due_on` | Copied from settings, then overridable |
| `appeal_decision` | `upheld`, `varied`, `overturned` |
| `regulation_version` | The regulation row linked in the notice, if one exists |
| `license` | The license the sanction applies to, set at provisional suspension or at decision |

The two opening checkboxes are independent. Both off means LTF decides by hand after defense closes. Both on is allowed: immediate suspension, and the post-deadline job is then a no-op because a hold is already open.

**`DisciplinaryParty`** — `case`, `role` (`subject`, `guardian`, `complainant`, `reviewer`), `member` or `person` or `user`. Phase 2/2 complainants are parties, not a second case table.

**`DisciplinaryDocument`** — encrypted file, `kind` (`notice`, `evidence`, `defense`, `appeal`, `decision`, `regulation_snapshot`), `uploaded_by`, `sha256`. Stored with `encrypt_bytes`, same as onboarding PDFs. Not a public URL.

**`DisciplinaryDefense`** — one current submission per case: encrypted text, optional files, `submitted_by`, `submitted_at`, `on_behalf_of_minor`, `recorded_by_ltf` when LTF enters an emailed or paper defense.

**`DisciplinaryAppeal`** — one current appeal per case: encrypted text, optional files, `submitted_by`, `submitted_at`, `on_behalf_of_minor`, `recorded_by_ltf`.

**`LicenseHold`** — one row per sanction: `member`, `license`, `case`, `kind` (`provisional_suspension`, `suspension`, or `revocation`), `ssn_key`, `starts_on`, `ends_on` (the suspension end, or `revocation_ban_until`; empty for an open-ended ban), `lifted_at`, `lifted_by`, `lift_reason`. Ordering and QR read this plus `License.status`. History stays on `LicenseHistoryEvent`.

**`DisciplinaryCaseEvent`** — case history: `action`, `actor`, `reason`, `created_at`. Closing an open-ended ban writes `ban_closed`. The social security number is not stored.

Add `License.Status.SUSPENDED = "suspended"`. Keep `revoked` for both finance cancellation and disciplinary revocation. Distinguish them with `LicenseHold.kind` and history `reason` / `metadata.source = "disciplinary"`. Do not reuse finance cancellation to revoke for discipline: that path credits an invoice.

Extend `unique_active_license_per_member_group` so a `suspended` license still occupies the exclusivity group. Otherwise a club could order a second active license during the suspension.

Phase 2/2 adds a complaint create endpoint, complainant notices, and listing for the complainant. It does not add a second permission helper. Exclusion already keys off parties.

## Case lifecycle, defense, appeal, and early lift

1. A reviewer opens a draft: subject, facts, proposed sanction, and the two suspension checkboxes. The subject does not see a draft. The license shows no Investigation badge.
2. Send notice. Status `defense_open`. Deadline is today plus `defense_days` (federation default 14, per-case override). The notice names the facts, the proposed sanction, the deadline as `DD.MM.YYYY`, how to answer, and the regulation link if a current PDF exists. From this moment the license shows **Investigation**, with the note **Competing prohibited**.
3. If `suspend_immediately` is on, the license becomes `suspended` at notice. That is a provisional suspension. The Investigation badge stays while the case is open.
4. Adult: notice and defense on the member desk, and email to the member. Minor: notice, email, and defense go to the legal guardian. Recipients are `MemberContact` with relation `mother`, `father`, or `guardian` who have an email, plus `guardian_notice_email` when set. The child is not emailed. If no guardian email exists, the case stays `notified`, the screen says so, and LTF can record a paper defense. Same pattern as the competing-member notice.
5. Defense is text plus optional files, until the end of `defense_due_on` in Europe/Luxembourg. One replacement is allowed until the deadline. After the deadline, status `defense_closed`. No defense is a valid close. **Decided default:** if the guardian has no login, email notice plus LTF recording an emailed or paper defense on the case covers Phase 1/2.
6. If `auto_suspend_after_defense` is on, the case is still unresolved, and no hold is already open, the daily job sets the license to `suspended` on the day after `defense_due_on`. Unresolved means status `defense_closed` or `defense_open` with the deadline passed, and no decision yet.
7. Decision: no sanction, suspension with start and end, or revocation. Suspension sets `License.status` to `suspended` and writes `LicenseHold`. Revocation sets `revoked`. A fixed ban sets `revocation_ban_until` to the decision date plus `revocation_ban_days` (default 90), unless LTF edits that date on the case. An open-ended ban leaves `revocation_ban_until` empty and sets `revocation_ban_mode` to `open_ended`. Pending licenses of that member do not activate while a hold is open. The Investigation badge stays until the case is closed.
8. Appeal. After the decision notice, the subject or guardian may appeal until `appeal_due_on` (default 14 days, per-case override). Status `appeal_open`. The license stays suspended or revoked unless LTF lifts it. LTF reviews and records `upheld`, `varied`, or `overturned`. Overturning a suspension restores the license as in auto-reactivation. Overturning a revocation lifts the ban; the revoked row stays revoked, and a new license may be ordered. **Decided default:** if the guardian has no login, LTF may record an emailed or paper appeal the same way as a defense.
9. Close the case. The Investigation badge goes. Documents stay. A withdrawn draft writes nothing on the license. Withdrawing a notified case removes the badge and lifts a provisional hold that has not become a decision.

**Early lift.** LTF may end a provisional suspension, a suspension, or a dated revocation ban before its end date, at any time, including during appeal. The action requires a reason. It writes `LicenseHold.lifted_at`, `lifted_by`, and `lift_reason`, a `LicenseHistoryEvent`, a case-history row, and an audit log. Lifting a suspension restores the license as in auto-reactivation. Lifting a revocation ban allows a new order; the revoked row stays revoked. Early lift stays behind a secondary action on the confirmation screen (`docs/ui-design-rules.md`).

**Open-ended ban.** The draft and the revocation decision offer a ban that stays in force until LTF closes it. It blocks new licenses on every ordering and activation path, the same as a dated ban. Screens, notices, and emails say **until lifted by LTF** in the four languages, not a date. Daily jobs do not expire it. Closing it is an LTF Admin action that requires a written reason, recorded with actor and timestamp. Subject and club notices follow the existing lift flow. An appeal that overturns the revocation also lifts it. The public verify page still says only Valid or Not valid.

**Sanction attached to the person.** When the case is opened, the subject's `ssn_key` is stored on the case and on each hold. If no number is on file, the desk and the draft form warn LTF, and the key is attached as soon as a number is saved. If the number later changes, the case keeps the old key and the new one. Every block check (`member_hold_block`, the case fallback, activation, order validation, import, join, staff issue, payment, and LTF Admin edit) matches the member id or the SSN key, in any club. A second member record with the same key cannot receive a license. Join and import refuse that number. A transfer keeps the block. Subject exclusion, including the 404, applies to any login linked to a member with the same key. Another club sees only the existing status-only block reason. The plain number is not stored on the case, written to the audit log, or returned by the disciplinary API.

Notices: new `AdminNotice` kinds for the reviewer desk, the subject or guardian, and the club. Club Admin notices carry status, the Investigation badge, and dates only. Case text stays off the envelope for a regular Club Admin. Notices follow the active desk (`docs/ui-design-rules.md` §7).

## Investigation badge

Shown on the member license wherever that license is listed for a signed-in desk that may see the license: member licenses, club member page, LTF licenses, staff licenses.

| Case state | Badge |
| --- | --- |
| `draft` | Hidden |
| `notified`, `defense_open`, `defense_closed`, `decided`, `appeal_open`, `appeal_decided` | **Investigation** |
| `closed`, `withdrawn` | Hidden |

The chip uses `StatusBadge` with tone `warning`. The hover or click note is **Competing prohibited**, through `InfoHint`, including for a keyboard user. The note does not name the case, the facts, or the proposed sanction.

| Locale | Badge | Note |
| --- | --- | --- |
| en | Investigation | Competing prohibited |
| fr | Instruction | Compétition interdite |
| de | Untersuchung | Wettkampfteilnahme untersagt |
| lb | Enquête | Kompetitioun verbueden |

If the license is also `suspended` or `revoked`, the status chip stays Suspended or Revoked, and the Investigation badge sits beside it while the case is open. Competing is prohibited from notice, including while the stored license status is still `active`.

## License, card, QR, and ordering

Stored status: `suspended` and `revoked`. Public QR and card preview show **Valid** only when status is `active` and today is inside `start_date`…`end_date`. Suspended, revoked, pending, expired, and unknown ids show **Not valid**. An open investigation with an otherwise active license still shows **Valid** on the public page. The public page never shows Investigation, Competing prohibited, a case number, a reason, or sanction dates.

Print and PDF of a suspended or revoked license are refused. Card preview for the member may show the card image with a **Not valid** mark. Do not edit `backend/licenses/card_rendering.py` unless Faustino labels that pull request `faustino-ok`. The QR URL can stay. Phase 1/2 adds `/[locale]/verify-license/[id]` and a public read API that returns only valid / not valid, license year, and type name.

Block new licenses while a hold is open, in one helper called from:

- `validate_member_license_order` (single order, batch, eligibility)
- `LicenseViewSet` create and update
- `_apply_licence` in club data import
- `issue_staff_license`
- `apply_payment_and_activate` and `activate_eligible_paid_licenses` (do not activate a pending license under a hold)
- LTF Admin PATCH that would set `active` or `pending`

The refusal code is `license_hold_active`. The club message is that this member cannot receive a new license until a given date, or until LTF lifts the hold. An open-ended ban uses the second sentence. It does not include case facts.

**Decided default, pending orders.** A paid pending license stays pending and does not activate until the hold lifts. An unpaid order is not auto-cancelled. After the hold lifts, the existing payment and activation path can still complete.

**Auto-reactivation.** Daily job after expiry, Europe/Luxembourg. For each suspension whose `ends_on` is before today, or that was lifted: if `end_date` is today or later, set `active` and lift the hold if it is still open; if `end_date` is past, set `expired` and lift the hold. Write history. Idempotent. Revocation does not auto-restore the revoked row. After a fixed `revocation_ban_until`, or after LTF lifts the ban, ordering is allowed; the old row stays `revoked`. An open-ended ban is not lifted by this job.

**Staff licenses.** The same sanction, hold, Investigation badge, ordering block, and reactivation rules apply to an LTF staff license with no club. There is no club-committee document view.

**Credit notes.** A revoked license fee stays paid. Disciplinary revocation writes no credit note and does not open a finance cancellation. Finance cancellation stays as it is. A license already `revoked` by finance is not a disciplinary case.

## Regulation document

LTF Settings gets a Disciplinary tab: default defense days, default revocation ban days, default appeal days, and regulation versions (upload PDF, effective date, mark current). Notices, the defense view, and the appeal view link the current file when one exists. Until then, those screens omit the link. Store the version id on the case at notice time so a later upload does not rewrite an old notice.

## Notifications, UI, languages

Copy in `en`, `fr`, `de`, `lb`. Emails through `render_system_email`, stacked LB, EN, DE, FR. Screens: LTF Disciplinary list and case panel, including the two opening checkboxes, the club filter on **Open a draft** (all LTF clubs, searchable, default All clubs), the ban mode, appeal review, and early lift; member or guardian defense and appeal pages; club member license row showing Investigation, Suspended, or Revoked and dates, or **until lifted by LTF**; public verify page. Use `StatusBadge` and `InfoHint`. After a decision, the reviewer sees a confirmation and the next step. Early lift stays behind a secondary action.

## Decisions (30 Dec 2026)

Faustino decided these. The remaining minor items are decided defaults.

1. Phase 1/2 is disciplinary cases, temporary suspension, revocation, right of defense, appeal, and the public verify page. Phase 2/2 is complaints. The data model, permissions, and conflict-of-interest exclusion are designed in Phase 1/2.
2. LTF Admins operate the Disciplinary desk on day one. `OfficeDeskMap` can map a dedicated Disciplinary Committee later.
3. While suspended or revoked, the card and QR show not valid, without case details. New license orders are blocked on every ordering path. A temporary suspension returns the license to Active, or Expired if past its dates.
4. Default defense is 14 days, configurable by LTF, with a per-case override. For a minor, notices and defense go through the legal guardian.
5. Regular Club Admins see license status, the Investigation badge, and dates. Club Admins who hold an active club committee mandate see case documents for members of their own club. A subject is excluded from seeing or acting on that case, at queryset and API level.
6. No regulation document exists yet. LTF Settings holds a versioned PDF slot for later upload.
7. An open case shows **Investigation** and **Competing prohibited**. A draft shows neither.
8. Revocation ban defaults to 90 days, editable on the case. LTF can lift the ban at any time. LTF may instead choose an open-ended ban that stays until LTF closes it with a written reason.
9. On opening, LTF may suspend immediately, or automatically after the defense deadline, or neither.
10. Appeal is part of Phase 1/2. The license stays suspended or revoked during appeal unless LTF lifts it. Early lift of a suspension or a ban is allowed at any time, with a reason.
11. A revoked license fee stays paid. No automatic credit note.
12. Paid pending licenses stay pending until the hold lifts. Unpaid orders are not auto-cancelled.
13. Staff licenses with no club follow the same sanction rules. There is no club-committee visibility.
14. A guardian without a login is covered by email notice plus LTF recording an emailed or paper defense or appeal.
15. Appeal window default is 14 days, configurable, with a per-case override.
16. A sanction follows the person through the HMAC of the social security number. The plain number is not stored on the case.
17. The draft panel filters the member picker by club.

## Build order

Each build is its own pull request onto `develop`. None of them stacks. No lockfile and no package upgrade. Fake data only. No code until this spec is merged and the maintainer says go.

1. This spec. Documentation only.
2. Models, `DisciplinarySettings` (14 / 90 / 14), regulation slot, desk `disciplinary`, querysets, conflict exclusion. No license status change yet.
3. Case workflow, opening checkboxes, notices, guardian routing, encrypted documents, defense, Investigation badge, appeal submission and review, early lift.
4. `suspended` status, holds, provisional and post-deadline suspension, ordering blocks on every path listed above, print refusal, public verify page `/[locale]/verify-license/[id]`, auto-suspension job, auto-reactivation job.
5. Club Admin status versus committee-document split, four-language UI, smoke: login, notices, one disciplinary read, Investigation badge, public verify.

Phase 2/2, later: complaint filing, including athlete versus club member or LTF committee member.

Protected paths stay untouched. The public verify page does not edit `backend/licenses/card_rendering.py`. The QR URL already printed on the card is the page this spec adds.
