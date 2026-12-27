# Email and invoice PDF rules

Approved 27 December 2026. Read this before any pull request that changes a generated email, the mail web view, an LTF license invoice PDF, or a club member invoice PDF. The rules here are mandatory.

This page records the emails and invoices Faustino approved after the grouped billing tables, the email logo ratio, and the invoice PDF footer and page numbers. Shared helpers stay in `AGENTS.md` section 12. This page is the layout rule.

Examples use fake people only, such as KELLER Lea.

## 1. Shared email layout

Every generated email goes through `render_system_email` in `backend/accounts/email_layout.py`. Outgoing mail uses `backend/templates/email/stack.html`. The `/mail/{token}` web view uses `backend/templates/email/base.html`. Both include `backend/templates/email/invoice_block.html` when the message has a billing table.

An outgoing message stacks the full body in the order LB, EN, DE, FR. Luxembourgish is the subject and the first section. Each section starts with `<a name="lb" id="lb"></a>` (and the same for `en`, `de`, and `fr`). The language bar is `LB · EN · DE · FR`: the section's own language is bold text, and the other three are `#lb`, `#en`, `#de`, and `#fr` jump links. The web view shows one language, with the same header, logos, and billing table.

Callers do not build a second HTML layout, and they do not assemble a message with `brand_context` or `remember_email`. `AGENTS.md` section 12 already names those helpers. Keep using them.

## 2. Email logos

Header logos keep their natural width-to-height ratio. The top-left logo uses HTML `height="48"` and CSS `height:auto; width:auto; max-height:48px; max-width:240px`, with no HTML width. The small LTF mark on a club email uses HTML `height="28"` and CSS `height:auto; width:auto; max-height:28px; max-width:140px`. A logo is never forced into a square. Club initials may stay a square fallback when there is no logo.

Email images stay HTTPS PNG or JPEG, as in `AGENTS.md` section 12.

## 3. Billing email tables

Invoice, reminder, credit note, and order emails use the shared table in `email/invoice_block.html`. Identical items become one row per item type, category, and unit price, with the summed quantity. Grouping lives in `grouped_email_lines`. Item names come from `invoice_item_label` in `backend/licenses/pdf_utils.py`. A license row uses the license type and year, for example `Annual 2026`. A category pill is omitted when it repeats the item name.

The table has a translated header row: item, quantity, unit price, and total, from `invoice_labels` in `backend/clubs/document_copy.py`. Headings sit on a grey bar. The amount is large. The status chip sits under the amount, with clear space (`margin:0 0 20px 0`) before the table.

A credit-note email lists only the credited items and the credited amounts. It names the original invoice. It does not repeat the original invoice's full list. A manual lump-sum credit note uses one summary row for the credited amount.

A paid invoice labels the last row Total and hides bank-transfer instructions. A credit note and an order confirmation also hide those instructions. An unpaid invoice and a payment reminder keep Amount due and the payment box.

## 4. Invoice PDFs

LTF license invoices use `backend/templates/finance/ltf_license_invoice_pdf.html`. Club member invoices use `backend/templates/finance/club_member_invoice_pdf.html`. Both go through `render_invoice_pdf` in `backend/licenses/pdf_utils.py`.

Keep the approved design above the table: letterhead, recipient block, invoice details, fold marks, and column headings. Change that block only when Faustino asks.

The closing footer prints only on the last page, at the bottom. Earlier pages use the full page. They do not keep an empty band for that footer. The footer never overlaps the totals or the table. When the last rows and totals would collide with the footer, they move together onto a new last page.

A table that continues onto the next page ends on the last row of that page. Side borders do not hang below the last row, and a row is not split across pages. A short one-page invoice keeps the existing bordered sheet.

Every page shows a discreet centred page number in the form `1 / N`, in the same bottom position, clear of the table, totals, and footer.

Invoice logos keep their natural width-to-height ratio. Fit the logo in the letterhead box. Do not stretch it.

## 5. Credit notes

Faustino will redesign the credit-note PDF at a later stage. The current file `backend/templates/finance/credit_note_pdf.html` is not an approved reference design. Do not redesign it until Faustino asks. Until then, keep the existing credit-note behaviour: the stored PDF, the credited lines, and the credit-note email rules in section 3.

## 6. Check before handoff

When an email changes, render the stacked message and the web view. Look at desktop and mobile widths. Use fake data only.

When an LTF license invoice or a club member invoice changes, render and look at a short one-page PDF, a long multi-page PDF, and a boundary-length PDF whose last rows sit near the footer. Check both invoice kinds when the shared footer or page-number path changes.
