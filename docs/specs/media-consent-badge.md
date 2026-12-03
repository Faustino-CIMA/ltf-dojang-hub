# Media consent badge

Status: spec only. No app code until this spec is merged and the maintainer says go. Nothing in this pull request changes the app, the database, or a dependency.

This simplifies how publication consent is shown and edited. It does not change health, the enrolment PDF, or the license card.

Examples are fake. Example Dojang and Lea Keller are not real people.

## In plain words

Today a member’s club record stores six ticks: Facebook, Instagram, X, TikTok, web page, and print (`publish_facebook`, `publish_instagram`, `publish_x`, `publish_tiktok`, `publish_webpage`, `publish_print` on `clubmgmt.MemberRecord`). The join form and the publication grid ask for all six. All start off.

Faustino wants three types only:

| Type | English | French | German | Luxembourgish |
| --- | --- | --- | --- | --- |
| Social media | Social media | Réseaux sociaux | Soziale Medien | Sozial Medien |
| Web page | Web page | Page web | Webseite | Websäit |
| Print media | Print media | Presse écrite | Printmedien | Printmedien |

A badge on the member uses three colours:

- Green: all three types are allowed.
- Yellow: at least one type is allowed and at least one is not. Use the existing warning colour, not a new orange.
- Red: none of the three is allowed.

Red is an error colour elsewhere. Here it means “no publication allowed”, which is a status, not a form error. The badge uses the same three tones the app already has for success, warning, and a destructive or neutral-strong status. The exact token is chosen when this is built so red is not used for a validation error on the same screen.

Hovering, clicking, or tapping a yellow badge shows which type or types are not allowed. A keyboard user can focus the badge and open the same text. The control is a button, `aria-expanded` when open, and the list is not only a hover tooltip. Green and red may use the same control, saying “All allowed” or “None allowed”, so the badge is never a colour-only signal.

## Where it appears

- The club members table, as a small badge in the row, icon plus a short accessible name.
- The member’s club record, next to the three ticks.

The LTF members table does not show publication today. It stays that way unless Faustino asks for the badge there too. Club admin and a club coach who already see the member see the badge. A member looking at their own page sees their own three ticks, not other people’s.

The join form, when this is built, asks the three types instead of the six network names. Select all and Clear still apply to those three.

## How the six stored ticks map

The six columns stay. There is no migration that drops `publish_facebook`, `publish_instagram`, `publish_x`, or `publish_tiktok`. Old exports and the publication PDF can still read them.

Derived types:

- Web page is `publish_webpage`.
- Print media is `publish_print`.
- Social media is allowed only when Facebook, Instagram, X, and TikTok are all allowed. If any one of those four is off, social media is not allowed.

That is the recommended reading. A person who allowed Facebook and refused TikTok is not “allowed on social media”. The detail on a yellow badge names the type that is off. For a mixed social row it says Social media, and a second line lists the networks that are still off (for example “TikTok, X”) so the old answers are not thrown away.

Saving the new Social media tick writes all four network columns together: on sets all four true, off sets all four false. Saving Web page or Print writes only that column. A later edit does not silently turn TikTok back on if the person only changed Print.

The publication-consent grid becomes three columns. The export PDF’s channel list becomes these three names. The underlying filter “denied on a channel” uses the derived type, so “social media denied” includes anyone who is missing at least one of the four networks.

## Decisions (3 Dec 2026)

1. Three types: Social media, Web page, Print media. Labels in English, French, German, and Luxembourgish as in the table above.
2. The six database columns stay.
3. Social media is allowed only when all four previous social columns are allowed.
4. The badge is green, yellow, or red as above, and the yellow state names what is forbidden without requiring a mouse.
5. The badge is on the club members table and the member’s club record.

## Open questions

1. For a mixed social row, should the popover list the old network names, or only the word “Social media”?
2. Is a member with every tick still false “red / none allowed”, or a separate “not asked” state? Today the default is false, which reads as not allowed.
3. Does the join form’s three ticks replace the six immediately, or only after this spec is approved?
4. Should LTF admin see the same badge on the federation members table?
