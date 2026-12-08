# Invoice cancellation, refunds, and member removal

Status: spec only. No app code until this spec is merged and the maintainer says go. Nothing in this pull request changes the app, the database, or a dependency.

Examples are fake. Example Dojang, Lea Keller, and Max Keller are not real people. The only social security number in the examples is `1893120105732`.

## In plain words

A family joins Example Dojang. Approval writes one club invoice, the way child approval does today: one membership line per person who joined, addressed to the guardian. A month later the family leaves. The invoice is still open, or it is already paid, and the club wants it revoked or the money returned. After the books are straight, the club wants the people removed, including a contact who existed only for them.

Three gaps:

- An issued invoice cannot be revoked. A credit note exists, and it only reduces an unpaid invoice. A paid invoice cannot be credited, and there is no refund to record. A full credit on an unpaid federation invoice marks that invoice paid and activates the licence. That is the wrong outcome for a family that is leaving.
- Deleting a member who has an invoice fails, and the message says the member has related licences. The invoices are what stop the delete. An active licence is removed with the member today. Faustino decided on 8 Dec 2026 that an active licence blocks deletion as well.
- The contact person, their phone, email, and address, and an empty family stay behind. Health notes and the member's photos go away only because those rows hang off the member. The médico file and the join photo stay on the application. The signed enrolment PDF stays, and so does any login.

## What the code does today

Money lives in `backend/licenses/models.py`.

| Model | What it stores | Link to the member |
| --- | --- | --- |
| `Order` | `order_number` (`ORD-` plus 12 hex characters), ledger `federation` or `club`, status `draft`, `pending`, `paid`, `cancelled`, `refunded` | `member` is `PROTECT`, and it may be empty |
| `Invoice` | `invoice_number` (`INV-` plus 12 hex characters), status `draft`, `issued`, `paid`, `void`, totals, `bill_to_name`, `bill_to_email`, `bill_to_address` | `member` is `PROTECT`, and it may be empty. `order` is `PROTECT` |
| `CreditNote` | `credit_number` (`CN-` plus 12 hex characters), `amount` (at least 0.01), `reason` (max 255), `created_by` | through the invoice, which is `PROTECT` |
| `Payment` | `amount`, method (`card`, `bank_transfer`, `cash`, `offline`, `other`), provider (`stripe`, `payconiq`, `paypal`, `manual`, `other`), status (`pending`, `paid`, `failed`, `cancelled`), `paid_at`, `created_by` | through the invoice and the order, both `PROTECT` |
| `FinanceAuditLog` | `action`, message, metadata, actor | `member` is `SET_NULL` |

`Invoice.outstanding()` is `total − credited_total − paid_total`, and it never goes below zero. `credited_total` sums every credit note. `paid_total` sums payments whose status is `paid`.

`create_credit_note` in `backend/licenses/collections.py` accepts a credit only when the invoice is `draft` or `issued`. The amount cannot exceed `outstanding()`. The reason is required. It writes `FinanceAuditLog` action `invoice.credited`. When the outstanding balance then hits zero, `settle_invoice_if_cleared` calls `apply_payment_and_activate` with `record_payment=False`. The invoice becomes `paid` and linked licences activate. `test_full_credit_note_settles_invoice_and_activates_licenses` locks that in. A paid invoice raises “Credit notes can only be added to unpaid invoices.”

Two callers:

- `POST /api/invoices/{id}/credit-note/` (`InvoiceViewSet` in `backend/licenses/views.py`). Permission `IsLtfFinance`. Federation ledger only.
- `POST /api/club-invoices/{id}/credit-note/` (`ClubInvoiceViewSet`). The user is a club admin, and `can_mutate_club_books` must pass. That is `can_record_club_payments` in `backend/clubmgmt/access.py`: club management is on for that club, the user is a club admin of that club, their member profile is in that club, and they hold an active mandate in `CommitteeMandate.UNIQUE_CURRENT_ROLES` (president, vice-president, secretary general, treasurer, secretary). A committee member and a cashier auditor are refused. An LTF admin and LTF finance are refused on club books. `test_credit_note_and_reminder_on_club_invoice` covers a 10.00 credit on a 50.00 issued club invoice.

Nothing in the app sets `Order.status` to `refunded`. The finance overview only counts rows that already have that status. `Payment` has no refunded status.

Void exists in two internal places, not as a button on a membership invoice:

