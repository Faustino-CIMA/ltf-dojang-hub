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

A badge on the member has three appearances:

- Green fill: all three types are allowed.
- Yellow fill: at least one type is allowed and at least one is not. Use the existing warning colour, not a new orange.
- No fill, outline only: every type is off. This is not red, and it is not a “not asked” label. The badge has no fill colour.

This badge does not use red. Red stays for form errors elsewhere.

Hovering, clicking, or tapping a yellow badge shows which of the three types are not allowed. It says “Social media”, “Web page”, or “Print media”, and the French, German, and Luxembourgish equivalents. It does not list Facebook, Instagram, X, or TikTok. A keyboard user can focus the badge and open the same text. The control is a button, `aria-expanded` when open, and the list is not only a hover tooltip. The green badge can say “All allowed”. The outlined badge can say “None allowed”. The badge is never a colour-only signal.

## Where it appears

- The club members table, as a small badge in the row, icon plus a short accessible name.
- The member’s club record, next to the three ticks.
- The federation (LTF) members table, the same badge.

Club admin and a club coach who already see the member see the badge. LTF admin sees it on the federation members table. A member looking at their own page sees their own three ticks, not other people’s.

When this spec is built, the join form asks the three types instead of the six network names right away. Select all and Clear still apply to those three.

## How the six stored ticks map

The six columns stay. There is no migration that drops `publish_facebook`, `publish_instagram`, `publish_x`, or `publish_tiktok`. Old exports and the publication PDF can still read them.

Derived types:

- Web page is `publish_webpage`.
- Print media is `publish_print`.
- Social media is allowed only when Facebook, Instagram, X, and TikTok are all allowed. If any one of those four is off, social media is not allowed.

That is the reading. A person who allowed Facebook and refused TikTok is not “allowed on social media”. The detail on a yellow badge names the type that is off, and only with the three type names. For a mixed social row it says Social media (or Réseaux sociaux, Soziale Medien, Sozial Medien). It does not list TikTok, X, Facebook, or Instagram.

Saving the new Social media tick writes all four network columns together: on sets all four true, off sets all four false. Saving Web page or Print writes only that column. A later edit does not silently turn TikTok back on if the person only changed Print.

The publication-consent grid becomes three columns. The export PDF’s channel list becomes these three names. The underlying filter “denied on a channel” uses the derived type, so “social media denied” includes anyone who is missing at least one of the four networks.

## Decisions (3 Dec 2026)

1. Three types: Social media, Web page, Print media. Labels in English, French, German, and Luxembourgish as in the table above.
2. The six database columns stay.
3. Social media is allowed only when all four previous social columns are allowed.
4. The badge is green when all three types are allowed, yellow when some are allowed and some are not, and an outline with no fill when every type is off. It does not use red, and it does not say “not asked”. The yellow state names the forbidden types, using only the three type names, without requiring a mouse.
5. The badge is on the club members table, the member’s club record, and the federation (LTF) members table.
6. For an older member who allowed some social networks and not others, the badge and its popover say only “Social media”, or the French, German, or Luxembourgish equivalent. They do not list the individual network names. Answered 3 Dec 2026, 16:24 Paris time.
7. A member with every tick off gets the no-colour outlined badge. It is neither red nor a “not asked” label. Answered 3 Dec 2026, 16:24 Paris time.
8. The federation members table shows the same media badge. Answered 3 Dec 2026, 16:24 Paris time.
9. When this spec is built, the join form asks the three types (Social media, Web page, Print media) instead of the six network names right away. Answered 3 Dec 2026, 16:52 Paris time.

## Open questions

None. The last question was answered on 3 Dec 2026.
