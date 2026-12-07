# Guard rails for coding agents

Status: as built on `develop`, 7 Dec 2026. The rails below are in the repository unless a gap is marked. They do not replace a review.

These rails are for this repository. Every example uses fake people. No real member, no real card, and no live Stripe event.

The default branch is `develop`. Required on `develop` and on `main`, with no bypass:

| Check | Where it is defined |
| --- | --- |
| Check and apply migrations | `.github/workflows/migration-guard.yml` |
| Backend - migrate/check/test | `.github/workflows/ci.yml` |
| Frontend - lint/build | `.github/workflows/ci.yml` |
| Protected paths | `.github/workflows/protected-paths.yml` |

`Chromium` is the job in `.github/workflows/smoke.yml` (`Smoke - Playwright`). It runs on pull requests that change `frontend/`, `backend/`, `smoke/`, or that workflow. It is not a required check. Whether to require it is still open. See Remaining work.

## 1. Every reported bug gets a regression test

Done. The rule is in `AGENTS.md`, section 5, Tests and CI:

- A reported bug is not fixed until a regression test, or a lint rule, fails on the old behaviour and passes on the new one.
- The test names the state, not the patch. "No social security number does not create a phone code" is a test. "The heading is wrapped in a condition" is not.
- If the bug is a forbidden edit, the regression is a lint rule or a snapshot, not a comment.
- A pull request that fixes a bug and does not add that test is not ready. The PR body names the test.
- Do not delete, skip, or loosen tests to make them pass (`AGENTS.md`, section 5).

What stays manual: whether the test actually describes the bug. A test that only checks a CSS class does not count.

## 2. Snapshots for outputs that must not change

Done. A snapshot is a checked-in expected value. Updating it is a deliberate commit.

### Licence card PDF

Done for text, page count, and page size. `backend/licenses/test_card_pdf_golden.py` renders one fake card (`EXAMPLE Ada`, `29 Nov 2026`) and keeps the extracted text, the page count, and the page size. `backend/licenses/test_card_date_lock.py` locks the card date to English `29 Nov 2026` and checks the renderer does not use the shared `29.11.2026` formatter.

A pixel hash of the whole PDF is not built. It stays optional. See Remaining work.

### Screen dates

Done. `backend/clubs/test_display_dates.py` `test_the_golden_screen_table` and `frontend/src/lib/date-display.test.ts` lock:

| Input | Screen |
| --- | --- |
| `2026-11-29` | `29.11.2026` |
| `2026-11-29T13:05:00Z` | `29.11.2026 14:05` |
| `2026-07-29T12:05:00Z` | `29.07.2026 14:05` |

Storage and machine files stay ISO. The formatters are `backend/clubs/display_dates.py` and `frontend/src/lib/date-display.ts`.

### Import parsers

Done. Display dates and import dates stay different. The goldens call the real functions:

| Parser | File | Test |
| --- | --- | --- |
| Member import (legacy) | `backend/imports/views.py` `parse_date` | `backend/imports/tests.py`. `03/14/2016` with `MM/DD/YYYY` is 14 March 2016 |
| Setup import | `backend/setup/dates.py` `parse_with_format` | `backend/setup/tests/test_setup.py`. `03/04/2010` with `DD/MM/YYYY` is 3 April 2010 |
| Setup wizard guess | `frontend/src/lib/import-date-format.ts` | `frontend/src/lib/import-date-format.test.ts`. The candidate list includes `MM/DD/YYYY`. Ambiguous values stay ambiguous |
| Club data import | `backend/members/club_data_import.py` `_parse_date` | `backend/members/test_club_data_import.py`. `01/02/2026` is stored as 1 February 2026 and keeps `ambiguous_date` |
| Bank lines | `backend/licenses/bank_recon.py` `parse_date` | `backend/licenses/test_bank_date_golden.py` `test_the_golden_bank_date_table` |

### Stripe webhook signature

Done. `backend/licenses/test_stripe_adapter.py` `test_signature_check_uses_stripe_construct_event` calls `stripe.Webhook.construct_event` and fails if `construct_event_without_verification` runs. `test_the_signature_call_stays_construct_event` reads the adapter source, asserts the call is `Webhook.construct_event`, asserts `construct_event_without_verification` does not appear under `backend/licenses`, and asserts the webhook view calls `stripe_adapter.construct_webhook_event` instead of constructing an event itself.

## 3. Protected paths

Built. The check name is `Protected paths`. It is required on `develop` and on `main`. There is no bypass.

The workflow is `.github/workflows/protected-paths.yml`. The decision is `.github/scripts/protected-paths.js`, tested by `.github/scripts/protected-paths.test.js`.