- `_void_unpaid_invoice` in `backend/licenses/club_fee_billing.py` sets the invoice to `void`, the order to `cancelled`, clears `charge_active` on the fee lines, and calls `cancel_pending_payments_for_invoice`.
- `_void_zero_invoice` in `backend/clubmgmt/billing.py` does the same for a zero membership invoice.

`create_membership_invoice` in `backend/clubmgmt/billing.py` is what child approval calls from `_invoice` in `backend/clubmgmt/onboarding_approve.py`. The order ledger is `club`. A positive total is `issued` immediately, with `issued_at` set. A zero total is `paid`. The addressee is copied onto `bill_to_name`, `bill_to_email`, and `bill_to_address`. `Invoice.member` is `recipient["ledger_member"]`. For a guardian who did not join, `describe_bill_to` puts the guardian's name on the bill-to fields and sets `ledger_member` to the first child in the family. One invoice can name several children in `OrderItem.description`. Only that one member id sits on the invoice and the order. The lines have no member foreign key.

Numbers are random unique tokens from `generate_invoice_number`, `generate_order_number`, and `generate_credit_note_number`. They are not a yearly sequence. Invoice PDFs are rendered on demand by `render_invoice_pdf` in `backend/licenses/pdf_utils.py` (WeasyPrint, club letterhead for a club invoice, federation letterhead for a licence invoice). Credit notes have no PDF.

Stripe lives only in `backend/licenses/stripe_adapter.py`. It creates a Checkout session, retrieves a session or a PaymentIntent, and checks webhooks with `stripe.Webhook.construct_event`. There is no refund call. The webhook task accepts `checkout.session.completed` and `payment_intent.succeeded`. `stripe_adapter.py` is a protected path. This spec does not change it. The pull request that adds a refund call is the one that touches it, and the signature check stays `construct_event`.

Club payments that are not Stripe are `POST /api/club-orders/{id}/confirm-payment/` with a method, a provider, and a reference. The same bank-access mandate is required.

The finance overview in `LtfFinanceOverviewView` sums `Invoice.total` for issued federation invoices. It does not subtract credit notes. Collected-this-month sums `Payment.amount` where status is `paid`. Void invoices are counted as a status, and they are outside that outstanding sum. `GET /api/invoices/totals/` does use `outstanding()`, so the two screens can disagree once a credit exists.

Member delete is `MemberViewSet.destroy` in `backend/members/views.py`. Any `ProtectedError` becomes HTTP 409 with the English sentence “Member has related licenses and cannot be deleted.” Club admins of that club, and staff users, can call it. The member list (`frontend/src/app/[locale]/dashboard/club/members/page.tsx`) warns that the action deletes the member and all linked licences, and it lists licence years. The API error is shown as the raw English sentence (`singleDeleteMemberDeleteError` is only the fallback).

`PROTECT` foreign keys that point at `Member` and therefore raise that error:

- `Order.member` and `Invoice.member` (`backend/licenses/models.py`)
- `MemberTransfer.member` (`backend/members/models.py`), which is required
- `PrintJobItem.member` (`backend/licenses/models.py`), which may be empty

These do not block. They are removed with the member, or the link is cleared:

| Row | On delete |
| --- | --- |
| `License`, `LicenseHistoryEvent` | cascade. A licence does not block deletion |
| `GradePromotionHistory` | cascade, and `GradePromotionHistory.delete` raises `ValidationError` because the history is append-only. `destroy` does not catch that, so a member with a grade row can fail with a server error instead of the 409 |
| `MemberRecord`, `MemberEmail`, `MemberPhone`, `MemberAddress`, `MemberContact` | cascade. `MemberContact` deletes the link. `Person` stays |
| `MemberHealthNote`, `MedicalCheckup`, `BodyMeasurement` | cascade |
| `FamilyMember` | cascade. `Family` stays, even with no members |
| `Family.invoice_member`, `Family.bill_to_person` | set null |
| `ShopSale.member`, `FinanceAuditLog.member`, `CommitteeMandate.member`, `OnboardingApplicant.member`, `Member.user` | set null. The user account stays, unlinked |

`Person`, `PersonEmail`, `PersonPhone`, and `PersonAddress` are in `backend/clubmgmt/models.py`. A person is deleted only when something deletes that row. Emails, phones, and addresses cascade from the person. `Person.user` is the committee login (`SET_NULL` the other way). `Person.converted_member` is set null when the member goes.

