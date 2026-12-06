**LTF Dojang Hub — Master Summary (November 2026)**
Last updated: 2026-11-03

Current state:
- Displayed version: **0.13.1**, recorded on `develop` on 2026-11-03. Day-to-day work happens on `develop`. `main` receives a release when that release is merged there. The live app deploys `develop`. Merging 0.13.1 to `main` and creating the git tag are separate from the release notes. 0.13.1 updates the user manual only. The version string in the app is the only application change.
- The last published GitHub release tag is **v0.13.0** (2026-11-03). Version 0.12.0 was recorded in the app and in CHANGELOG on 2026-10-02 and was not tagged.
- 0.13.0 adds first-run setup and account setup, club federation / RCS / venues, Luxembourg addresses from the official register, one invoice address, the national team desk, LTF staff licenses, club teams, height and weight, equipment sizes, module fees, committee handover, the black-and-red theme and its light counterpart, side panels, list menus, the header club switcher, and logo preview. Invoice emails show the same total as the PDF. After card checkout the button returns to the desk the user left. The same version also includes training venues on the timetable, license validity, module bundles and renewals, more than one desk with a second factor for staff, the license Expires column, member logins with an Account badge, ops downloads of first-login and reset links, the rear camera for member photos, and French and German in the language menu. Emails and PDFs stay in English and Luxembourgish. Pull requests #64 through #98 are in `CHANGELOG.md` **0.13.0** and `docs/releases/v0.13.0.md`. The manuals in `docs/user-manual/` describe 0.13.0, with the 0.13.1 screenshot and language-menu pass (2026-11-03). See `README.md` and `docs/user-manual/README.md`.

Earlier versions:
- v0.12.0 (2026-10-02, not tagged), from `feature/club-multiple-billings`: several membership billings a year, the license fee on a chosen billing, Billing as the only invoice desk, family rebates that stay for later members, publication consent, and Spouse as a contact. Coach pay, calendar audiences, the Calendar link, reminders, the name LTF Dojang Hub, license-year printing from the members list, print-job delete, and the list popovers were written up after that heading and are included in CHANGELOG 0.13.0.
- Version: v0.11.0 was `main` at `fdb286e`, merged from `feature/module-club-management` on 2026-10-01 — club training, promotion, shop, fees, Qualité+ subsidies, and the LTF license invoice letterhead (2026-09-27). Club member invoices, family bill recipients, sidebar groups, and the club website are in that history and are recorded under 0.12.0.
- Version: v0.10.0 on `feature/module-event-calendar` — Event engine, federation/club/member calendars, additive product codes (2026-09-11)
- Version: v0.9.0 on `feature/module-entitlements` — product codes, install entitlements, per-club assignment, Preview prove-out (2026-09-06)
- Version: v0.8.0 on `feature/ui-refresh-and-designer` — ops console, Club Admin rubber-band assignment (2026-09-04)
- Version: v0.7.0 on `feature/ui-refresh-and-designer` — club fees/billing, member tabs, finance UX (2026-09-03)
- Version: v0.6.4 on `feature/ui-refresh-and-designer` — club movement history, club-tourist flag, order-item member names (2026-08-28)
- Version: v0.6.3 on `feature/ui-refresh-and-designer` — member import helper dates, license issued_at, card photo fallback (2026-08-28)
- Version: v0.6.2 on `feature/ui-refresh-and-designer` — member license-card preview, capitalized license roles (2026-08-27)
- Version: v0.6.1 on `feature/ui-refresh-and-designer` — member transfers, login notice, first-password username (2026-08-25)
- Version: v0.6.0 on `feature/ui-refresh-and-designer` — club admin assignment, club email, flattened lists (2026-08-25)
- Version: v0.5.0 on `feature/ui-refresh-and-designer` — finance books, LTF ID prefix/digits, pending licenses, What's new (2026-08-20)
- Version: v0.4.0 on `feature/ui-refresh-and-designer` — visual refresh + designer workspace (2026-08-17)
- Version: v0.3.8 (annotated tag v0.3.8 created and pushed)
- Version: v0.3.9 on improvements-clean — Member Import Step 3 UX improvement merged
- Printer Profiles feature fully merged and live (v0.3.6)
- Docker infrastructure cleanup and stable stack released
- Visual refresh (2026-08-14): sidebar app shell, softer radius scale, brand-cyan KPIs, restyled login/home; HeroUI removed. Recorded in CHANGELOG. The 2026-10 restyle is black-and-red with a light counterpart (CHANGELOG 0.13.0).
- Sticky top bar implemented
- Navigation tabs stabilized (no more swapping on club dashboard)
- Club Members page fully cleaned up (RadioGroup filters with total counts, improved Members/Actions Selects, row status confirmation modals, pagination 50/150/300/All)

