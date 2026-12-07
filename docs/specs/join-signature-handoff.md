# Phone signature hand-off

Status: spec only. No app code until this spec is merged and the maintainer says go. Nothing in this pull request changes the app, the database, or a dependency.

This sits on the adult join wizard from pull request 308 (`/{locale}/join/{token}`). The signature pad is on the club-rules step of that wizard. Drawing it with a mouse is awkward. The person can sign on a phone or a tablet, then carry on at the computer. The pad on the computer stays, and still counts.

The child and guardian path is not built in this work. When it is built, it reuses this hand-off for the guardian's one signature, and the phone shows only the guardian's first name.

Examples are fake. Example Dojang and Lea Keller are not real. `1893120105732` is the existing checksum fixture, not a person.

The parent spec is [Club member onboarding](club-onboarding.md). This does not change the stored application, the encryption of a filed signature, the consents, or the rate limits that already exist. It adds one short-lived way to draw the same signature somewhere else.

## In plain words

Lea is at a laptop, on the rules step, and has ticked the club rules. Beside the pad she sees a QR code and a short link she can copy. She points her phone at the code.

The phone opens a small page. It shows Example Dojang, the first name Lea, the rules sentence she is signing, and a large pad. She draws with a finger and taps Done. The phone then says she can go back to the computer. It does not show her date of birth, address, health answers, or social security number.

The laptop has been waiting. When the drawing arrives it replaces the empty pad with a preview. She can send the application as she would after drawing on the laptop, or tap Re-sign, or cancel the code. The last drawing wins. A later stroke on the laptop replaces the phone drawing, and a phone drawing that arrives later replaces the laptop stroke. The phone does not ask her to type her name. That line stays on the laptop.

On a phone, the join wizard does not show a QR code. The person signs on that phone.

The code lasts about 10 minutes, works once, and dies if she cancels it or asks for a new one. It is not the club join link, and it is not the email code.

## What the person sees

### On a computer

The QR block is shown only when all of these are true:

- the primary pointer is a fine pointer (a mouse), and
- the browser reports hover, and
- the viewport is at least 768px wide.

A phone fails that test, including an iPhone 12 Pro Max in Brave at about 430px, and at 320px and 375px. A tablet does not show the QR either, including an iPad in landscape. The person signs on that screen. A touch laptop with no mouse does not show the QR.

The block sits beside the existing pad on the rules step. It does not add a wizard step. The pad, Clear signature, and the typed name stay on the computer. The phone does not ask for the typed name.

The block contains:

- a heading
- one sentence: sign here, or on your phone
- the QR picture
- a read-only link and a Copy button (icon plus the word Copy)
- the time it stops working, in Luxembourg time (`29.11.2026 14:05`)

While the phone has not finished, the computer shows a waiting sentence. It is not an error and it is not red.

When the drawing arrives, the pad area shows the picture. Two buttons: Re-sign, and Cancel QR. Re-sign clears the picture and starts a new code. The previous code stops working. Cancel QR stops the code and returns to the empty pad. A drawing already made on the computer is kept when Cancel QR is used. Re-sign clears every drawing, including one made on the computer. A stroke on the pad after the phone drawing replaces it. A phone drawing that arrives after a pad stroke replaces that stroke. The drawing held last is the one that is sent.

Next on this step still requires a signature, the same check as today. A phone drawing satisfies it. The rest of the wizard is unchanged. The review step and the send request still upload `signature.png` the way they do now.

Leaving the rules step does not cancel an open code. Coming back shows the same code if it is still valid. Leaving the join page entirely cancels an open code. A React redraw must not cancel it. The card-check hand-off learned that a redraw must not revoke a code the phone is already using.

Refreshing the join page drops the drawing, because the form is only in memory. The person asks for a new code. Nothing is written to `localStorage` or `sessionStorage`.

### On the phone

Route: `/{locale}/join/sign/{handoff}` where `{handoff}` is the hand-off token, not the club join token.

The page shows, and only shows:

- the club name
- the applicant's first name
- the rules sentence the server built: `Règlement d'ordre intérieur du {club}, version {version}`
- the same canvas pad as the wizard
- Clear, and Done (each is an icon plus a label)
- after Done: "You can go back to your computer."