`OnboardingApplicant` (`backend/clubmgmt/onboarding_models.py`) keeps `pdf_file`, `medico_file`, the encrypted social security number, and `ssn_key` after `member` is set null. `OnboardingSubmission` keeps its own PDF, photo, signature, health answers, and number. Withdrawing an approval already keeps the enrolment PDF. Profile pictures are five image fields on `Member`. Django does not by itself remove those files when the row goes.

There is no parent login. `docs/specs/member-user-accounts.md` gives a login to a member who is 16 or older. A guardian who did not join is a `Person` on `Family.bill_to_person`. A guardian who also joined is a `Member` and can have `Member.user`.

## A. Cancellation and refunds

An issued invoice stays in the database for 10 years after the end of the financial year of its invoice date. In this app the books close on the calendar year: `year_end` in `backend/licenses/finance_reports.py` is 31 December. An invoice dated 08.12.2026 is kept through 31.12.2036. The credit note, the payments, the refunds, the audit row, and the stored credit-note PDF follow that invoice. These pull requests add no job that deletes them sooner. A credit note is how an issued invoice is reversed. The number it was issued with stays on it.

A draft that was never issued (`status` is `draft` and `issued_at` is empty) is not an accounting document. The same desks that can cancel an issued invoice of that ledger may delete the draft. Deleting it frees no yearly number, because a draft never takes one. Membership invoices from `create_membership_invoice` are issued at once, so the family-leaves case is an issued invoice.

The existing credit-note call stays for a reduction that is not a cancellation. A partial credit on an unpaid invoice still only lowers `outstanding()`. A full credit on an unpaid federation licence invoice still settles it and activates the licence, as the current test requires. Cancellation is a separate action, so a family leaving the club does not come out as a paid invoice.

### Cancelling an unpaid invoice

`POST /api/club-invoices/{id}/cancel/` and `POST /api/invoices/{id}/cancel/`, with a required `reason`.

Allowed when status is `issued` and `paid_total()` is zero. The call, in one database transaction:

1. Writes a `CreditNote` for the full `outstanding()` amount. The reason is the one the officer typed.
2. Sets the invoice to `void`. It does not call `apply_payment_and_activate`.
3. Sets the order to `cancelled`.
4. Calls `cancel_pending_payments_for_invoice`.
5. Writes `FinanceAuditLog` action `invoice.cancelled`, with the credit-note id, the amount, and the reason.

A second cancel on a void invoice is HTTP 400, code `invoice_already_void`. A cancel on a paid or partly paid invoice is HTTP 400, code `invoice_has_payments` (the refund path below is the one to use). An amount is not accepted on this call: cancellation of an unpaid invoice is always the full outstanding balance. A smaller gesture remains the existing credit-note call.

### Credit notes on a paid or partly paid invoice

The credit-note call learns to accept `issued` and `paid` invoices. The amount must be greater than zero and at most `total − credited_total()`. The reason stays required.

After the note is saved:

- Money still owed is `max(0, total − credited_total − paid_total)`.
- Money to return is `max(0, paid_total − refunded_total − (total − credited_total))`, where `refunded_total` sums completed refunds. A pending Stripe refund does not count yet.
- A partial credit that leaves money owed keeps the invoice `issued`.
- A credit that clears the debt and does not ask for money back follows today's settle rule on a federation licence invoice (status `paid`, licences activate). On a club invoice it sets status `paid` and does not activate a licence. Club membership lines are not licence lines.
- A credit that leaves money to return keeps the invoice `paid` until a cancel or a full reversal voids it. The screen shows the amount still to refund.

A full reversal of a paid or partly paid invoice is `POST .../cancel/` with a reason. It writes one credit note for `total − credited_total()`, sets the invoice to `void` and the order to `refunded` when any payment had status `paid`, or `cancelled` when none had. It does not invent a refund row. The officer records the refund in the next step, or the Stripe call does. The invoice stays void either way. `outstanding()` is zero. The amount still to refund stays visible until the refund rows cover it.

### Recording the refund

New model `Refund` in `backend/licenses/models.py`, so a refund is not a negative `Payment` and does not reuse status `paid`:

- `invoice` `PROTECT`, `credit_note` `PROTECT` (the note that created the amount to return), `payment` `PROTECT` and nullable (the original payment when there is one)
- `amount` at least 0.01, `currency`
- `method` from `Payment.Method`, `refunded_on` as a date, `reference` and `notes` optional
- `status`: `pending`, `completed`, `failed`
- `provider` from `Payment.Provider`
- `created_by`, `created_at`
- `stripe_refund_id` as an encrypted field, empty for a manual refund

`POST /api/club-invoices/{id}/refunds/` and `POST /api/invoices/{id}/refunds/` with `amount`, `method`, `refunded_on`, and an optional `reference`. The amount cannot exceed the money still to return. A manual method (`bank_transfer`, `cash`, `offline`, `other`) is stored as `completed` immediately. `card` with provider `stripe` is the Stripe path. The date is stored as a date and shown `DD.MM.YYYY` in Europe/Luxembourg.

`FinanceAuditLog` action `invoice.refund_recorded`. Metadata holds the amount, method, date, and refund id. It does not hold a card number or a social security number.

### Stripe

When the original payment provider is `stripe`, or the order has `stripe_payment_intent_id`, the refund call may ask Stripe for that amount, and no more than the original Stripe payment.

The new function lives in `backend/licenses/stripe_adapter.py` and is the only caller of `stripe.Refund.create`. `construct_webhook_event` stays `stripe.Webhook.construct_event`. Nothing in the webhook view, the tests, or a second module calls `construct_event_without_verification`.

The local `Refund` row is committed as `pending` before the Stripe call. A successful Stripe response stores `stripe_refund_id` and waits for the webhook (`charge.refunded` or `refund.updated`) to set `completed`. A Stripe error sets `failed` and leaves the credit note in place. The officer can retry or record a manual refund. A pending or failed refund is not subtracted from collected totals.

That pull request is the one that edits the protected adapter. This spec does not.

### Who may do it

Decided by Faustino on 8 Dec 2026.

Club ledger (membership invoices, including the one from child approval): only that club's committee desks who can already issue a credit note. A club admin who holds an active president, vice-president, secretary general, treasurer, or secretary mandate on that club (`CommitteeMandate.UNIQUE_CURRENT_ROLES` and `can_mutate_club_books`). Any other club admin, a coach, a committee member, a cashier auditor, and the federation desks cannot cancel a club invoice, record a club refund, or delete a club draft.

Federation ledger: LTF finance desks only (`IsLtfFinance`), the same gate as `POST /api/invoices/{id}/credit-note/`.

The screen hides the buttons when the gate fails. The API still returns 403.

### Audit

Every cancel, credit, and refund writes `FinanceAuditLog` with actor, club, member, order, and invoice. The log row is not deleted when the member later goes. `member` is already `SET_NULL`.

### Numbers

Decided by Faustino on 8 Dec 2026. New invoices and new credit notes use a gap-free yearly sequence. Rows that already have an `INV-` or `CN-` token plus 12 hex characters keep that token. Orders stay on `ORD-` plus 12 hex characters.

The year is the Luxembourg date the document is issued. The first federation invoice issued in 2026 is `INV-2026-0001`, then `INV-2026-0002`. The first credit note issued that year is `CN-2026-0001`. Each club has its own pair of sequences, so Example Dojang can also issue `INV-2026-0001`. The federation has its own pair. A number is taken inside the same database transaction as the issued row, with the counter row locked. A rolled-back transaction puts the number back. A draft has an empty `invoice_number` until it is issued, so deleting a draft leaves no gap. An issued invoice and an issued credit note are never deleted, so the sequence does not skip.

### Credit-note PDF

Decided by Faustino on 8 Dec 2026. The PDF is written once, when the credit note is issued, and stored on the credit note. Later downloads return that file. It is not rendered again, and a later change to the letterhead or the member does not replace the bytes.

`render_credit_note_pdf` uses the same WeasyPrint adapter and the same letterhead as `render_invoice_pdf`. A club credit note uses the club invoice letterhead. A federation credit note uses the federation one. The licence-card renderer is not used, and no PDF package is added. Invoice PDFs stay rendered on download, which is what `render_invoice_pdf` does today. The credit note is the document that is stored.

The file shows the club or federation letterhead, the word for credit note, the credit number, the invoice number, the date as `DD.MM.YYYY`, the bill-to block already stored on the invoice, the reason, and the amount with the currency. The row stores the file and a SHA-256 of the bytes, the same shape as `OnboardingApplicant.pdf_file` and `pdf_sha256`. Download sits with the invoice PDF, for the same people who can open that invoice. The file follows the 10-year retention of its invoice.

