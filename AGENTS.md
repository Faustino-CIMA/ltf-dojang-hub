# LTF Dojang Hub: rules for coding agents

These rules are mandatory for every change to this repo. If a rule blocks you, stop and ask; never work around it.

## 1. Dependencies and builds (lesson from the 12 Nov 2026 login outage, and the 26 Nov 2026 card-reader regression)
- Pin every runtime dependency to an exact version (`==`) in the backend requirements, and commit the frontend lockfile. No `>=`, `~=`, or unpinned names.
- Prefer a lock file with hashes (pip-tools `pip-compile --generate-hashes`), and install from it in the Docker image. Two builds of the same commit must install identical versions.
- Do not update, upgrade, or swap a Python package, an npm package, a WASM or OCR asset, a Docker base image, the Node or Python runtime, or a lockfile on your own. Do not put a library bump inside a feature or a bug-fix PR. When an upgrade is needed, for a security fix or a feature that cannot ship without it, propose it first: the reason, the breaking changes, and the risk. Wait for the maintainer's explicit go-ahead.
- An approved upgrade is its own small PR off the latest `develop`. One library per PR. A tightly coupled pair that must move together, such as torch and torchvision, is still one PR, and nothing else rides along. Read the library's changelog and list the breaking changes in plain words in the PR body.
- A pin held below the latest stable stays there. Write the reason next to the pin or in this file. Do not bump it unless the maintainer explicitly asks, and the original failure is shown to be fixed. `tesseract.js` and `tesseract.js-core` stay on 5.1.1. Version 7.0.0 shipped relaxed-SIMD WebAssembly cores, and the phone card check stopped reading cards on iOS and WebKit.
- Before any approved version choice, follow section 11. Check the live registries and whether the packages work together on our Python and Node. Do not trust a remembered version.
- Anything security- or auth-related (django-allauth, DRF, Django, Stripe, cryptography, MFA libs) gets an upgrade PR that also includes tests exercising the real login path.
- A green build, lint, or mocked unit test does not prove an upgrade is safe. Follow the real-path checks in section 11.
- At a library boundary (OCR, PDF, Stripe, email, auth), a runtime or startup failure must reach the user as its own clear message. Do not fold it into a generic message.
- CI must fail if the requirements and the lock file disagree, and should run `pip check`.
- Never rely on private or undocumented library internals. When you must call library APIs whose return shape can change, wrap them in one small adapter module with its own tests, so there's a single place to fix.

## 2. Authentication and security
- Never weaken authentication, permissions, desk (X-Desk) checks, MFA, CSRF, or Stripe webhook signature checks. Permission checks must follow the desk on the request.
- Any change touching auth, sessions, tokens, or permissions must include tests that go through the real request path (real `Authorization: Token <session key>` header, real middleware). `force_login` alone is not enough, since it skips the authenticator.
- Keep a smoke test suite covering: login, MFA confirm, `/api/auth/me/`, one list endpoint per desk, and logout. It must pass before any merge.
- Never log, print, or return secrets: passwords, session keys, tokens, API keys, Stripe secrets. Commands written for the maintainer must not print secrets either.
- No real member data (especially minors) in the repo, PRs, tests, fixtures, or screenshots. Use fake data only.

## 3. Observability
- Production must keep a `LOGGING` config that sends `django.request` errors and unhandled exceptions to stdout/stderr (so they show in Coolify), without secrets or personal data.
- Unexpected errors are logged with a traceback, never swallowed silently.
- Add a lightweight health endpoint check that includes an authenticated request in the post-deploy check.

## 4. Safety of changes
- Nothing that works today may break, and users must see the same behaviour unless the change is the explicit goal. Performance must not regress (watch for N+1 queries; use `select_related`/`prefetch_related`).
- One piece of work per PR, on a fresh branch off the latest `develop`, targeting `develop`. Follow section 10 for the merge workflow.
- Features: write a spec first, no code until the maintainer approves. Fixes and small asks go straight to a PR.
- Never merge your own PRs. Never force-push, reset, rebase published branches, or move `develop` or `main` backwards. To resolve conflicts, merge `develop` into your branch.
- Never change the live Coolify app or deploy. The maintainer deploys.
- Migrations: schema and data migrations are separate files. Migrations must be reversible where possible and safe on a live database (no long locks on big tables).
- Commands for the Coolify web terminal must be a single line (no heredocs).