No email, last name, date of birth, address, phones, health questions, summary, social security number, photo, or médico file. No typed-name field. No wizard steps. No language switcher that would navigate into the club join form. A small language switcher on this page is allowed if it stays on this same token.

Done is refused when the canvas is empty. The message is the existing "Draw your signature before sending." It is the only red text, and it uses `text-destructive`.

The page is built for an iPhone in Brave first: full-width pad, sticky Done, no horizontal scroll, at 320px, 375px, and about 430px. It must also be usable on a desktop if someone opens the link there.

`prefers-reduced-motion` turns off any motion on the waiting line and on this page. There is no confetti here.

### Copy

New strings in `en`, `fr`, `de`, and `lb`. French uses "adhésion", never "license".

| Key | English |
| --- | --- |
| `signHereOrPhone` | Sign in the box, or scan the code and sign on your phone. |
| `signQrTitle` | Sign on your phone |
| `signCopyLink` | Copy the signing link |
| `signLinkCopied` | Link copied. |
| `signWaiting` | Waiting for the signature from your phone. |
| `signStillTrying` | Still trying to reach the club. |
| `signArrived` | Signature received. |
| `signResign` | Re-sign |
| `signCancelQr` | Cancel QR |
| `signPhoneLead` | Draw your signature for {club}. |
| `signPhoneDone` | Done |
| `signPhoneReturn` | You can go back to your computer. |
| `handoff_expired` | This signing link has expired. Ask for a new one on the computer. |
| `handoff_used` | This signing link was already used. |
| `handoff_cancelled` | This signing link was cancelled. |
| `handoff_invalid` | This signing link does not work. |
| `handoff_unavailable` | Signing on a phone is not available right now. You can still sign in the box. |

French for the return line: "Vous pouvez retourner à l'ordinateur." The welcome and the rules sentence stay the ones the wizard already uses. The rules sentence is not a new translation key. It is the existing `rulesAccept` text without the "I accept" lead, or that full sentence if cutting it would drift from what the computer shows. The computer and the phone must show the same rules words.

## Security and privacy

The hand-off token is a new secret. It is not the club join token and not the email-proof token.

- 32 bytes from `secrets.token_urlsafe`, the same shape as the email proof.
- Only the SHA-256 is stored. The raw token is returned once, inside the QR URL.
- Single use. The phone's Done spends it.
- Lifetime about 10 minutes, the same window as the email code (`CODE_MINUTES`).
- Bound to one email proof and one club. The proof is the in-progress session from "Confirm code". A hand-off whose proof is expired, already used to file an application, or for another club is refused.
- A new QR for that proof revokes every older open hand-off for that proof.
- Cancel QR revokes the open one.
- After the computer has taken the picture, the server deletes the file. A second poll does not return the picture.

The phone URL is `/{locale}/join/sign/{handoff}`. It must not contain the club join token, the email, the proof, or any answer. The QR picture is that URL and nothing else. Logs, the audit row, and error text must not contain the raw token, the first name, or the image. A rejected request logs the error code only (`handoff_expired`, and the others below).

The phone response is club name, first name, rules sentence, expiry, and status. The create call from the computer may send the first name and the proof. It must not send the last name, date of birth, address, health, summary, or social security number. The server builds the rules sentence from the club's current rules version. It does not trust a sentence sent by the browser. If the club has no current rules version, create is refused with the existing `rules_missing`, and the QR is not shown.

The first name is stored encrypted with `FERNET_KEYS`, through `encrypt_bytes` in `licenses/fields.py`. The same key list. No second crypto library. If `FERNET_KEYS` is empty, create is refused with the existing encryption failure. The pad on the same computer still works, because that drawing never touches this hand-off.

### The application is not saved yet

Today the adult wizard keeps the whole form in React state. `OnboardingSubmission` is created only when Send succeeds. This hand-off must not create that row, and must not put a half-filled application in the club queue.

What is stored, for at most 10 minutes, is a hand-off row:

- club
- the email proof it belongs to
- token hash
- encrypted first name
- rules version id
- status: open, used, cancelled, expired
- the signature file, only after Done, encrypted the same way as a filed signature
- created, expires, used, and delivered times

The picture uses the same helper as `OnboardingSubmission.store_signature`: `encrypt_bytes` from `licenses/fields.py`, a private file under `club-onboarding/private/handoff/{uuid}/signature.png`, not a public URL. The 2 MB cap and the ink check in `_required_signature` / `_has_ink` apply. An empty canvas is `signature_missing`. A file that is too big is `file_too_large`.

When the computer receives the picture it holds the blob in memory and sends it on the existing submit as `signature`. The filed application then stores it again with `store_signature`, unchanged. The hand-off file is already deleted at delivery, so there are not two long-lived copies.

If the person never sends the application, the hand-off and its file are deleted at expiry. They are not kept for the 30-day submission wait. Cleanup runs on the next create, on poll when the row is past `expires_at`, and from the nightly onboarding purge so a row nobody polls still disappears. The job stays safe to run twice.

No `localStorage`. No `sessionStorage`. Refreshing either page forgets the drawing.

### GDPR

The first name and the drawn image are personal data of someone who is asking to join. The legal basis is the same as the rest of the fiche: steps prior to a membership contract. The image is a simple electronic signature, as section 4 of the parent spec already says. It is not a biometric template. Do not extract features, do not compare two drawings, and do not keep a vector of the strokes.

Article 9 does not apply to this page. Health answers never leave the computer.

Purpose is limited to carrying one drawing back to the same application. Retention is minutes, then deletion, unless the person sends the application and the drawing becomes the signature on that submission. That copy then follows the parent spec (encrypted, deleted on rejection, deleted with an untouched submission after the purge window).

The phone page loads no third-party script, font, or image. Set `Referrer-Policy` to `no-referrer` on it so the token is not leaked if a link is followed.

## How the two screens talk

Use short polling. Do not add Server-Sent Events or a websocket.

The card-check hand-off already polls every 3 seconds (`desktop-card-handoff.tsx`). Coolify's proxy is built for ordinary requests. A long-lived stream needs timeouts, buffering, and sticky routing that this app does not have, and it would be a new runtime. Polling needs none of that.

The computer asks every 2 seconds while the code is open. After 60 seconds of waiting it asks every 5 seconds. It stops at expiry, cancel, or delivery. Each answer is a few words of JSON: `waiting`, `ready`, `expired`, `cancelled`, or `delivered`.

A dropped request is not red. The computer keeps the waiting sentence and tries again. After three failures in a row it adds "Still trying to reach the club." and keeps trying until the code expires. Red is only for a real refusal: expired, used, cancelled, invalid, empty drawing, file too large, or too many requests.

## QR code, and packages

No new package.

The browser already depends on `qrcode` (`^1.5.4`) and `@types/qrcode`. The card-check hand-off draws the SVG with `handoffQrMarkup` in `frontend/src/lib/handoff-qr.ts` (error correction M, quiet zone, crisp edges, at most 200 CSS pixels). The join wizard uses that same function. The picture is an image with an accessible name (`signQrTitle`), not a bare decoration.

The API does not return a PNG. The computer builds the picture from the URL it already has.

Python already has `qrcode==8.2`, used for the club join-link download and the shop sticker. This feature does not need it. A later request for a server-rendered PNG could use that existing package. That is not this work, and it is not a new dependency.

There is nothing for Faustino to approve before implementation, because nothing is added. A pull request that adds a package is out of bounds unless he asks for it in its own pull request.

## Data and endpoints

One new model, `JoinSignatureHandoff`, in `clubmgmt`, plus one migration. It is not `Member`, `Family`, `Person`, `User`, or `OnboardingSubmission`.

Suggested columns:

| Column | Notes |
| --- | --- |
| `club` | Foreign key. Deleted with the club. |
| `proof` | Foreign key to `JoinEmailProof`. The in-progress session. |
| `storage_key` | UUID, used only in the private file path. |
| `token_hash` | SHA-256, unique. |
| `first_name` | Encrypted text. First name only. |
| `rules_version` | The current version id at create time. |
| `status` | `open`, `used`, `cancelled`, `expired`. |
| `signature_file` | Private file, encrypted bytes, empty until Done. |
| `expires_at` | Create time plus about 10 minutes. |
| `used_at`, `delivered_at`, `cancelled_at` | Null until that event. |

Indexes: `token_hash`, and `(proof, status)`.

Endpoints, all `AllowAny`. The token or the proof is the capability. They live next to the public join views, not on the logged-in address API.

1. `POST /api/club-management/onboarding/public/<join_token>/signature-handoff/`

   Body: `proof`, `first_name`. The computer calls this when the rules step shows the QR block.

   Checks: join token resolves with the same helper as the adult submit (a used-but-unexpired invite still works while the form is open). The proof matches that club, is unexpired, and is not yet used to file. The first name is non-empty after trim. The club has a current rules version. `FERNET_KEYS` is set.

   Effect: revoke other `open` rows for this proof, insert one row, return the raw token once, `expires_at`, and nothing else.

2. `GET /api/club-management/onboarding/signature-handoff/<handoff_token>/`

   The phone page. Returns club name, decrypted first name, the rules sentence, `expires_at`, and status. No other fields. Unknown, wrong club, and a hash miss are all `handoff_invalid` (404). Do not hint which part failed.

3. `POST` that same phone URL, multipart, field `signature`.

   Spends an `open`, unexpired row. Runs `_required_signature`. Stores the encrypted file, sets `used`. A second POST is `handoff_used`.

4. `GET /api/club-management/onboarding/public/<join_token>/signature-handoff/<handoff_token>/?proof=`

   The computer poll. The proof must be the one on the row. A mismatch is `handoff_invalid` (the "wrong session" case). The phone, which does not have the proof, cannot read the picture back.

   `open` and in time: `{ "status": "waiting" }`.

   `used` and not yet delivered: `{ "status": "ready", "signature": "<base64 png>" }`, then set `delivered_at` and delete the file before returning. The next poll is `{ "status": "delivered" }` with no image.

   Past `expires_at` while still `open`: mark `expired`, delete any file, return `handoff_expired`.

5. `DELETE` the poll URL, with the proof.

   Cancel QR. Marks `cancelled` and deletes any file. Idempotent if it is already cancelled.

Rate limits use the cache bucket in `onboarding_code.py`, with their own keys, per hour:

| Action | Key | Cap | Error |
| --- | --- | --- | --- |
| Create | IP, and the proof hash | 20 per IP, 8 per proof | `rate_submit` |
| Phone read | IP, and the token hash | 60 per IP, 30 per token | `rate_link` |
| Phone Done | IP, and the token hash | 10 per IP, 5 per token | `rate_submit` |
| Poll | IP, and the token hash | 400 per IP, 400 per token | `rate_link` |
| Cancel | IP, and the proof hash | 20 per IP, 10 per proof | `rate_submit` |

The poll cap fits one tab at 2 seconds, then 5 seconds, for 10 minutes (about 200 requests), with headroom for one retry storm. It must not reuse the adult-submit cap of 10, or the computer would lock itself out. These caps are the ones to build, including 400 polls an hour per token.

Creating a hand-off does not spend the email proof. Filing the application still spends it, once, as today.

## Errors

| Situation | Code | Who sees it |
| --- | --- | --- |
| Token unknown, or proof does not own it | `handoff_invalid` | Phone, or the computer |
| Past 10 minutes | `handoff_expired` | Phone, and the computer leaves the waiting state |
| Done already called | `handoff_used` | A second phone submit |
| Cancelled, or replaced by a new QR | `handoff_cancelled` | The phone, if it was still open |
| Empty drawing | `signature_missing` | The phone, in red. The computer does not advance |
| Over 2 MB | `file_too_large` | The phone |
| Too many calls | `rate_submit` or `rate_link` | Whichever side was capped |
| No encryption key, or no rules version | existing `fernet` / `rules_missing` | The computer. The QR block hides and the pad remains |
| Offline, or the poll failed | no new error code | Waiting sentence, then "Still trying to reach the club." Not red |