Copy follows the club's document language, the same way invoice PDFs already do, in English, French, German, and Luxembourgish.

### Screen copy

Keys live in the finance message catalogs, in all four languages. Red is only for an error.

| Key | en | fr | de | lb |
| --- | --- | --- | --- | --- |
| `cancelInvoice` | Cancel invoice | Annuler la facture | Rechnung stornieren | Rechnung annuléieren |
| `cancelInvoiceConfirm` | This writes a credit note for the full amount and marks the invoice void. The invoice stays on file. | Un avoir du montant total est écrit et la facture est marquée annulée. La facture reste au dossier. | Dabei wird eine Gutschrift über den vollen Betrag geschrieben und die Rechnung als ungültig markiert. Die Rechnung bleibt gespeichert. | Dobäi gëtt eng Gutschrëft iwwer de ganze Betrag geschriwwen an d'Rechnung gëtt als ongülteg markéiert. D'Rechnung bleift gespäichert. |
| `cancelInvoiceReason` | Reason | Motif | Grund | Grond |
| `cancelInvoiceDone` | Invoice cancelled. | Facture annulée. | Rechnung storniert. | Rechnung annuléiert. |
| `refundRecord` | Record a refund | Enregistrer un remboursement | Eine Erstattung erfassen | Eng Réckerstattung erfaassen |
| `refundAmount` | Amount | Montant | Betrag | Betrag |
| `refundDate` | Date | Date | Datum | Datum |
| `refundMethod` | Method | Moyen | Art | Aart |
| `refundDone` | Refund recorded. | Remboursement enregistré. | Erstattung erfasst. | Réckerstattung erfaasst. |
| `refundPending` | The refund is waiting for the card provider. | Le remboursement attend le prestataire de carte. | Die Erstattung wartet auf den Kartenanbieter. | D'Réckerstattung waart op de Kaartenubidder. |
| `invoiceAlreadyVoid` | This invoice is already cancelled. | Cette facture est déjà annulée. | Diese Rechnung ist bereits storniert. | Dës Rechnung ass scho annuléiert. |
| `invoiceHasPayments` | This invoice has a payment. Record a credit note and a refund. | Cette facture a un paiement. Enregistrez un avoir et un remboursement. | Diese Rechnung hat eine Zahlung. Erfassen Sie eine Gutschrift und eine Erstattung. | Dës Rechnung huet eng Bezuelung. Erfaasst eng Gutschrëft an eng Réckerstattung. |
| `creditExceedsInvoice` | The credit is higher than the amount left on the invoice. | L'avoir dépasse le montant restant sur la facture. | Die Gutschrift ist höher als der Restbetrag der Rechnung. | D'Gutschrëft ass méi héich wéi de Reschtbetrag vun der Rechnung. |
| `refundExceedsPaid` | The refund is higher than the amount still to return. | Le remboursement dépasse le montant encore à rendre. | Die Erstattung ist höher als der noch zu erstattende Betrag. | D'Réckerstattung ass méi héich wéi de Betrag, deen nach zeréckzebezuelen ass. |

The API returns those codes (`invoice_already_void`, `invoice_has_payments`, `credit_exceeds_invoice`, `refund_exceeds_paid`), not an English sentence, in the same shape as the other finance field errors.

### Totals and reports

- Void invoices are out of outstanding, out of aging, and out of “collected”.
- `outstanding()` stays `max(0, total − credited_total − paid_total)`. Refunds do not reduce it a second time. The credit note already reduced the debt.
- Collected money for a period is paid payments whose `paid_at` falls in the period, minus completed refunds whose `refunded_on` falls in the period. Pending and failed refunds stay out.
- `LtfFinanceOverviewView` stops summing raw `Invoice.total` for issued invoices. It sums `outstanding()` so a credited invoice is not still shown at the full total. The same rule applies to the club statement and the club finance list.
- A cancelled order counts with the cancelled orders. An order set to `refunded` counts with the refunded orders. Both already have a slot on the overview.

## B. Member deletion when financial records exist

Invoices, orders, payments, credit notes, and refunds stay. Deleting a member must not cascade into them.

Decided by Faustino on 8 Dec 2026. Deletion is blocked while any invoice linked to the member is open. Open means unpaid or partly paid, and neither cancelled nor credited: status `draft` or `issued`. A settled invoice (`paid`), a cancelled invoice (`void`), and an invoice whose credit notes cover the total do not block. Once every linked invoice is settled, cancelled, or credited, deletion is allowed.