## 5. Tests and CI
- A reported bug is not fixed until a regression test, or a lint rule, fails on the old behaviour and passes on the new one.
- The test names the state, not the patch. "No social security number does not create a phone code" is a test. "The heading is wrapped in a condition" is not.
- If the bug is a forbidden edit (a file that must not change, a call that must stay), the regression is a lint rule or a snapshot, not a comment.
- A pull request that fixes a bug and does not add that test is not ready. The PR body names the test.
- Don't delete, skip, or loosen tests to make them pass. Do not pin a transitive package, or skip a check, just to make a red suite green. Say why a lockfile change is required.
- Run the full backend and frontend (Jest) suites, lint, and type checks before opening a PR. Report the test counts in the PR body.
- Always test in Docker (`docker compose up -d --build`) before reporting a change done.
- Test against the exact pinned dependency versions that production installs.
- Fix the state that is wrong, not the symptom in front of it. If a heading shows in a state where it does not belong, the page is rendering the wrong state. Hiding that heading in one browser is not a fix.
- Do not add a second formatter, a second date parser, or a second Stripe signature check to avoid the shared one. Extend the shared one, or leave it alone.
- A UI change that the API does not enforce is not done. The server must refuse the illegal action. The button is not the rule.
- A change that alters a visible flow, a label, or a default state checks `smoke/` before the push. Update any matching Playwright assertion in that same commit.

## 6. Code quality
- Keep functions small and named for what they do. Prefer clear code over clever code.
- Handle errors explicitly at boundaries (external APIs, libraries, user input). Validate input on the backend even when the frontend validates it too.
- No dead code, commented-out blocks, or stray debug prints in PRs.
- Type hints in new Python code; strict TypeScript, no `any` without a reason in a comment.
- A user-visible change adds one fragment, `changelog.d/<topic>.md`, instead of editing `CHANGELOG.md`. Headings are the ones already used in the changelog (`Added`, `Changed`, `Fixed`, `Security`, `Technical`, `Documentation`, `User-facing`). The maintainer runs `python scripts/changelog_fragments.py compile` at release. See `changelog.d/README.md`.
- Update README.md after every significant change.

## 7. Reusable code
- Before writing anything new, search the codebase for an existing component, hook, util, serializer, service, or permission helper that already does it (or nearly does), and use or extend it.
- Never copy-paste logic between pages or desks (for example LTF and club versions of the same list). Extract it into a shared module and use it from both places.
- Abstract on the second or third real use, not on speculation. A shared piece must have a clear, single purpose and a name that says what it does.
- Shared UI lives in the shared component library (side panels, three-dots menus, info badges, billing-style cards, sortable tables, selection logic) and follows the UI rules below. Pages compose these pieces instead of rebuilding them.
- Business rules (pricing, minimum and maximum caps, license numbering, desk permissions) live in one backend service per rule, never duplicated in views, serializers, Celery tasks, or the frontend.
- Wrap third-party libraries (allauth, Stripe, Resend, WeasyPrint) in a small adapter module, so the rest of the code never depends on their exact API shape.
- When you extend a shared piece, keep existing callers working unchanged and add tests for both the old and the new use.
- In the PR body, say what you reused and what you made shared.

## 8. UI/UX (exceptional UI/UX is mandatory)
- Read `docs/ui-design-rules.md` before any UI or frontend pull request. It is mandatory. It holds the layout, copy, badge, button, notice, and verification rules, including the decisions of 11 December 2026.
- The measurements behind the size and spacing rules stay in `docs/ui-sizing-audit.md` and `docs/ui-spacing-consistency.md`.
- Check desktop and mobile, every state, and every role that sees the screen, with fake data, before the pull request is handed off.
- After a person finishes an action (verify, approve, lock, or submit), the screen ends on a clear confirmation with the primary next step. A rare reversal (unlock, undo, or revoke) stays behind a secondary button or a closed disclosure. It is not an open form on that confirmation.
- A reminder of any kind belongs under Notices, the envelope inbox, and on its own feature screen where that screen already exists, such as Billing. Do not put a reminder panel or banner on an unrelated list or overview, including Members and the club overview.
- Notices follow the active desk. Club Admin sees only the active club. LTF Admin sees photo reviews, and medico reminders for competing athletes, and never a club fee reminder. LTF Finance sees the finance attention items. A desk or club switch refetches Notices.
- Read `docs/email-and-invoice-rules.md` before any pull request that changes a generated email, the mail web view, an LTF license invoice PDF, or a club member invoice PDF. It is mandatory. It holds the approved email layout, billing tables, invoice PDF pagination, and the deferred credit-note redesign.

