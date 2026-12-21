# UX/UI Design & Rules Guide

Approved 11 December 2026. Read this before any UI or frontend pull request. The rules here are mandatory.

This guide collects the rules already in `AGENTS.md` section 8, the applied scale in `docs/ui-sizing-audit.md` and `docs/ui-spacing-consistency.md`, the badge in `docs/specs/media-consent-badge.md`, the onboarding UI in `docs/specs/15-committee-changes-dec-2026.md`, and the decisions Faustino approved on 11 December 2026. The audits keep the measurements. This page is the rule.

Examples use fake people only, such as KELLER Lea.

## 1. Right component, right place

A read-only overview shows status. It does not edit.

Editing lives in the tab that owns the data. Club membership data is edited on the Club record tab. A row action lives in the `⋮` menu: icon plus label, **Edit** first, **Delete** last.

An edit form stays off the top of a tabbed page. An upload card stays off the top of a data table.

A side panel has one Close button, and it is in the header. Pages use the shared side panel, three-dots menu, billing-style cards, popovers, and sortable tables. They do not rebuild those pieces.

Each desk has one Settings hub. Its configuration screens live on that desk's single tabbed Settings page, pinned at the bottom of the sidebar with a gear icon. The header does not add a second gear. Day-to-day work stays in the main sidebar. A settings screen does not sit inside a feature menu or a feature's own sub-tabs. The first tab omits `?tab=` from the address. Later tabs use `?tab=`.

## 2. Plain language and names

Every label is plain language in English, French, German, and Luxembourgish.

A person sees their name as `LastName FirstName` (KELLER Lea). Storage words and raw ids stay off the screen. "Digit" and "Member 1215" are not labels.

Dates a person reads are `DD.MM.YYYY` through the shared `formatDisplayDate`.

## 3. One piece of copy

A card title is the title. The field under it does not repeat that title.

A value is printed once. It is not printed again beside the input that already shows it.

## 4. One badge system

Status, verification, consent, and médico badges share `StatusBadge` and `MediaConsentBadge`.

The chip is 20px tall (`h-5`), `px-1.5`, `text-xs`, and `--radius-chip`. It has an icon and a short neutral label, or a tooltip that says the same thing in words. An empty colour box is not a badge. Colour alone is not a status.

Publication consent uses three channels only: Social media, Web page, and Print media, with the French, German, and Luxembourgish names in `docs/specs/media-consent-badge.md`.

| State | Look |
| --- | --- |
| All three allowed | Green fill. The text can say that all are allowed. |
| Some allowed | Warning (amber) fill. Opening it names the channels that are off, using only those three names. A keyboard user can open the same text. |
| None allowed | Outline, no fill. This is not red, and it does not say "not asked". |

Red is for a real error. The one exception is médico outcome `3`, which may use the red badge. The screen never prints a medical outcome in words (Apte, Inapte, and the rest) and never prints "expired".

## 5. Buttons

The LTF red primary button is the single main action of a section. Every other action in that section is an outline button.

A primary button that cannot be used yet is hidden, or it is an outline button, until the action is ready. It does not sit on the page faded and disabled.

Overview row actions and the footer action use the shared `Button` with `variant="outline"` and the default size: `--control-height` (32px), `text-sm`, and `font-medium`. That covers `Open`, `View scheduled licenses`, and `Refresh` on LTF Admin, Club Admin, and LTF Finance. A link that acts as a button is `Button` with `asChild` around the link. It is not a hand-built button class.

Those row buttons and the `Refresh` button under them share one right edge. The attention card uses `p-3`. `Refresh` sits in the footer of that card, under Needs your attention, the action queue, and the scheduled-licenses row, on every desk.

## 6. Density, layout, and shared controls

Desktop and laptop use the same content width as the member import wizard. A desk page is not a narrow phone column with a wider layout added later.

Reuse the shared controls:

| Piece | Rule |
| --- | --- |
| Panel | `FormPanel` / `app-panel` with `p-3` |
| Section stack, card to card | `space-y-3` or `gap-3` (12px) |
| Button group, pagination, icon plus label | `gap-2` (8px) |
| Label, then control, then the next field | `space-y-2` (8px). Leave this step. Do not stretch fields to the 12px section gap. |
| Control height | `--control-height` 32px. Compact buttons may use `--control-height-sm` 28px. |
| Table row | `--table-row-height` 36px, cell padding `px-[var(--control-padding-x)] py-1`, table class `app-data-table` |
| Page padding | `--page-padding-x` 1rem, `--page-padding-y` 0.75rem |
| Checkbox and switch | The shared `Checkbox` and `Switch` |
| File | The styled picker, with Replace and Remove |
| Select | The shared select |

A desk control is not 40px, 44px, or 48px. The coarse-pointer query does not rewrite the 32px and 36px tokens.

Colour comes from theme tokens. A hex colour or a raw palette class does not go in a component.

These stay as they are, on purpose: form field grids at `gap-4`, designer, banner, and dropzone `p-4`, the modal header `gap-4`, and the marketing page. Dialogs and short forms may keep a `max-w-*`. The license-card canvas stays print geometry.

Every import and every export uses the LTF member import preview: the same table, status badges, columns, filters, and alignment. Each row names the member, last name then first name.

## 7. Notices

The envelope inbox follows the active desk. On Club Admin it shows only the active club's photo reviews, medico reminders, and fee reminders. On LTF Admin it shows photo reviews for every club, and a medico reminder only when a competing athlete still needs the examination. It does not show a club fee reminder. On LTF Finance it shows the finance attention items, and a prepaid license for a later year stays info. Switching desk or club refetches the inbox. A member keeps the member notices.

An explanation uses an info badge.

An error or a failure uses `danger` or `warning`, and the sentence says what failed. An error is not an `info` notice.

Desk overviews use the same severity row. Info is blue (`badge-info` and a `bg-link` bar). Warning is amber (`badge-warning` and a `bg-warning` bar). Critical is red (`badge-danger` and a `bg-destructive` bar). The bar is 4px wide. LTF Admin, Club Admin, and LTF Finance all use it. A prepaid future license stays an info row. It is not a warning in the action queue.

## 8. Manual fallbacks

An admin-only manual fallback stays behind an explicit control labelled "Enter result manually". The fields start empty. Nothing in that fallback is preselected.

## 9. Onboarding

These are the join-form rules. Product behaviour stays in `docs/specs/15-committee-changes-dec-2026.md`.

- Language is the first step.
- A required label has an asterisk in the normal text colour (`text-foreground`). Red is the error colour, so the asterisk is not red.
- One legend sits at the top: "Fields marked with * are required." French: "Les champs marqués d'un * sont obligatoires." German: "Felder mit * sind Pflichtfelder." Luxembourgish: "Felder mat * sinn obligatoresch."
- The join form mixes required and optional fields, so it does not use the all-required sentence. That sentence ("Every field on this form is required.", and the French, German, and Luxembourgish lines in the committee spec) is only for a form where every field is mandatory, and that form has no asterisks.
- Home phone and mobile are one pair. Neither label has an asterisk. One line says at least one phone is required.
- An emergency contact is optional until the row is started. A started row marks its own fields.
- Address line 2 and the photo file are optional. Country defaults to Luxembourg.
- The signature step shows the signer read-only, last name then first name. The person draws the signature. They do not type the name again.
- Photo publishing: a short plain-language summary stays visible above the choices. Social media, web page, and print each have Agree and Decline, and neither is selected when the step opens. Further privacy details start closed.
- Membership and licence fees on the join overview are information. The form does not edit them and does not create an invoice.

## 10. Four languages

User-facing copy is in the English, French, German, and Luxembourgish catalogs together. A new key lands in all four. A string is not hard-coded in a component.

## 11. Check the screen before handoff

A UI pull request is ready when the changed screen has been looked at, not only built.

Check desktop and mobile. Check every state the screen can show: empty, outline, green, amber, red, and expired where that state exists. Check every role that can open it: club admin, LTF, member or guardian, and coach. Use fake data only.

The server still enforces the rule. A hidden button is not the permission.