`Invoice.member` and `Order.member` change from `PROTECT` to `SET_NULL`. The bill-to snapshot (`bill_to_name`, `bill_to_email`, `bill_to_address`) stays on the invoice. `destroy` checks the blocks and returns the 409 before Django deletes the row. The check comes first so an open invoice is not cleared by `SET_NULL`. When the check passes, the database clears the member link as the row goes. Payments, credit notes, and refunds stay on the invoice.

An active licence also blocks. `License.status` `active` is the block. A pending, expired, or revoked licence does not block, and those rows still cascade with the member, as they do today.

The delete then:

1. Returns `member_delete_blocked` when any linked invoice is open, any licence is `active`, a `MemberTransfer` still points at them, or a `PrintJobItem` still points at them. Transfers and print jobs stay `PROTECT`. This spec does not delete them.
2. Otherwise deletes the member. `SET_NULL` clears the closed invoice and order links. The cascades in the table above run for everything else. `FinanceAuditLog.member` goes null. The log text keeps the invoice number.

Grade history is included in the counts because `GradePromotionHistory.delete` currently raises `ValidationError`, and `destroy` does not catch it. The implementation catches that and removes those rows with the member. The append-only rule remains for deleting a single grade from the grade screen.

### The error

HTTP 409, code `member_delete_blocked`. The body is structured. Counts are integers, and a missing kind is `0`.

```json
{
  "code": "member_delete_blocked",
  "blocks": {
    "licenses": 0,
    "invoices": 1,
    "orders": 1,
    "payments": 1,
    "credit_notes": 0,
    "refunds": 0,
    "transfers": 0,
    "print_jobs": 0,
    "grade_history": 0
  }
}
```

`licenses` counts active licences only. `payments` counts `Payment` rows on the open invoices and their orders. `credit_notes` and `refunds` count the same way, and only for invoices that still block. The UI builds the sentence from the counts that are greater than zero, last name then first name, in the active language. The API does not send an English sentence.

| Locale | Sentence, with the counts filled in |
| --- | --- |
| en | This member cannot be deleted yet. Still on file: 1 invoice, 1 order, 1 payment. |
| fr | Ce membre ne peut pas encore être supprimé. Encore au dossier : 1 facture, 1 commande, 1 paiement. |
| de | Dieses Mitglied kann noch nicht gelöscht werden. Noch gespeichert: 1 Rechnung, 1 Auftrag, 1 Zahlung. |
| lb | Dëse Member kann nach net geläscht ginn. Nach am Dossier: 1 Rechnung, 1 Bestellung, 1 Bezuelung. |

The words for the other kinds: licence / licence / Lizenz / Lizenz, credit note / avoir / Gutschrift / Gutschrëft, refund / remboursement / Erstattung / Réckerstattung, transfer / transfert / Wechsel / Wiessel, print job / travail d'impression / Druckauftrag / Drockauftrag, grade / grade / Grad / Grad. Plurals follow the language. A count of zero is left out of the sentence and stays in the JSON.

The confirm panel stops saying that every licence is why delete fails. While an invoice is open or an active licence exists, it shows this sentence. Once deletion is allowed it says that the member, the photos, the health notes, the médico file, the join photo, and contacts linked only to them will be removed, and that invoices stay with the name already printed on them. The signed enrolment PDF stays.

## C. Contact cleanup

This runs only after the member row is actually deleted, in the same transaction.

1. Collect every `Person` who had a `MemberContact` to this member. The contact row itself is already gone by cascade.
2. Keep the person when any of these is true:
   - another `MemberContact` still links them to a different member
   - they are `Family.bill_to_person` for a family that still has at least one `FamilyMember`
   - a `CommitteeMandate` still points at them
   - `Person.user` is set (that login belongs to a committee contact and is not removed here)
   - `Person.converted_member` still points at a member