## 9. PR description checklist
- What changed and why, in plain words.
- What existing code you reused, and anything you made shared.
- Risks, and what you checked so nothing existing breaks.
- Dependency changes (with versions and changelog notes), migrations, new settings or env vars. For an upgrade, include the section 11 table.
- Test counts (backend, Jest) and any manual check steps. For a bug fix, name the regression test or lint rule.

## 10. PR and merge workflow
- Keep at most one or two pull requests open at a time. Cut the next branch only after the previous pull request has merged.
- Always branch from the latest `develop`. The pull request base is always `develop`. Never stack a pull request on another pull request.
- Keep each pull request to one small topic.
- Before reporting a pull request ready: merge the latest `develop` into the branch (a merge commit, not a rebase), rerun the tests, and confirm GitHub shows the pull request mergeable and clean.
- Right before merge, check shared files against `develop`: locale JSON files (`en`, `fr`, `de`, `lb`) and migration files. If two pull requests both add migrations, the later one renumbers or regenerates its migration after the first has merged, so the numbers and dependencies do not clash. Schema and data migrations stay in separate files.
- Do not edit `CHANGELOG.md` on a feature pull request. Add one fragment under `changelog.d/` so pull requests do not conflict on that file. The `Changelog fragments` check fails a direct edit. The maintainer adds the `changelog-release` label only on the release pull request that commits the compiled changelog.
- Never force-push. Never reset a published branch. Never move `develop` or `main` backwards.
- Do not merge your own pull requests. The maintainer merges. CI on the pull request must be green first.

## 11. Upgrades
An upgrade starts only after the maintainer has said yes, as in section 1. The checks below are how you choose the version inside that approved pull request. They are not a reason to open one.

Before choosing the version, read the live package lists. A remembered version is not evidence.

- PyPI: `https://pypi.org/pypi/<name>/json`. The candidate is the latest non-yanked release, with its upload date, `requires_python`, and the wheel filenames.
- npm: `npm view <name> version`, `time`, and `dist-tags`. The stable version is the `latest` tag. Ignore `dev`, `next`, and `beta` unless the maintainer asked for one.
- Docker Hub tag API for base images (`python`, `node`, `postgres`, `redis`), including the tag's last update.
- Node: `https://nodejs.org/dist/index.json`. Prefer the newest entry whose `lts` field is set. An alpha, or a non-LTS current line, is not the default.
- Python: `https://www.python.org/api/v2/downloads/release/?is_published=true&pre_release=false`. The latest stable is the release with `is_latest` true and `pre_release` false.

Then check those versions against each other, including the Python version and the Node version we run:

- A wheel exists for our Python ABI (`cp313` today), and for a newer Python if one is current. CPU-only torch and torchvision come from the CPU index, not a wheel that bundles CUDA.
- `requires_python` and the published Python classifiers. A classifier that stops at an older Python is a reason to hold, even when a pure-Python package would still install.
- npm `peerDependencies` and `engines` for Node.
- The framework's own matrix (Django's Python classifiers, the torch and torchvision pair, a browser library's Node range).

In the pull request, show a table: our version, the latest stable version, that version's release date, and whether we are behind. For every version kept below the latest stable, write one reason. Do not move a held-back version unless the maintainer explicitly asks and the original failure is shown to be fixed. One library, or one tightly coupled group, per pull request, as in section 1.

A green build, lint, or mocked unit test is not enough. In the same pull request:

- List every user-facing feature that depends on the library.
- Run real end-to-end tests of those features. Where the runtime behaviour changed, call the real library. Backend libraries go through the real request and auth path. Frontend libraries run in a real browser.
- For a browser, camera, WASM, PDF, or media library, check the target platforms: iOS Safari and Brave on iPhone (WebKit), and desktop Chromium. Watch for WebAssembly features such as Relaxed SIMD, worker and blob limits, canvas memory limits, and a change in a cached model or asset format.
- When CI cannot run the real path (camera capture, reading a real ID card, physical printing), put a short step-by-step manual check in the pull request body, and say the pull request needs that check before release.
- Say how to revert cleanly. If an asset format changed, say how to clear the client or worker cache.
- At a boundary library (OCR, PDF, Stripe, email, auth), show that a runtime or startup failure has its own clear message.