Working branch: `develop`. The live app deploys `develop`.
Status: 0.13.1 is recorded on `develop` (2026-11-03). The last published GitHub release tag is v0.13.0.
Status: `feature/module-club-management` merged into main on 2026-10-01. That branch tip stayed `6cdeb13` and does not contain `fdb286e` or 0.12.0.
Status: All visual, navigation and Club Members page improvements merged and verified locally
Status: Member Import Step 3 UX improvement merged on improvements-clean (v0.3.9)
Status: Member Detail View UX overhaul merged (commit 7d986ab, 2026-05-29); single scroll view, simplified Licenses/Grades tables with pagination, inline grade form, pencil edit actions — Club and LTF member detail pages
Status: Hybrid responsive design-token refinements merged: `--control-height`, `--table-row-height`, `--control-padding-x`, `--checkbox-border`; shared Button/Input/Select/Modal and Club Members page use those tokens

Current Stack
- Package versions are in `backend/requirements.txt` (locked in `backend/requirements.lock`) and `frontend/package.json` (locked in `frontend/package-lock.json`).
- Runtime: Python 3.13 (`python:3.13-slim`) and Node 26 (`node:26-alpine`).
- Database: PostgreSQL 18 (`postgres:18-alpine`). Cache / queue: Redis 8 (`redis:8-alpine`).
- Containers: Docker + Coolify (`app.ltkdf.org`).

Rules we follow:
- Always work on dedicated feature branches for new work
- Always test in Docker (`docker compose up -d --build`)
- Agents must update CHANGELOG.md and README.md after every significant change
- PROJECT_CONTEXT.md is the single source of truth
- AGENTS.md holds the mandatory engineering rules and wins on any conflict with this file.