3. Otherwise delete the `Person`. `PersonEmail`, `PersonPhone`, and `PersonAddress` cascade.
4. For each `Family` the member belonged to, if no `FamilyMember` remains, delete the `Family`. Do this before step 3, so a person who was only `bill_to_person` of that empty family is not kept by step 2. `FamilyRebateRule` belongs to the club and stays. Decided by Faustino on 8 Dec 2026: `MembershipYearConfirmation` rows for that household are deleted with the family. The household key is `family-{id}` (`list_households` in `backend/clubmgmt/billing.py`). Delete rows for that club whose `household_key` is that value. A family that still has another member keeps its confirmation rows.
5. A member who was in no family uses the same person rules. There is no family row to remove. Their household key is `member-{id}`. When that member is deleted, delete `MembershipYearConfirmation` rows for that club and that key. The household became empty.

Health goes with the member: `MemberHealthNote`, `MemberRecord.medical_notes`, `MedicalCheckup`, and `BodyMeasurement` cascade. Nothing copies them onto the invoice.

Profile pictures: the delete path removes the files for `profile_picture_original`, `profile_picture_processed`, `profile_picture_thumbnail`, `profile_picture_pending_processed`, and `profile_picture_pending_thumbnail` from storage, then deletes the row.

Enrolment files, decided by Faustino on 8 Dec 2026. `OnboardingApplicant.member` is set null. The signed PDF (`pdf_file`, `pdf_sha256`) stays on the applicant and on `OnboardingSubmission`. That matches the rule that a withdrawn approval keeps the file. The médico file (`medico_file` on the applicant, and on the submission when it belongs to this member) and the join photo (`photo_file` on the submission) are deleted from storage with the member. `ssn_key` on `OnboardingApplicant` and `OnboardingSubmission` stays.

`Member.user` is set null. The `User` stays, including when the member was the guardian who also joined. This path does not delete a login, does not delete a club-admin user, and does not delete `Person.user`. Removing a login stays on the existing account screen. A guardian who never became a member has no `Member.user`. If their `Person` is deleted in step 3, they had no login.

`ssn_key` on `MemberRecord` disappears with the record. `ssn_key` on `OnboardingApplicant` and `OnboardingSubmission` stays, so `1893120105732` cannot be filed again as a different person. The number is not printed.

### Tests to write

Fake club Example Dojang. Guardian Lea Keller, child Max Keller, number `1893120105732` on Max. One issued club invoice of 120.00 whose `member` is Max and whose `bill_to_name` is KELLER Lea. One `Person` for Lea with one email, one phone, and one address, linked by `MemberContact` only to Max, and set as `bill_to_person` on a family whose only member is Max.

- Cancel the unpaid invoice. Status `void`, one credit note for 120.00, order `cancelled`, no licence activation, the issued number unchanged, row still present. A second cancel returns `invoice_already_void`. The stored credit-note file downloads twice with the same SHA-256, and it names the credit number, the invoice number, and KELLER Lea.
- The first new club invoice issued on 08.12.2026 for Example Dojang is `INV-2026-0001`. The next is `INV-2026-0002`. An older row whose number is `INV-` plus 12 hex characters is unchanged. A draft with an empty number can be deleted, and the next issued invoice is still the next integer. A rolled-back issue does not consume a number.
- A partial credit of 20.00 on a second unpaid invoice leaves it `issued` with outstanding 100.00. The old federation test that a full credit settles and activates still passes.
- Mark 120.00 paid by bank transfer. A credit of 120.00 then a refund of 120.00 on 08.12.2026 by bank transfer. `Refund` is `completed`. Collected totals for that month no longer include the 120.00. A refund of 0.01 more returns `refund_exceeds_paid`.
- A Stripe payment records a pending refund, and a signed `charge.refunded` webhook completes it. A bad signature does not. `construct_event` is still the only signature call.
- Delete Max while the invoice is `issued`. HTTP 409 `member_delete_blocked` with `invoices` 1. The member, the person, and the invoice stay. The body has no English sentence.
- With the invoice settled, an active licence still returns 409 with `licenses` 1. An expired licence does not block.
- Cancel the invoice, with no active licence, then delete Max. The invoice remains, `member` is null, `bill_to_name` is still KELLER Lea. Lea’s `Person`, email, phone, and address are gone. The family is gone. `MembershipYearConfirmation` for `family-{id}` is gone, and a confirmation for another family stays. Max’s health note, profile picture, médico file, and join photo are gone. The enrolment PDF still downloads and `ssn_key` still matches `1893120105732`. A second child in the same family, with the same contact, keeps Lea’s `Person` when only Max is deleted.
- A `Person` with `Person.user` set is kept. `Member.user` on Max, if set, still exists and its `member_profile` is empty.
- A club admin without a bank-access mandate receives 403 on cancel, on refund, and on deleting a draft. Another club admin who is only a committee member receives 403. LTF finance receives 403 on a club invoice and 200 on a federation invoice.
- The four message catalogs have the new keys, and the member-list test renders the French sentence when the locale is `fr`.