The computer never shows another applicant's drawing. Delivery requires the proof that created the row.

## Accessibility

- The QR has a name, and the link next to it is a real control. The code is not the only way to open the phone page.
- Copy, Re-sign, Cancel QR, Clear, and Done are icon plus label.
- The waiting line and "Signature received." are `aria-live="polite"`.
- The pad stays a canvas with the existing pointer events. Done is a large target on the phone.
- Do not use colour alone. Red is `text-destructive` and only for the errors above.
- Focus moves to the preview when the drawing arrives, and to the return sentence after Done.
- Reduced motion: no pulsing dot.

## Tests

Fake data only. Lea Keller, first name Lea, Example Dojang, a 1-pixel PNG that `_has_ink` accepts, and the fixture number only if a test must file the full application. Do not log the token.

Backend:

- Create returns a token once. The database row holds the hash, not the token. The first name is not plaintext.
- The phone GET returns the club name, "Lea", and the rules sentence, and does not return an address, a date of birth, a health answer, or a social security number.
- Done stores bytes that `decrypt_bytes` turns back into the PNG. A blank image is `signature_missing`.
- A second Done is `handoff_used`. A poll without the matching proof is `handoff_invalid`. The poll that receives the image is the last one that contains it.
- A new create revokes the previous open row. Cancel deletes the file. A row past `expires_at` becomes `expired` and loses the file.
- Empty `FERNET_KEYS` refuses create and writes nothing.
- The rate-limit tests patch the caps down, the way the address tests do, and use a distinct forwarded IP.
- Filing the application afterwards still uses `store_signature` on `OnboardingSubmission`. The hand-off file is already gone. No `Member` is created.

Frontend:

- A fine pointer and a wide viewport render the QR from `handoffQrMarkup` and do not call a new library. A coarse pointer, a tablet-width touch viewport, and a 430px viewport render the pad and no QR.
- Waiting, then a ready poll, shows the preview and lets Next proceed. A later pad stroke replaces that preview. Re-sign clears it and blocks Next again.
- The phone page renders club, first name, rules sentence, and refuses Done when the canvas is empty. It does not render a typed-name field.
- `prefers-reduced-motion` does not start a motion class.
- `Storage.prototype.setItem` is not called with the drawing or the token.

The Playwright smoke that stops on a missing signature keeps using the on-screen pad. It does not have to scan a QR. CI cannot open a second device.

Manual check, named in the pull request that ships the UI, before release:

1. On a laptop, open the join link, reach the rules step, and confirm the QR sits beside the pad.
2. Scan it with an iPhone in Brave. Confirm the page shows the club, the first name, and the rules sentence, and nothing else.
3. Sign, tap Done, and confirm the laptop shows the preview without a refresh.
4. Repeat at 320px and 375px on the phone page: no sideways scroll, Done stays reachable.
5. Confirm a phone-width join wizard shows no QR.

## Small pull requests

Each one branches from the latest `develop`, targets `develop`, and is not stacked. Tests land with the behaviour. No package and no lockfile change in any of them.

1. Model, migration, the five endpoints, rate limits, and the backend tests. No page.
2. The phone page, `/{locale}/join/sign/{handoff}`, with the four languages.
3. The QR, the waiting state, the preview, Re-sign, and Cancel QR on the rules step. The existing submit starts sending the phone drawing. Frontend tests, including the coarse-pointer and reduced-motion cases.
4. Only if the smoke or a manual note needs a sentence. Do not add a smoke that signs in or that changes the shared viewport.

## Decisions (1 Dec 2026)

Faustino decided:

1. The hand-off lasts about 10 minutes.
2. When the child and guardian path is built, it reuses this hand-off for the guardian's one signature. The phone shows only the guardian's first name. That path is not part of this work.
3. The typed name stays on the computer. The phone does not ask for it.
4. The rate-limit caps in the table above are the ones to build, including 400 polls an hour per token.
5. A tablet does not show a QR. The person signs on that screen.
6. The last drawing wins. A later drawing on the pad or from the phone replaces the one already held.