## Major Features & Status (from transcripts)
- Multi-role system (LTF Admin, LTF Finance (strict), Club Admin, Coach, Member) — completed
- Member license-role taxonomy expanded (Volunteer, Staff, Media, Fan) across backend/frontend/import contracts with compatibility normalization — completed
- License roles stored capitalized (`Athlete`, `Coach`, …); import still accepts mixed CSV casing — completed (v0.6.2)
- Published Standard 3C card preview on Club and LTF member Current licenses (member-scoped preview API, display-fit sharp scaling) — completed (v0.6.2)
- Member import treats SimplyCompete `Membership End Date` as an unmapped helper column (skip / Active / Inactive by year, not stored) — completed (v0.6.3)
- License `issued_at` set when status becomes ACTIVE, with backfill for existing active licenses — completed (v0.6.3)
- Card preview uses faded club logo as photo fallback; no dashed empty-photo placeholder; iPhone text-size-adjust — completed (v0.6.3)
- Club movement history stays with the member; LTF monitors tourists (flag only) and club incoming/outgoing traffic — completed (v0.6.4)
- Order/invoice line items include member names from the license so transferred members remain visible — completed (v0.6.4)
- Club fee catalog and billing (one-off and recurring); club-fee invoices never activate licenses — completed (v0.7.0)
- Club Active/Inactive and communication language (en/lb) — completed (v0.7.0)
- Member detail tabs (Overview, Current license, History, Grades, Club movements) — completed (v0.7.0)
- Side-sliding action notices; LTF Finance All clubs after login; audit-log detail page; quiet default buttons vs a primary button. Primary actions use the black-and-red theme (`--primary` is LTF red in `frontend/src/themes/ltf_theme.css`) — completed (v0.7.0)
- Superuser ops console (`is_superuser`, `/{locale}/dashboard/ops`): sessions, health, failed logins/lockouts, alerts, users, query catalog, EN|LB translation editor, jobs, ops audit — completed (v0.8.0)
- Club Admins can add/remove other admins for their clubs (rubber-band, home-club only; header club filter hidden on that page) — completed (v0.8.0)
- Backend/worker/beat share image `ltf-license-manager-backend` so Celery stays in sync after backend rebuilds — completed (v0.8.0)
- Modular entitlements: signed product codes on ops, install entitlement + per-club assignment, API 403 and hidden nav, Preview coming-soon prove-out. Redeem is additive. Never call a software entitlement a “license.” — completed (v0.9.0; additive redeem in v0.10.0). A server with no `MODULE_CODE_*` keys creates one Ed25519 keypair in the database (`ensure_module_keys` on startup, or the first Ops → Modules load) and a superuser can mint `LTF1.…` codes there. The install id is not a product code. `MODULE_CODE_PUBLIC_KEY` alone keeps minting off for an outside issuer. The private key is not printed; a database backup is the key backup.
- Event calendar: one Event engine; federation calendar when entitled; club calendar when assigned; members see public dates; Public/Internal/Private spelled out; today is a filled date circle — completed (v0.10.0)
- Event calendar audiences (CHANGELOG 0.13.0): A club date can stay inside the club. Private is that club’s admins. Internal is that club’s admins and coaches. Public stays with that club’s members and with LTF Admin. All clubs and the LTF shows the date on the LTF calendar and on every assigned club calendar, with the kind and the club name. A Club presidents meeting is an LTF event for the ticked clubs. Only LTF Admins and the current president of each ticked club can see it, and that president needs a login. Migrations `events.0002_event_audiences` and `events.0003_event_attention`. The Calendar link counts events in the next two months and shows new until each of those events is opened. A club admin sets a reminder, then snoozes it for a day or dismisses it.
- The application name is LTF Dojang Hub (CHANGELOG 0.13.0). The front page, sign-in, welcome back, and the club, federation, and member overviews describe the desk: members, licenses, training, billing, the shop, and the shared calendar.
- License cards (CHANGELOG 0.13.0): a club print started from the members list uses that member’s current license, so the license year is printed. An active license is used when the member has one. Printing a chosen row from the licenses list still prints that license. The club print-jobs table can delete a draft, succeeded, failed, or cancelled job and its PDF. A queued or running job has to be cancelled first. `DELETE /api/print-jobs/{id}/`.
- List menus (CHANGELOG 0.13.0): Members and Actions, Clubs and Actions, and Licenses and Actions open as popovers. The label uses the normal field text color. The trash button on the club print-jobs table and on the LTF clubs and licenses lists matches the outline trash button on the members list.
- Club management: training timetable and rolls, belt promotion, coach pay periods, in-club shop, membership fees and family rebates, Qualité+ subsidy lists, and the federation license-invoice letterhead — completed (v0.11.0). The invoice footer Order column reads Order, Placed, Delivered, and Status. The Invoice column stays Invoice, Issued, Paid, and Status. On Club fees, Edit corrects a fee’s name and current amount on that card (the latest price row). Delete removes the fee and returns assigned members to the club default. Issued invoices stay unchanged. A later price still uses Save new amount.
- Coach pay (CHANGELOG 0.13.0): On Training → Coach pay, a club admin sets an hourly rate or one amount per held class. Each coach on a held class gets that class in full. The period shows hours, units, training pay, tournament coaching, fuel, hotel, and the total. A tournament, fuel, or hotel row uses its date. An empty coaching fee uses the coach's rate. Enter 0 when only fuel or the hotel is paid. Coaches see hours and units. Only a club admin sees and edits the amounts. Migration `clubmgmt.0023_coach_pay`.
- Club billing (v0.12.0): a year can have several billings, and each one charges the membership amount again. The license fee is added once on the billing chosen for that year; until another is chosen it stays on the first billing. Family rebates do not reduce it. A member pays it unless Pays the license fee is cleared. A member who joins after that billing has started pays it on the next bill. Billing is the only invoice desk. A row opens the household invoice page. A total of 0,00 is issued and marked paid. A family rebate can stay for every following member. Family cards start collapsed and do not issue the invoice.
- Club member invoices use the club letterhead (footer logos: World Taekwondo, European Taekwondo Union, Luxembourg Taekwondo Federation). Federation license invoices are unchanged. A zero family rebate is omitted. The Total column euro has 2 mm on the right. A family is one invoice; the recipient is a member or a parent/guardian, and an all-minor family with nobody chosen cannot be issued. Billing shows an invoice number only beside that invoice’s stored total. Club settings stores a website printed under the club email. Sidebar links are grouped by module and the desktop sidebar can collapse to icons. Primary buttons use the black-and-red theme tokens (`--primary` is LTF red in `frontend/src/themes/ltf_theme.css`). Entry fields are white and placeholders are light grey. Publication consent is on the club record and on Club settings for active members: a column header ticks one channel for every active member, and the PDF can list members by consent. Adding a contact includes Spouse. These notes are in CHANGELOG 0.12.0.
- Full Finance Module (Order, OrderItem, Invoice, Payment with card details, Stripe Checkout + webhooks + manual record payment, audit logs) — completed
- License & Grade History tracking with django-simple-history — completed
- Profile Picture system (upload, crop/framing for 8:10 print, @imgly/background-removal-js) — completed
- UX improvements across dashboards (clickable rows, detail pages, Qty instead of Member, date+time, club names) — completed
- Celery Beat/Worker with staggered safe defaults (120s Stripe reconcile, etc.) — completed
- Coolify (`app.ltkdf.org`) multi-container deployment (Traefik routing fixed, staticfiles permissions fixed, healthchecks) — completed
- Checkout success/cancel pages with locale middleware — completed
- Consent logic adjusted (removed unnecessary club-admin consent block for payments)
- Payconiq backend supports both `mock` and production-ready `aggregator` mode with stable API contracts — completed
- Final documentation polish: root README publication pass, screenshot package, and frontend README alignment — completed
- License Card Step 3 backend render engine: deterministic preview-data + card/sheet PDF APIs with guides and merge resolution — completed
- License Card Step 5 backend print execution pipeline: async execute/retry/cancel lifecycle, PDF artifact persistence, secure download endpoint, and audit/status history — completed
- License Card Step 7 backend hardening: print history endpoint, list filters, guarded transition audits, Celery queue/time limits, cooperative cancellation checks, and artifact prune command — completed
- License Card Step 8 final closure (v2): full UAT matrix pass (dual-side + simulation + quick print/history), runtime queue/schema verification, docs/runbook alignment, and rollout/rollback checklists — completed
- License Card v2 Bug Fix & Polish (post-v0.2.0): P0 fixes (gradient save crash, per-corner radius, asset file-picker reliability), SVG sanitization hardening, deep review phases (designer + render/print), targeted remediation sprint, and Step 7 full regression gate PASS on `ea4ab58` — completed
- License Card v0.3.2 final docs/rollout pass: README/frontend docs refresh, rollout/rollback checklist finalization, and release tag `v0.3.2` creation/push — completed
- Card v2.1 (v0.3.3) closure: LP798 geometry precision lock, multi-image asset reliability (including active-by-default uploads), simulation font/refresh parity stabilization, role merge fields + locked date format coverage, and full Step 6 regression gate PASS — completed
- Card v2.1 Recovery Step 4 (v0.3.4): final recovery gate rerun PASS (`23/23`), release-readiness docs refresh (README/context/rollout checklist), and release tag `v0.3.4` prepared — completed
- Card v2.1 Consolidated Final Fix (post-recovery): strict `style.image_asset_id` guardrail, active-only image asset selection UX, simulation PDF-point scaling alignment, iframe refresh stability improvements, and fresh before/after evidence + backend/frontend test reruns — completed
- Card v2.1 Final Targeted SVG Fix: canonical SVG data-URI sanitization/normalization in render pipeline, strict SVG asset embedding for preview/PDF, simulation iframe refresh keying, and inspector image-source debug telemetry — completed
- Card v2.1 Final Targeted SVG Fix (real uploaded logos): widened SVG sanitizer baseline allowlist (clip/mask/filter/logo attributes), deterministic SVG data-URI embedding for preview/PDF HTML, simulation iframe keying from full srcDoc payload, explicit real-world SVG regression coverage, and refreshed before/after + PDF evidence artifacts — completed
- Printer Margin Profiles v2.1.2 closure (v0.3.5): owner-scoped printer-profile model/API integration (`created_by` ownership), quick-print/profile selection flow, final PDF x/y offset application for preview/print execution, and Step 5 full regression/stability gate PASS (`25/25`) on `9c03414` — completed
- Printer Profile Step 1–2 (feature/general-improvements): PrinterProfile ownership + owner-scoped CRUD/selection (backend), render offset in final PDF only (backend). Step 3: Club Admin quick-print printer profile selection (members, licenses, quick-print page) + LTF Admin CRUD at /dashboard/ltf/printer-profiles — completed. Step 3 (Club Admin access): "Printer Profiles" nav link in Club Admin layout (role=club_admin only) + /dashboard/club/printer-profiles page (CRUD, same as LTF) — completed
- Printer Profile Step 4 (feature/general-improvements): Full regression (licenses.test_cards 99/99), lint/build pass, Docker services healthy; end-to-end verification of Club Admin selection, LTF Admin CRUD, and PDF offset — completed. Step 4 re-run (2026-03-18): licenses.test_cards 99/99 OK, npm lint/build OK, docker compose up -d --build + ps all healthy.
- Printer Profile Step 5 (feature/general-improvements): Coolify (`app.ltkdf.org`) deploy + smoke tests passed; merged to `main`, tag `v0.3.6` created and pushed (2026-03-19).
- **Release v0.3.6 (2026-03-19):** Merged `feature/general-improvements` to `main` (fast-forward). Printer profiles (user-owned, Club Admin nav + `/dashboard/club/printer-profiles`, LTF Admin CRUD, quick-print selection, PDF offset in final output) + photo fixes live on `main`. Tag `v0.3.6` created and pushed.
- **v0.3.9 HeroUI (2026-03-28), historical, removed:** HeroUI v3.0.1 was integrated then, with a custom `ltf_theme.css`. It is not in `frontend/package.json`. The sticky top bar, stable tab navigation, and Club Members page overhaul from that pass remain (RadioGroup filters with total counts, improved Members/Actions Selects, row status confirmation modals, pagination 50/150/300/All).
- **Member Import Step 3 UX improvement (v0.3.9)**: Orange "Review" status for invalid/non-matching license roles, inline dropdowns to fix primary_license_role and secondary_license_role, empty secondary_license_role is valid, same-role validation with clear error message, role change confirmation dialogue — completed
- **Member Detail View UX overhaul (feature/member-detail-view-redo, 2026-05-29, commit 7d986ab):** Removed Overview/History tabs in favor of a single scroll view; pencil-icon edit button; simplified Licenses table (Year | License type | Status | Issued, deduplicated to one row per year prioritizing Active then most recent) and Grades table (Date | Grade | Issued by); pagination (5 rows/page, Previous/Next) on both tables; inline grade add/edit form that swaps in place of the table (no modal); single-select checkboxes in the rightmost Grades column with a header "edit selected" pencil action; backend `created_by` support added to GradePromotionHistory (migration 0012) plus legacy grade-promotion column cleanup (migration 0013); applied to both Club (editable) and LTF (read-only) member detail pages — completed
- **Hybrid responsive design-token system (2026-05-29):** Shared Button, Input, Select, and Modal components and the Club Members page use the sizing tokens in `frontend/src/themes/ltf_theme.css`. The live values are `--control-height: 32px`, `--table-row-height: 36px`, and `--control-padding-x: 10px`. That file has no `@media (pointer: coarse)` override. Shared Button/Input/Select/Modal components and the Club Members page use those tokens; dedicated `--checkbox-border` token (74% lightness light / 48% dark) for visible 16px checkboxes; compact StatusBadge padding; editable member status switched to a Button styled as a status badge (22% tint) while read-only uses StatusBadge — completed