## Build plan

Each step is its own pull request onto `develop`. None of them stacks. No lockfile and no package upgrade.

1. This spec, including the decisions of 8 Dec 2026. Documentation only.
2. Gap-free yearly numbers for new invoices and credit notes. Drafts keep an empty number and may be deleted by the same desks that can cancel. Existing `INV-` and `CN-` tokens stay. Orders stay on the hex token.
3. Cancel an unpaid issued invoice: credit note, `void`, order `cancelled`, audit log, no licence activation. Club committee desks and LTF finance, each on their own ledger.
4. Credit notes on paid and partly paid invoices, the `Refund` model, manual refunds, and the report totals (`outstanding()` and collected-minus-refunds).
5. Store the credit-note PDF when the note is issued, with a SHA-256, and serve that file on download. Screen copy in English, French, German, and Luxembourgish.
6. Stripe refund inside `backend/licenses/stripe_adapter.py`, plus the webhook events. Protected path. Signature check unchanged.
7. Member delete. Migration: `Invoice.member` and `Order.member` become `SET_NULL`. The 409 `member_delete_blocked` runs first and blocks on an open invoice (`draft` or `issued`) and on an active licence, and still blocks on a transfer or a print job. The four-language sentence uses those counts. Grade-history `ValidationError` becomes part of this delete instead of a server error. When the check passes, the member link on the closed invoice is cleared and the bill-to snapshot stays.
8. Contact cleanup, the empty family, `MembershipYearConfirmation` for `family-{id}` or `member-{id}`, profile pictures, the médico file, and the join photo. The signed enrolment PDF and `ssn_key` stay. Health notes already cascade.

## Test plan

Backend tests live next to the suites that already cover the behaviour: `backend/licenses/tests.py` for federation credits, `backend/clubmgmt/tests.py` for club invoices and the treasurer mandate, `backend/clubmgmt/test_onboarding_child.py` for the approval invoice, and a new member-delete test module for the 409 and the contact cleanup. Stripe stays in `backend/licenses/test_stripe_adapter.py` and asserts the source still calls `construct_event` and still does not call `construct_event_without_verification`.

Frontend tests cover the member-list sentence in all four locales and the finance buttons (hidden without the mandate, confirm text, error codes). `npm run check:i18n` keeps the key sets equal. No snapshot carries the old English delete sentence.

The Docker backend run for each code pull request uses the repo’s `manage.py test` for the modules that changed. Fake data only.

## Decisions

Faustino decided these on 8 Dec 2026.

1. Club invoices: cancel, refund, and draft delete only by that club's committee desks who can already issue a credit note (president, vice-president, secretary general, treasurer, secretary). Not every club admin. Federation invoices: LTF finance desks only.
2. Deleting a member is blocked while any linked invoice is open (unpaid or partly paid, status `draft` or `issued`, and not cancelled or credited). Once every linked invoice is settled, cancelled, or credited, deletion is allowed. The invoice keeps its bill-to snapshot. `Invoice.member` and `Order.member` become `SET_NULL`, and the delete check runs before that clear.
3. An active licence also blocks member deletion. A pending, expired, or revoked licence does not.
4. New invoices and new credit notes use a gap-free yearly sequence (`INV-2026-0001`, `CN-2026-0001`), per issuer (the federation, or one club). Existing `INV-` and `CN-` tokens stay. Orders stay on the hex token. A draft takes no number.
5. The 10 years run from the end of the financial year of the invoice date. This app closes the year on 31 December (`finance_reports.year_end`). An invoice dated 08.12.2026 is kept through 31.12.2036, with its credit note, payments, refunds, audit row, and stored credit-note PDF. A draft that was never issued does not count and may be deleted.
6. The credit-note PDF is stored as a file when the note is issued, with a SHA-256, and later downloads return that file. It is not rendered again.
7. The médico file and the join photo are deleted with the member. The signed enrolment PDF and `ssn_key` stay.
8. `MembershipYearConfirmation` rows of a household that becomes empty are deleted with that family (`household_key` `family-{id}`), or with the member when they had no family (`member-{id}`).