- The trigger is `pull_request_target` on `develop`, `main`, and `next-major`, including `labeled` and `unlabeled`.
- The job checks out `github.event.pull_request.base.sha` only. It does not check out the pull request head.
- Permissions are read-only: `contents`, `pull-requests`, and `issues`.
- It passes only when the GitHub user `Faustino-CIMA` added the label `faustino-ok` and that label is still present. Another account adding the same label does not pass. Removing the label fails the check again (`decision` in `.github/scripts/protected-paths.js`).
- The protected list includes the workflow, the script, the test, and `.github/CODEOWNERS`, plus the product files below.
- GitHub runs this workflow from the default branch's copy, which is `develop`. A pull request cannot swap the script that judges it.
- A repository Actions policy allows `pull_request_target` only for this workflow. GitHub blocks that trigger on public repositories by default.

Protected paths, from `PROTECTED` in `.github/scripts/protected-paths.js`:

- `backend/licenses/card_rendering.py`
- `backend/licenses/stripe_adapter.py`
- `backend/clubs/display_dates.py`
- `frontend/src/lib/date-display.ts`
- `backend/imports/views.py`
- `backend/setup/dates.py`
- `frontend/src/lib/import-date-format.ts`
- `.github/workflows/protected-paths.yml`
- `.github/scripts/protected-paths.js`
- `.github/scripts/protected-paths.test.js`
- `.github/CODEOWNERS`

Not on the list, on purpose: `AGENTS.md`, `backend/licenses/views.py`, `backend/members/club_data_import.py`, and `backend/licenses/bank_recon.py`. The date parsers in the last two files are locked by the goldens in section 2. The Stripe boundary is the adapter and `test_stripe_adapter.py`, not all of `views.py`.

`.github/CODEOWNERS` names `@Faustino-CIMA` for the whole tree and again for each protected path. It is informational. A review requirement is not turned on.

Known gap: coding agents act under Faustino's GitHub OAuth, so they could technically add `faustino-ok`. The planned fix is a separate bot identity plus one required review. That is not built. See Remaining work.

## 4. Playwright smoke in CI

Done as a non-required check. Job name `Chromium` in `.github/workflows/smoke.yml`. Chromium only. It runs on pull requests to `develop`, `main`, and `next-major` when `frontend/`, `backend/`, `smoke/`, or that workflow changes. A docs-only pull request skips it. It does not run inside the backend job.

The suite is `smoke/smoke.spec.ts`. It uses a fake club and a club-admin test account. The second factor is a fixed TOTP secret in CI (`smoke/totp.mjs`), not a personal phone. Flows that are in the file include sign-in onto the club desk, the three card-check states, member-data and statement PDF downloads, **Download my data**, and a tiny import that is checked, saved, and undone. It does not compare the licence card PDF.

What stays manual: Brave on an iPhone, a printed licence card, a real camera reading a card, and any flow that needs a person looking at alignment.

## 5. Card check as a state machine

Done for the refusals. `backend/members/verification.py` `create_challenge` raises `verified` when the member is already verified and `missing_number` when no number is stored, and it does not insert a `VerificationChallenge` in those cases. `backend/members/test_verification.py` `test_no_number_and_a_verified_member_do_not_get_a_code` locks the 400 with no number and the 409 while verified. The same file locks an empty unlock reason (400), a coach who cannot create a code (403), and a rejected card image (400).

The desktop and phone screens follow those states. `qr_fallback` is drawn in `frontend/src/components/members/desktop-card-handoff.tsx`. A unit test that names that state is not in the suite. See Remaining work.

Invariants that the verification tests lock:

- A missing number does not create a code.
- A verified member does not get a new code until unlock succeeds.
- After unlock, `verified` is false and `verified_at` is null.

What stays manual: whether the words on the button are the ones Faustino asked for, in all four languages.

## 6. Root cause, not a bandaid

Done. The rule is in `AGENTS.md`, section 5:

- Fix the state that is wrong, not the symptom in front of it. If a heading shows in a state where it does not belong, the page is rendering the wrong state. Hiding that heading in one browser is not a fix.
- Do not add a second formatter, a second date parser, or a second Stripe signature check to avoid the shared one. Extend the shared one, or leave it alone.
- Do not pin a transitive package, or skip a check, just to make a red suite green.
- A UI change that the API does not enforce is not done. The server must refuse the illegal action. The button is not the rule.

The card-check refusals are in `create_challenge` and the unlock path in `backend/members/verification.py`, not only in a button.

## Remaining work

- An `AGENTS.md` rule that agents never add `faustino-ok` and never merge. `AGENTS.md` section 4 already says agents never merge their own pull requests. It does not yet name the label.
- A separate bot identity, plus one required review, so an agent on Faustino's GitHub OAuth cannot add `faustino-ok`.
- A decision on making `Chromium` a required check.
- An optional pixel hash of the licence-card PDF.
- An optional unit test for the `qr_fallback` state.

## What stays manual

- Brave on an iPhone, including the camera and the QR scan from a real phone.
- Looking at a printed licence card.
- Live Stripe, live email, and a real bank file.
- Adding `faustino-ok`. That stays a person, until the bot-identity gap above is closed.
- Merging. Agents do not merge.
- Judging alignment, theme tokens, and whether a label is the right words.