## 12. Shared helpers (do not re-implement)

Use the helper that already owns the rule. Do not copy it, and do not hand-write a second list or a second layout beside it.

- System emails go through `render_system_email` in `backend/accounts/email_layout.py`. Callers do not build their own templates, and they do not call `brand_context` or `remember_email` to assemble a message. An outgoing message stacks the full translated body in the order LB, EN, DE, FR, with Luxembourgish as the subject and the first section. Each section starts with `<a name="lb" id="lb"></a>` (and the same for `en`, `de`, and `fr`). The language bar in each section is `LB · EN · DE · FR`: the section's own language is bold text, and the other three are `#lb`, `#en`, `#de`, and `#fr` jump links. Every section includes the real button, link, and code. Do not redact those inside the sent message. The plain-text part uses the same order. Do not pass `publish=False` except from the mail web view, which shows one language for a link already in an inbox. A stored replay template must be one of the email templates in `backend/clubs/document_copy.py`, or the caller passes four `sections`, so no language falls back to English. The mail page decodes `params.token` once before encoding it for `/api/mail/`. Layout, logos, and billing tables for those messages are in `docs/email-and-invoice-rules.md`.
- Next.js must not 308 a trailing slash off `/api/...` while Django 301s it back on. `skipTrailingSlashRedirect` is on, and `rewriteApiRequest` in `frontend/src/lib/public-api-route.ts` sends API paths to Django with the trailing slash Django's routes use. A path whose last segment is a file (a dot in the name, such as `setup-links.csv`) stays without a slash. Page paths still drop a trailing slash in `frontend/middleware.ts`.
- Email images are HTTPS PNG or JPEG, or no image. Do not put a `data:` URI or an SVG in an email `<img>`. An uploaded SVG logo falls back to `frontend/public/brand/ltf-logo-transparent.png` or the club initials. The sent message and the `/mail/{token}` web view use the same HTTPS `src`, not `cid:`.
- LTF license invoices and club member invoices keep the approved PDF layout in `docs/email-and-invoice-rules.md`. Rendering still goes through `render_invoice_pdf` and the WeasyPrint adapter.
- Language codes come from `document_language`, `resolve_document_language`, and `DOCUMENT_LANGUAGES` in `backend/clubs/document_copy.py`. Do not write an `en` / `fr` / `de` / `lb` list, do not split a locale string, do not pick a language with `locale if locale in TABLE else "en"`, and do not read `communication_language` outside the field files `backend/config/email_hygiene.py` already allows. Store a member's language with `clean_language` in `backend/members/member_language.py`. Callers do not use `email_copy`; outgoing mail goes through `render_system_email`.
- Scheduled and paid-pending license status comes from `backend/licenses/display_status.py`.
- Desk overview attention rows take their severities and labels from `frontend/src/lib/overview-attention.ts`. Each desk still builds its own rows from its own data. The row layout is in `docs/ui-design-rules.md` (Notices). Do not repeat that layout here.
- A new `eslint-disable`, `noqa`, or `type: ignore` needs a one-line reason. A comment that only restates the code does not. Do not copy a helper into a second file.
- When a repeated shortcut shows up, add a check that fails and names the helper to use. `config.test_code_hygiene` does this, including `EmailHelperHygieneTests` and `backend/config/email_hygiene.py`. The frontend i18n parity check (`npm run check:i18n`) already runs in CI.
- A singleton or a seeded unique row is loaded with `get_or_create` or `update_or_create`, or with the helper that already owns it. Do not call bare `.objects.create(...)` on `FederationProfile` (the row with `id=1`; use `load_federation_profile` in `backend/clubs/models.py`) or on a unique seeded row such as `nationalteam.Season` for a year that migrations or fixtures already insert. A read-only helper must not insert a `FederationProfile` row. `federation_features` in `backend/clubs/features.py` only reads.
- A save that changes settings, feature flags, module toggles, or permissions which control navigation, tabs, routes, or action buttons must update or invalidate the shared client store in the same turn. Feature flags go through `saveFederationFeatures` and `saveClubFeatures` in `frontend/src/lib/feature-flags.ts`, and screens read them with `useFederationFeatures` and `useClubFeatures`. Do not keep a second copy that only loads on mount. The menu, the tabs, and the buttons must change without a manual reload.