## Key Decisions
- Club Admin payments do NOT require extra consent prompt
- Batch orders create ONE Order + ONE Invoice (grouped)
- Stripe uses invoice_number as reference (not order_number)
- Club-to-member invoices use the club letterhead. Federation license invoices stay on the federation letterhead.
- A family invoice is one club order. The printed recipient may be a guardian. The ledger member stays a family member. The printed name and address are copied onto the invoice when it is issued.
- All history is immutable and audited
- Docker backend, worker, and beat use the built image on Coolify (`app.ltkdf.org`) deploys. Frontend message catalogs are copied to `/app/i18n_frontend`. Local live mounts belong in gitignored `docker-compose.override.yml`.
- Controls and table rows use the tokens in `frontend/src/themes/ltf_theme.css`: `--control-height` is 32px, `--table-row-height` is 36px, and `--control-padding-x` is 10px. There is no `@media (pointer: coarse)` override.

## Current Open / Next Priorities (update after every milestone)
- 0.13.1 is recorded on `develop` (2026-11-03). Merging that release to `main` and creating the tag are separate from the release notes. The last published GitHub release tag is v0.13.0.
- The manuals in `docs/user-manual/` are the 0.13.0 edition, updated on 2026-11-03 with recaptured screenshots and the language menu. The PDFs were rebuilt in four languages.
- Post-rollout observation on production/Coolify (`app.ltkdf.org`) (print queue, printer-profile offset correctness)
- Gather real Payconiq sandbox credentials and run first live sandbox verification
- Any remaining Coolify (`app.ltkdf.org`) stability tweaks
Member Detail View and the responsive-token refinements are merged. They are no longer waiting on `feature/member-detail-view-redo`.

Coding & Memory Rules (always follow)
- Always work on dedicated feature branches for new work
- Always test in Docker (`docker compose up -d --build`)
- Agents must update CHANGELOG.md and README.md after every significant change
- PROJECT_CONTEXT.md is the single source of truth
- AGENTS.md holds the mandatory engineering rules and wins on any conflict with this file.
- Read this file FIRST in every session

Ready for your next request. Paste this block into any new Grok chat to continue with full context.