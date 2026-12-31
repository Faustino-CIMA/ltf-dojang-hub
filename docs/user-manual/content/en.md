---
title: LTF Dojang Hub
subtitle: User manual for clubs, coaches and the federation
cover_roles: Club admins · Coaches · LTF Admin · LTF Finance
ui: en
html_lang: en
edition: December 2026
app_version: 0.13.1
pdf_name: LTF-Dojang-Hub-User-Manual-EN.pdf
labels:
  manual: User manual
  app_version: App version
  edition: Edition
  lang_name: English
  contents: Contents
  figure: Figure
  tip: Tip
  warning: Watch out
  note: Good to know
  glossary: Glossary
  glossary_intro: "Words used in this manual, with the English and Luxembourgish labels from the screenshots. The app can also be set to French or German. The German and French manuals use the English screenshots, so they quote the English labels."
  term: Term
  en_screen: Screen label (English)
  lb_screen: Screen label (Lëtzebuergesch)
  meaning: What it means
  index: Index
  page_abbr: p.
index_terms:
  - Absent = absent
  - Address = address(es)?
  - Belt test = belt tests?
  - Bank statement = bank statement|CAMT\.053
  - Bill recipient = (bill recipient|receives the bill)
  - Calendar = calendar
  - Card template = (card )?templates?
  - Club admin = club admins?
  - Club profile = club profile
  - Coach = coach(es)?
  - Coach pay = coach pay
  - Committee = committee
  - Cancellation = cancell(ation|ing)|cancel a billed
  - Credit note = credit notes?
  - CSV file = CSV
  - Delete a member = delet(e|ing)
  - Email = e-?mails?
  - Expenses = expenses?
  - Family = famil(y|ies)
  - Family rebate = rebates?
  - Grade = grades?
  - Holidays = holidays?
  - Import = import(ing)?
  - Inactive member = inactive
  - Income = income
  - Invoice = invoices?
  - Language = language
  - License = licen[cs]es?
  - License card = cards?
  - License fee = licen[cs]e fee
  - Membership fee = membership fees?
  - MyGuichet
  - Ordering window = (ordering )?windows?
  - Parent = parents?|guardian
  - Password = passwords?
  - Payment = payments?
  - Photo = photos?|picture
  - Printer profile = printer profiles?|offset
  - Print pack = print pack|print postal
  - Notices = notices
  - Competing = competing
  - Médico-sportif = médico-sportif|medico-sportif
  - Join = join(ing)?|enrol
  - Promotion rule = promotion|required hours
  - Publication consent = publication consent|consent
  - Qualité+ = Qualit\u00e9\+|Qualité\+
  - QR sticker = stickers?
  - Reminder = reminders?
  - Reports = reports?
  - Role = roles?
  - Roll = roll
  - Shop = shop|desk sale
  - Sign in = sign(ing)? in
  - Stock = stock
  - Subsidies = subsid(y|ies)
  - Timetable = timetable
  - Transfer = transfers?
  - Treasurer = treasurer
  - Username = username
  - Visibility = (who can see|visibility)
  - Privacy = privacy|GDPR
  - Season = season
  - Competition = competition
  - Equipment = equipment
  - Module fee = module fees?
  - National team = national teams?
  - Parked = parked
  - Team = teams?
imprint: |
  <p><strong>LTF Dojang Hub – User manual</strong><br>Edition December 2026, for app version 0.13.1.</p>
  <p>Published for the clubs of the Luxembourg Taekwondo Federation (LTF). Available in English, German, French and Luxembourgish.</p>
  <p>All screenshots were taken from a demonstration installation filled with invented clubs, people and amounts. Any resemblance to real people is coincidental.</p>
  <p>Words in <span class="ui">blue boxes</span> are the exact labels you see on screen. Numbered red circles in the screenshots are explained in the list under each picture.</p>
  <p>The app keeps improving. If something on your screen looks different from this manual, the screen is right – and please tell the LTF so the next edition can be updated.</p>
---

# Welcome {#welcome}

LTF Dojang Hub is where your club and the Luxembourg Taekwondo Federation keep the day-to-day work: the member list, licenses, the training roll, fees, the shop, and one shared calendar. The federation checks licenses, prints the cards and keeps its own books.

You use it if you work for a club or for the federation. A club admin can give a sign-in to a member aged 16 or over. Parents do not sign in. See [Roles](#roles).

The public page is black and red. It shows [[Home.headlineOne]] [[Home.headlineClub]] [[Home.headlineAthlete]]. [[Home.signIn]] opens the sign-in page. If you are already signed in, that spot shows [[Home.openDashboard]]. Once you are inside, [[Home.welcomeLead]] follows the light or dark display you chose.

## Who this manual is for {#audience}

The manual is organised by **what you do**, not by screen. Read the first two chapters, then jump to the chapter for your role.

| If you are… | Read |
|---|---|
| a coach | [Getting started](#getting-started), then [Coaches](#coaches), [Teams and competition](#club-teams) and [Calendar](#calendar) |
| a club admin (president, secretary, treasurer, volunteer) | chapters 2 to 11 – start with [The club year at a glance](#club-year) |
| working at the LTF office | [LTF Admin](#ltf-admin) or [LTF Finance](#ltf-finance) |
| the technical administrator | [Modules (technical administrator)](#ops) |

Parents do not use this manual. Who can sign in is under [Roles](#roles).

## How to read this manual {#conventions}

- A blue box, such as [[Common.signOut]], is the exact wording on the screen.
- [[Common.navGroupClubManagement]] › [[navFinance]] › [[navBilling]] means: open that group, then that page, then that tab.
- Follow numbered steps in order. A ticked line is what you should see when the step has worked.
- Red numbers on a picture are explained in the list under it.

> [!TIP]
> Tips save you time.

> [!WARNING]
> “Watch out” boxes protect you from mistakes that are hard to undo.

> [!NOTE]
> “Good to know” boxes explain why the app behaves the way it does.

# Getting started {#getting-started}

## Signing in {#sign-in}

Open the address the LTF gave you. The sign-in page appears.

![The sign-in page](fig:signin)

<div class="legend" markdown="1">
1. [[Common.languageLabel]] – the menu is open: English, Français, Deutsch, and Lëtzebuergesch.
2. [[Auth.username]]
3. [[Auth.password]]
4. [[Auth.submit]] – signs you in.
</div>

To sign in:
{: .proc}

1. Type your {{username}} in [[Auth.username]]. Your username is in the welcome email, for example `anne.reding`.
2. Type your password in [[Auth.password]].
3. Click [[Auth.submit]].

You arrive on the start page for your role, for example the club overview or the federation overview.
{: .result}

The sign-in page uses the same black-and-red brand as the public page. [[Auth.forgotPassword]] sits with the form. See [Forgotten password](#forgotten-password).

> [!NOTE]
> There is no registration on this page. A club admin or the LTF creates your sign-in. See [Club admins](#club-admins) and [Coaches](#coaches-tab). Parents are not given one.

## Your first password {#first-password}

A new invitation opens [[AccountSetup.title]]. The page names your role and organisation, for example [[AccountSetup.roleGrant|role=Club Admin;organisation=TKD Club Uelzecht (Demo)]].

1. Check [[AccountSetup.username]] and [[AccountSetup.name]]. They are already filled in.
2. Type the email you will use in [[AccountSetup.email]].
3. Type a password in [[AccountSetup.password]] and again in [[AccountSetup.confirmPassword]].
4. Click [[AccountSetup.submit]].

![A new account: email and password](fig:account-setup)

The page shows [[AccountSetup.successTitle]]. Click [[AccountSetup.signInNow]].
{: .result}

A link for someone who already has a password opens [[Reset.title]] instead, with [[Reset.usernameLabel]] filled in.

1. Type a new password in [[Reset.passwordLabel]] and again in [[Reset.confirmPasswordLabel]].
2. Click [[Reset.submit]], then [[Reset.continueToLogin]].

> [!TIP]
> Let your browser or password manager save the username together with the new password. The page fills in the username for exactly that reason.

During [first-run setup](#setup) these links are not emailed. The technical administrator copies each person's link. Afterwards a club admin or the LTF can send it again. See [Club admins](#club-admins).

## Verifying your email {#verify-email}

If the sign-in page says your email isn't verified yet, open the verification email and click its link. No email? Click [[Auth.verifyLink]] under the sign-in button, type your email address and click [[Verify.submit]].

## Forgotten password {#forgotten-password}

On the sign-in page, click [[Auth.forgotPassword]]. [[Auth.forgotTitle]] asks for the email on the account. Click [[Auth.forgotSubmit]]. If that address is known, a reset link is sent. The reply is the same either way, so the page does not reveal whether an account exists.

No email? Ask your club admin or the LTF. On the club-admins list the row menu offers [[accessSendInvite]] when that person has not chosen a password yet, or [[accessSendReset]] when they already have one. If the message cannot be sent, the link is shown on screen as [[adminResetLink]]. The technical administrator can also use [[Ops.sendReset]] in the ops console.

## Privacy and your data {#privacy}

This page is where you manage your own consent and your data. It is not in the menu, so you open it by its address.
{: .lead}

1. Sign in.
2. In the browser's address bar, replace everything after the app's address with `/en/settings/privacy`, `/fr/settings/privacy`, `/de/settings/privacy`, or `/lb/settings/privacy`, and press Enter.

![The privacy page {small}](fig:privacy)

The page <span class="ui">Privacy &amp; GDPR</span> has three controls:

- <span class="ui">I consent to data processing.</span> – tick or clear the box. The change is saved at once.
- <span class="ui">Export my data</span> – shows your data on the page, under <span class="ui">Export preview</span>: your sign-in details and, if the sign-in is linked to a member, that member's name, grade and club, the licenses, the license and grade history, and the photo details. The page shows the data. It does not save a file.
- <span class="ui">Delete my data</span> – deletes your sign-in.

> [!WARNING]
> <span class="ui">Delete my data</span> does not ask you to confirm.
>
> Your sign-in is deleted at once, and you are signed out. If it is linked to a member, the profile photo goes, the notes on the grade history are cleared, and the private addresses on that member are removed. An administrator who deletes that sign-in removes the same private addresses. An address that belongs to someone else, such as a parent stored as a contact, stays. An invoice already sent keeps the address that was printed on it. The member record and the licenses stay with the club.

> [!NOTE]
> This page is being reviewed. For now its text is in English only, also when you use the app in French, German, or Luxembourgish.

## The screen at a glance {#screen}

Every page has the same frame: the menu on the left, a bar across the top and the work area in the middle.

![The club overview with the main parts of the screen](fig:shell)

<div class="legend" markdown="1">
1. **Menu**. It stays in place while you move between pages. Groups include [[Common.navGroupClub]], [[Common.navGroupClubManagement]], [[Common.navGroupCompetition]] and [[Common.navGroupCalendar]]. Federation pages use [[Common.navGroupLtfManagement]]. You only see what your role and your club's modules allow.
2. **Club control** – opens a small panel, [[Common.selectedClubLabel]]. When the list is long, type in [[Common.clubSearchPlaceholder]]. Every page then shows the club you pick.
3. [[Common.noticesLabel]] – the envelope. A number on it means something is waiting. See [Notices](#notices).
4. [[Common.help]] – opens help for the page you are on.
5. [[Common.headerMore]] – your name and role, [[Common.languageLabel]], [[Auth.mfaSecurity]], [[Common.themeLabel]] and [[Common.signOut]].
6. [[Common.sidebarCollapse]] – makes the menu narrow to give tables more room. The app version is shown next to it.
7. [[navSettings]] stays pinned at the bottom of the menu for club admins, LTF Admin, LTF Finance and the technical console.
</div>

Editing a record opens beside the list. The list stays where it is. On a list, the actions for one row are in [[Common.rowActionsLabel]]. Click a column heading to sort.

[[Common.headerMore]] holds [[Common.themeLabel]]: [[Common.themeLight]], [[Common.themeDark]] or [[Common.themeSystem]]. The public pages stay black and red. Inside, this choice sets the light or dark display, including the welcome line.

## Notices {#notices}

The envelope in the header is [[Common.noticesLabel]]. Open it to see what is waiting. If nothing is waiting, it says [[Common.noticesEmpty]]. The list follows the role you have open. Changing role or club reloads it.

- A **club admin** sees only the club currently selected: photos waiting for review, médico-sportif reminders, membership-fee reminders, a module that was switched off, with the reason, and a billed-license cancellation that Finance approved or declined. A fee reminder opens [[navBilling]].
- **LTF Admin** sees photo reviews from every club, médico-sportif reminders for competing athletes only, and a billed-license cancellation that Finance approved or declined. Club fee reminders stay with the club.
- **LTF Finance** sees finance items, each opening the matching finance page. A paid order whose license should already be active, and is still pending, is a warning. The orders list names why that license could not be activated. A license paid for a later year is shown as information, not as a warning. A pending request to cancel billed licenses opens that request. See [License cancellations](#ltf-cancellations).

![Notices for the club admin](fig:notices-club)



> [!TIP]
> On a phone, open the menu from the top left.

## Roles: who can do what {#roles}

Your {{role}} decides which menu you see. One sign-in can include more than one role, for example club admin of your club and LTF admin. When it does, the header shows [[Common.deskSwitcherLabel]]. Open it and choose the role you want. A role marked [[Common.deskViewOnly]] can open its lists. Save, delete and import stay off, and the control says [[Common.deskViewOnlyAction]]. With only one role, the header just shows that role.

[[Common.openOpsConsole]] in the header opens the technical console and selects that role. [[Common.deskSwitcherLabel]] lists it as [[Common.roleSuperuser]], next to your other roles. Choosing a club, LTF or finance role opens that role. [[Common.openFederationDashboard]] stays only when that list cannot already open the federation overview.

![The role list, open on the technical console](fig:ops-desks)

<div class="legend" markdown="1">
1. [[Common.deskSwitcherLabel]] – the [[Common.roleSuperuser]] row is the technical console. The other rows are your other roles.
</div>

LTF admin, LTF finance, club admin and the technical console ask you to set up an authenticator app. For the first 14 days a notice reminds you. After that the role stays closed until you do.

The language menu offers English, Français, Deutsch, and Lëtzebuergesch. English is the default.

| Role on screen | Typical person | Main work |
|---|---|---|
| [[Common.roleCoach]] | coach | sees the training week, takes the roll, sees the calendar |
| [[Common.roleClubAdmin]] | president, secretary, treasurer, volunteer | runs the club: members, licenses, money, training, shop |
| [[Common.roleLtfAdmin]] | federation office | clubs, licenses, cards, transfers, national team, federation calendar |
| [[Common.roleLtfFinance]] | federation treasurer | federation orders, invoices, payments, books |
| [[Common.roleSuperuser]] | technical administrator | which parts of the app each club may use, and the sign-ins |

> [!NOTE]
> **Parents do not sign in.** A member aged 16 or over can sign in after a club admin or the LTF creates the sign-in. Nothing is emailed until you send the link yourself. The club keeps the data and answers questions.

What each club role sees in the club menu:

| Page | Coach | Club admin |
|---|---|---|
| [[navTraining]] | yes ¹ | yes |
| [[navTeams]] | when the competition module is on | when the competition module is on |
| [[Events.calendarTitle]] | yes | yes |
| [[navOverview]], [[navMembers]], [[navData]], [[navLicenses]], [[navPrintJobs]], [[navTransfers]], [[navPromotion]] | – ² | yes |
| [[navFinance]], [[navFamilies]], [[navShop]] | – | yes |
| [[navClubAdmins]], [[navSettings]] | – | yes |
{: .matrix}

¹ Coaches see the week, take the roll and choose who taught the class. The timetable, holidays, rates and promotion rules are for club admins. ² These pages appear in a coach's menu but are not set up for coaches yet. A coach who is also a club admin uses them as a club admin.

> [!NOTE]
> Recording payments is even stricter: it needs a current committee office. See [Who may record payments](#payment-permission).

## Modules: why some menus are missing {#modules}

The LTF turns parts of the app on for each club. This manual calls those parts {{Modules}}.

- **Club management** adds [[navFinance]], [[navFamilies]], [[navTraining]], [[navPromotion]] and [[navShop]] under [[Common.navGroupClubManagement]].
- **Event calendar** adds [[Events.calendarTitle]] under [[Common.navGroupCalendar]].
- [[moduleCompetition]] adds [[navTeams]] under [[Common.navGroupCompetition]]. See [Teams and competition](#club-teams).

With none of these on, you still have the [[Common.navGroupClub]] pages: members, licenses, printing and transfers. Ask the LTF if a page you need is missing.

The LTF sets a yearly price for club management, competition, the event calendar, and for bundles of those modules. An unpaid invoice does not turn a module off. Club admins can read the estimate on the club profile and order a module from [[navModules]]. See [Club modules](#club-modules) and [Club fees](#club-fees).

A bundle is two or more of those modules at one price. If a module in the bundle is already on, the bundle shows [[moduleOrderBlocked]] and you cannot order it again.

When Ops or LTF Admin switches a module off, every modules screen shows [[ClubAdmin.moduleSwitchedOff]], even if a purchase still has a later end date. Switching off needs a [[Ops.modulesSwitchOffReason]]. The club sees that reason and a notice until the module is on again.

## Club modules {#club-modules}

Open [[navModules]] to see what is on, order a module or a bundle, and read a switched-off reason. The module switches on when its invoice is paid. [[navSettings]] › [[clubSettingsModulesTab]] shows [[modulePricesTitle]], the estimate for this club.

![Club modules](fig:club-modules)

![A bundle that cannot be ordered again](fig:module-order)

<div class="legend" markdown="1">
1. [[moduleStatusOn]] – a module that is already on.
2. [[moduleOrderBlocked]] – a bundle that overlaps a module already on. You cannot order it again.
</div>

# Coaches {#coaches}

<p class="roles"><span class="chip">Coach</span></p>

A club admin makes you a coach in [[navSettings]] › [[clubSettingsTrainersTab]]. You then get a sign-in that shows [[Common.roleCoach]].

> [!NOTE]
> The coach role is still being built. This chapter describes what works for coaches today: the training week, the roll and the calendar. When the competition module is on, coaches also open [[navTeams]] (see [Teams and competition](#club-teams)). More coach features are planned.

## Your week {#coach-week}

Open [[navTraining]]. The tab [[trainingThisWeek]] lists every class of the week with its status and coaches.

![A coach's training week](fig:coach-week)

## Taking the roll {#roll}

Do this during or right after the class. It takes less than a minute.
{: .lead}

![Taking the roll for a class](fig:roll)

<div class="legend" markdown="1">
1. [[trainingSessionCoaches]] – add or remove the coaches who actually taught.
2. Age filters such as [[trainingAge_all]] – they only shorten the list; every active member may attend.
3. [[trainingOnTheRoll]] – the students marked present.
4. [[trainingMarkShown]] – ticks everyone in the current list in one go.
5. [[trainingSaveRoll]]
6. [[trainingAddStudents]] – search for anyone else who came.
</div>

1. In [[navTraining]] › [[trainingThisWeek]], click [[trainingOpenRoll]] next to the class.
2. The usual students are already on the roll. Click a name to take it off if that student was absent.
3. Under [[trainingAddStudents]], tick anyone else who came. Search by name if the list is long.
4. Check [[trainingSessionCoaches]].
5. Click [[trainingSaveRoll]].

The class now shows as [[trainingStatus_held]] and its hours count towards each student's next belt (see [Promotion](#promotion)) and towards coach pay.
{: .result}

> [!TIP]
> Take the roll on a phone at the side of the mat. The page is made for small screens.

## Calendar for coaches {#coach-calendar}

Coaches see public club events and also [[calendarVisibility_internal]] ones, so the club can share coach meetings with its coaches and admins only. See [Calendar](#calendar).

# Club admin: members and licenses {#club-members}

<p class="roles"><span class="chip">Club admin</span></p>

## Club overview {#club-overview}

[[navOverview]] is your start page. It opens with [[Home.welcomeLead]] and your first name. [[Home.welcomeAttention]] lists what needs you, or [[Home.welcomeAllClear]] when nothing does. The page also counts members, licenses and open invoices. [[Home.welcomeAttention]] lists what is waiting, and each line opens the right page.

![The club overview](fig:club-overview)

<div class="legend" markdown="1">
1. [[refreshAction]] – reloads the numbers.
2. [[Home.welcomeAttention]] – when it says [[Home.welcomeAllClear]], nothing is waiting.
</div>

## The members list {#members-list}

[[navMembers]] lists everyone in your club.

![The members list](fig:members-list)

<div class="legend" markdown="1">
1. Search by name.
2. [[Common.filterGroupStatus]] – [[filterActiveTitle]], [[filterInactiveTitle]], or [[filterAllTitle]]. The number is how many filters in that group are on.
3. [[Common.filterGroupUser]]
4. [[Common.filterGroupPerson]] – the team filter when competition is on.
5. The [[membersMenuLabel]] menu: create or import members.
6. [[Common.rowActionsLabel]] – [[editAction]] or [[deleteAction]] for this row. [[editAction]] opens beside the list.
</div>

![The members menu: create or import](fig:members-menu)

The [[sexLabel]] column is a small ♂ or ♀. Click a column heading to sort. [[membersMenuLabel]] and the row menu open as small panels.

A small trophy after a name is [[Common.competingBadge]]: the member is marked as competing. The heart-pulse mark is [[Common.medicoBadge]]. It shows the result as a colour, not as a written diagnosis. It appears as soon as a result is stored, even when the member is not marked as competing. A competing member with no result, or with a result that is no longer current, still shows the outline mark. The LTF members list uses the same two marks.

Search stays on the page. The other filters open from [[Common.filterGroupStatus]], [[Common.filterGroupUser]] and [[Common.filterGroupPerson]].

[[Common.filterGroupUser]] is [[accountFilterNone]], [[accountFilterPending]], [[accountFilterActive]] or [[accountFilterDisabled]]. On the LTF list, [[Common.filterGroupPerson]] is [[LtfAdmin.staffFilterAll]], [[LtfAdmin.staffFilterClub]] or [[LtfAdmin.staffFilterStaff]]. On the club list, [[Common.filterGroupPerson]] is the team filter when competition is on, including [[teamsFilterNone]]. [[Common.resetFilters]] puts the filters back to the usual start.

A tick stays when you search, filter or change page, until you [[clearSelection]] or finish the action. [[selectedMembersCountLabel|count=2]] includes rows that are not on this page. The same ticks stay on the club and LTF member lists, the club and LTF license lists, the LTF clubs list, the technical console's users, parked members, and club billing.

You can show 50, 150, 300 or all rows. License tables have an [[expiresLabel]] column. A date within 30 days is a warning. A date already past is muted.

Click a name to open the member. The [[Common.batchActionsLabel]] menu works on all ticked members at once:

![Actions for selected members](fig:members-actions)

<div class="legend" markdown="1">
1. [[actionOrderLicense]] – see [Ordering licenses](#order-licences).
2. [[actionChangeStatus]] – make members active or inactive.
</div>

A club admin creates a sign-in for the club's own members with [[createUserAccounts]]. An LTF admin can do it for every member, including someone with no club.

[[accountConfirm]] says what will be created and who is skipped. [[accountNoEmailSent]] There is no sign-in under 16. Save a missing date of birth first. Inactive members are skipped.

When the sign-ins exist, a file of first-sign-in links is saved. [[accountFileWarning]] Linking a sign-in that already exists does not make that file. The members list and the member card show [[accountBadgeNone]], [[accountBadgePending]], [[accountBadgeActive]] or [[accountBadgeDisabled]].

> [!WARNING]
> Prefer making a member **inactive** to deleting. An inactive member keeps their history. The app refuses to delete a member while an open invoice, an active license, a pending transfer, or a print job still in progress is attached. When delete is allowed, the member record goes; invoices already sent keep the name that was printed on them.

## Joining the club {#join}

People can ask to join without a sign-in. In [[navSettings]] › [[clubSettingsMembersTab]], open [[clubSettingsOnboardingTab]]. Turn on [[onboardingPublicLink]], save, and copy [[onboardingLinkLabel]] or download the QR code. You can also send a personal invite. The first step asks for the language. The form asks who is joining, the social security number, publication choices, and a signature. The signed form waits under [[navDocuments]]. Approve it there. A membership fee can be chosen then or later.

![The public join page](fig:join)

![Enrolment forms waiting for a decision](fig:documents)

## Adding a member {#add-member}

1. In [[navMembers]], open [[membersMenuLabel]] and click [[createMember]]. The form opens beside the list. The list stays where it is.
2. Fill in [[firstNameLabel]], [[lastNameLabel]], [[sexLabel]] and [[dobLabel]].
3. Choose the [[ltfLicensePrefixLabel]]. The LTF license number itself is created automatically when you save. Fill in [[Import.wtLicenseLabel]] only if the athlete already has a World Taekwondo license.
4. Set the belt grade after saving, on the [[memberGradesTab]] tab.
5. Click [[createMember]].

![Creating a member](fig:member-new)

## Importing club data from a file {#import}

Use this when your club starts with the app, or to add or refresh members, licenses and grades together.
{: .lead}

[[navData]] has two tabs: [[dataExportTab]] downloads the club lists, and [[dataImportTab]] brings a file back in. Open [[dataImportTab]]. You can bookmark that tab, or send the link to another club admin.

The import has four steps: [[dataImportStep_file]], [[dataImportStep_map]], [[dataImportStep_review]] and [[dataImportStep_done]].

1. Under [[dataImportDatasets]], tick the lists you want: [[dataImportSheet_members]], [[dataImportSheet_licences]] and [[dataImportSheet_grades]]. When club management is on, you can also tick [[dataEmails]], [[dataContacts]] and [[dataFamilies]].
2. Click [[dataImportTemplateXlsx]] or [[dataImportTemplateCsv]]. The template holds only the lists you ticked. [[dataImportTemplateHint]]
3. Fill the file: one row per person or record, one column per field. Keep the heading row.
4. Click [[dataImportDropFile]], or drop the file on that box. [[dataImportReplaceFile]] chooses another file. [[dataImportRemoveFile]] clears it.
5. If the file is a CSV and more than one list is ticked, choose [[dataImportCsvTarget]] so the app knows which list the file belongs to.
6. Click [[dataImportUpload]].

![Choose the lists and upload the file](fig:import)

If an Excel sheet name is not recognised, [[dataImportAssignSheets]] lets you match it to a list, or choose [[dataImportSkipSheet]]. Then click [[dataImportContinue]].

On [[dataImportStep_map]], each column of your file sits beside [[dataImportSampleValues]] from the first rows, so you can see what the column holds. Pick the matching [[dataImportTargetField]]. A field marked with a star is required. The page warns you with [[dataImportMissingRequired|fields=Last name]] or [[dataImportDuplicateTarget]] until every required field is mapped once. Type a [[dataImportMappingName]] and click [[dataImportSaveMapping]] to reuse that mapping later from [[dataImportSavedList]]. When a date could be read as day-month or month-day, choose [[dataImportDateFormat]]. Dates written with hyphens, and belt names such as `1. Dan`, are read and stored in the usual form.

On a list that belongs to a member — [[dataImportSheet_licences]], [[dataImportSheet_grades]], [[dataImportSheet_emails]], [[dataImportSheet_phones]], [[dataImportSheet_addresses]], [[dataImportSheet_contacts]] or [[dataImportSheet_family_members]] — map the member column to one of [[dataImportField_member_ref]], [[dataImportField_ltf_licenseid]] or [[dataImportField_wt_licenseid]]. [[dataImportField_member_ref]] looks up the LTF license ID first, then the WT license ID, so an older file still works. Map only one of those three. The page says [[dataImportMissingMemberRef]] until one is mapped, and [[dataImportMemberRefConflict]] if more than one is mapped.

![Map each column, with sample values](fig:import-map)

Click [[dataImportCheck]]. Nothing is saved yet. The page says [[dataImportNothingSaved]]

On [[dataImportStep_review]], each row is [[dataImportStatusCreate]], [[dataImportStatusUpdate]], [[dataImportStatusSkip]] or [[dataImportStatusError]]. An update shows the stored value, then the new value. A large file shows only the first rows, with errors and possible duplicates first ([[dataImportPreviewTruncated]]). [[dataImportApplyUpdate]] and [[dataImportApplySkip]] set every matching duplicate at once, including rows that are not on screen.

A [[dataImportSheet_grades]] or [[dataImportSheet_licences]] row whose member is not in the club and not in this file is shown at once as [[dataImportStatusError]]: [[dataImportCode_unknown_member]]. Nothing is saved yet.

During [[dataImportStep_review]], a Luxembourg address is checked against the official street list. When one clear match is found, the street, town or postal code is corrected and the page says [[dataImportCode_caclr_corrected]]. The entered spelling and the official spelling are both shown. Click [[dataImportKeepAddress]] to keep the spelling from the file. When the match is unclear, the row is a warning: [[dataImportCode_caclr_unmatched]], with suggested addresses you can click. An address whose country is not Luxembourg is left as entered.

Sex must be M or F. Words such as Male, Female, Homme, Femme, Männlich and Weiblich are stored as M or F. Any other value is refused: [[dataImportCode_bad_sex]]

If some rows have errors, click [[dataImportDownloadErrors]] to save those rows, fix the file, or tick [[dataImportSkipErrors|count=1]] to import the valid rows anyway.

![Review the rows before anything is saved](fig:import-review)

Click the import button. [[dataImportStep_done]] shows [[dataImportProgress|done=2;total=3]] while the file is saved. When the import finishes, all four steps are marked complete. A green banner says [[dataImportFinished]] and shows [[dataImportResultCounts|created=1;updated=1;skipped=1;errors=0]]. If some rows were not saved, the banner is a warning and says [[dataImportFinishedPartial]].

![The finished import](fig:import-done)

> [!NOTE]
> [[dataImportWhichScreen]] [[Import.importMembers]] stays in [[membersMenuLabel]] on [[navMembers]] for a simple list of people. This is the club's own import, for a club that already uses the app. The federation's first import of every club is a different page, [First-run setup](#setup), and only the technical administrator sees it. Empty cells never wipe a value that is already stored.

## The member record {#member-record}

A member's page has six tabs.

![A member's page](fig:member-detail)

<div class="legend" markdown="1">
1. [[memberOverviewTab]] – name, birth date, license numbers, belt.
2. [[memberClubRecordTab]] – what only the club needs (below).
3. [[memberCurrentLicensesTab]] – this year's license and its card preview.
4. [[memberLicenseHistoryTab]]
5. [[memberGradesTab]]
6. [[memberClubMovementsTab]] – transfers between clubs.
7. [[editAction]] – opens the overview form. It sits in the row menu.
8. [[downloadStatementAction]] – a PDF of the member's invoices and payments.
</div>

If the athlete is on the national team, the overview shows [[nationalTeamBadge]] with the squad and the season. You cannot change it here. The club also sees the coach name and role for that squad. The private staff file stays with the LTF. See [National team](#national-team).

When the competition module is on, the overview also shows [[teamsCardTitle]] and [[gearTitle]]. Height and weight are recorded on the team sheet, not as a tab here. See [Height and weight](#height-weight) and [Equipment sizes](#equipment).

When the member is marked as competing, the overview shows [[Common.competingBadge]]. [[Common.medicoBadge]] appears as soon as a result is stored, including when the member is not marked as competing. A competing member with no current result still shows the outline badge.

### The club record {#club-record}

[[memberClubRecordTab]] holds the details the club needs for daily life. Everything is optional; fill in what you use.

![The club record](fig:member-record)

<div class="legend" markdown="1">
1. [[ClubMgmt.paysLicenseFee]] – clear this for a member who should not pay the club's license fee.
2. [[ClubMgmt.memberFeeLabel]] – which membership fee is charged; [[ClubMgmt.memberFeeDefault]] if left alone.
3. [[ClubMgmt.deliveryLabel]] – [[ClubMgmt.deliveryEmail]], [[ClubMgmt.deliveryPost]] or [[ClubMgmt.deliveryHand]].
4. [[ClubMgmt.contacts]] – parents, guardians, emergency contacts.
</div>

It also contains [[ClubMgmt.ssn]], [[ClubMgmt.joinedAt]], two nationalities, [[ClubMgmt.emails]], [[ClubMgmt.phones]], [[ClubMgmt.addresses]] and [[ClubMgmt.mediaConsent]]. The social security number is hidden until you click [[Verification.showNumber]]. After a card check the number and the name are locked; see [Checking the identity card](#card-check). Click [[ClubMgmt.saveRecord]] when you are done.

Under the club record, the médico-sportif panel lets you tick [[Common.isCompeting]] and store a result with [[Common.medicoEnterManually]]. See [Médico-sportif](#medico).

## Checking the identity card {#card-check}

On the club record, [[Verification.verifyMember]] starts a card check. The number stays hidden until you click [[Verification.showNumber]]. The phone reads the name, the date of birth and the social security number. The picture is not kept. When the check matches, the page says [[Verification.verifiedTitle]] and those fields lock. [[Verification.back]] is the next step. Unlock stays closed until someone asks to correct the fields and enters a reason.

## Médico-sportif {#medico}

Open [[navSettings]] › [[clubSettingsMedicoTab]]. Upload the club list with [[Common.medicoListFile]]. The file is read and then discarded. The preview shows the matched member and a colour.

![The club médico-sportif list](fig:medico)

On the member page, open [[memberClubRecordTab]]. The médico-sportif panel sits under the club record. Tick [[Common.isCompeting]] when the member takes part in competitions. Store a result with [[Common.medicoEnterManually]]: the examination date, the re-exam year and the result. The result is shown only as a colour.

![The médico-sportif panel on a member](fig:medico-panel)

<div class="legend" markdown="1">
1. [[Common.isCompeting]] – marks the member as competing.
2. [[Common.competingBadge]] – the blue trophy, shown while the member is marked as competing.
3. [[Common.medicoBadge]] – the result as a colour, not as a written diagnosis.
</div>

A member marked as competing, aged 7 to 50, is told that the examination is needed for a competition license. If a current result is already stored, turning [[Common.isCompeting]] on does not send that email and does not open a notice. Saving a current result closes any open examination notice.

The email greets the member by name. For a member under 18, it goes to the guardian, greets the guardian by name and names the child. Each language section links to the Guichet.lu médico-sportif page. The Luxembourgish section uses the French page.

[[Common.medicoBadge]] appears as soon as a result is stored, even when the member is not marked as competing. A competing member with no result, or with a result that is no longer current, still shows the outline badge. [[Common.competingBadge]] appears whenever the member is marked as competing. The same marks appear on the club and LTF member lists, the member overview, the médico-sportif panel and a member's own page.

For an address in Luxembourg, type a street or a postcode and pick a suggestion. The list is the official Luxembourg address register. Choosing one fills [[ClubMgmt.street]], [[ClubMgmt.houseNumber]], [[ClubMgmt.postalCode]] and [[ClubMgmt.locality]] as separate fields. The street box keeps only the street name. A house number may include a letter, for example 12A.

Tick [[ClubMgmt.useForInvoice]] on the address that should receive invoices. [[ClubMgmt.oneInvoiceAddressHint]]

> [!TIP]
> For a child, add the parent under [[ClubMgmt.contacts]] and tick [[ClubMgmt.alsoForFamily|name=the family]] to reuse the same parent for brothers and sisters.

### A member's photo {#member-photo}

The photo is printed on the license card, so a good photo saves a reprint.

1. Open the member and click [[photoChangeButton]].
2. Drop a picture into the box, click [[photoSelectFileButton]], or click [[photoCameraButton]] and then [[photoCameraCaptureButton]].
3. Use [[photoZoomLabel]] and drag the picture until the face fills the 8:10 frame. The [[photoPreviewTitle]] shows the result.
4. [[photoRemoveBackgroundButton]] is already ticked. The background is removed for you, and the colour under [[photoBackgroundColorLabel]] is set by the federation. Untick the box to keep the original background. A bar shows the progress. You can still save the photo if removal fails.
5. Wait until the face check says the photo can be saved. It looks for one person, facing the camera. If the check cannot run, you can still save. The club admin and LTF Admin both review the photo in [[Common.noticesLabel]].
6. Tick [[photoConsentLabel]].
7. Click [[photoSaveButton]].

![The photo editor, with background removal already ticked](fig:member-photo)

> [!TIP]
> A plain wall, good light and a straight look into the camera give the best result. JPEG, PNG and HEIC photos up to 10 MB are accepted.

## Ordering licenses {#order-licences}

Every athlete needs a yearly LTF {{license}}. You order licenses for several members at once; the LTF then invoices your club.
{: .lead}

1. In [[navMembers]], tick the members who need a license.
2. Open [[Common.batchActionsLabel]] and click [[actionOrderLicense]].
3. Choose the [[yearLabel]]. Depending on federation policy you can order for this year or pre-order for next year.
4. Under [[orderLicenseAvailableTypesTitle]], click a license type marked [[orderLicenseStatusAvailable]].
5. Check [[orderLicenseReviewTitle]]. Members who already have this license are listed under [[orderLicenseAlreadyLicensedTitle]]; click [[orderLicenseResolveDuplicatesAction]] or [[orderLicenseResolveBlockedAction]] if needed.
6. Click the button that creates the order for the year you chose.

The page shows [[orderLicenseSuccessTitle]]. The licenses are [[statusPending]] until the LTF has received your payment and activated them.
{: .result}

![Ordering licenses for two members](fig:order-licenses)

> [!NOTE]
> A license type you cannot choose shows why, for example [[orderLicenseUnavailableReasonWindow]] or [[orderLicenseUnavailableReasonNoPrice]]. Ordering windows and prices are set by the LTF.

A member cannot hold, or have ordered, two overlapping licenses in the same group for the same period. An archived type still counts: an archived Semi license still blocks an Annual license for the same period. When a member is listed under [[orderLicenseAlreadyLicensedTitle]], the review names the other license. Types in different groups can both be held, for example a recreational license and a competition license. The federation sets the group on each license type.

The order and its invoice appear under [[navFinance]] › [[navOrders]] and [[navInvoices]]. On those lists, and on [[navPayments]], search stays on the page. [[Common.filterGroupStatus]] opens as a small panel. On the club lists, [[financeLedgerLabel]] opens the same way. [[Common.resetFilters]] puts them back to all. Those lists do not tick rows. Pay the federation invoice as explained in [Paying the LTF](#pay-ltf).

![Invoices: Status and Accounting open as panels](fig:invoices)

<div class="legend" markdown="1">
1. [[Common.filterGroupStatus]]
2. [[financeLedgerLabel]]
</div>

## The licenses list {#licences}

[[navLicenses]] shows every license of the club, with [[filterActiveTitle]], [[filterPendingTitle]] or [[filterExpiredTitle]]. Search by member, year or status. Click a column heading to sort.

The [[expiresLabel]] column uses the same dates as the rest of the app. A date within 30 days is a warning. A date already past is muted. Ticks on this list stay when you search, filter or change page.

On the federation's own license list, edit sits in the row menu, and the form opens beside the list. A billed license cannot be deleted there. See [Members, licenses and transfers](#ltf-licences) and [Cancelling a billed license](#cancel-licence).

![The licenses list](fig:licences)

## Cancelling a billed license {#cancel-licence}

A license that is already on an LTF invoice stays on that invoice. You cannot delete it. Ask Finance to cancel it and to credit the billed line.
{: .lead}

1. Open [[navLicenses]]. Tick one or more billed licenses, or open [[Common.rowActionsLabel]] on one billed row.
2. Open [[Common.batchActionsLabel]] if you ticked rows, then click [[Common.cancellationRequestAction]].
3. Check the invoices in the window. Licenses on the same invoice are grouped together. Enter a [[Common.cancellationReasonLabel]].
4. Click [[Common.cancellationSendToFinance]].

The page says the request is waiting for Finance. Each chosen license shows [[Common.cancellationRequestedBadge]]. That license cannot be activated, and you cannot send a second request for it. After Finance credits it, the list shows [[Common.cancellationCreditedBadge]]. If Finance declines, the license stays as it was, and [[Common.noticesLabel]] tells you.
{: .result}

![Requesting cancellation and credit for billed licenses](fig:license-cancel-request)

> [!NOTE]
> Club Admin can ask only for the club currently selected. A license that is not on an issued or paid LTF invoice cannot be sent. Finance issues one partial credit note per invoice. The original invoice is not rewritten. See [License cancellations](#ltf-cancellations).

## Printing license cards {#print-cards}

[[navPrinting]] lists the club's card print jobs. The same section also opens [[navPrinterProfiles]], where the shift for a printer is stored.

1. Open [[navPrinting]].
2. Open the row menu. When a job shows [[printJobStatusSucceeded]], click [[printJobPreviewPdfAction]] to open the PDF, or [[printJobDownloadPdfAction]] to save `license-cards_<club>_<job>_<date>.pdf`. Print the file at 100 % (no “fit to page”).
3. The same menu holds [[printJobExecuteAction]], [[printJobRetryAction]] and [[printJobCancelAction]]. [[deleteAction]] is last. Confirm to remove a draft, a job that succeeded, a job that failed, or a job you cancelled. If the job is still waiting or still printing, cancel it before you delete it.

![Print jobs](fig:print-jobs)

> [!TIP]
> If the card sits a few millimetres off the page, ask the LTF for a printer profile with the right shift. Do not change the card design to compensate.

## Transfers between clubs {#transfers}

A member who moves to another club is **sent** by the old club and **accepted** by the new one. The license and history move with the member.
{: .lead}

To send a member to another club:
{: .proc}

1. Open [[navTransfers]].
2. Click the member in the left column, then click the destination club on the right. Type in the search boxes to find them faster.
3. Enter a [[transferFeeAmountLabel]] if your club charges one, or leave it at 0 for a free transfer, and add a note.
4. Click [[transferSendRequest]].

![Choosing a member and the new club](fig:transfers)

![The transfer fee, before the request is sent](fig:transfer-request)

To answer a request from another club:
{: .proc}

1. Open [[navTransfers]]. Incoming requests are listed under [[transferInboxTitle]] › [[transferIncomingLabel]].
2. Click the request. Read the messages; write one with [[transferSendMessage]] if you have a question.
3. Click [[transferAcceptAction]] or [[transferRejectAction]].

![Answering an incoming transfer](fig:transfers-in)

<div class="legend" markdown="1">
1. Write a message to the other club.
2. [[transferSendMessage]]
3. [[transferAcceptAction]]
4. [[transferRejectAction]]
</div>

> [!NOTE]
> The sending club can cancel its own request until the other club has answered. Only clubs that have a club admin can receive transfers.

# Club admin: money {#club-money}

<p class="roles"><span class="chip">Club admin</span><span class="chip">Club management module</span></p>

Under [[navFinance]] you find the club's books. The tabs across the top are: [[navOrders]], [[navInvoices]], [[navCreditNotes]], [[navPayments]], [[navBilling]], [[navMembershipFees]], [[navIncome]], [[navExpenses]], [[navBank]], [[navReports]] and [[navSubsidies]].

> [!NOTE]
> The club's books contain two kinds of invoices: **LTF invoices** (licenses your club buys from the federation) and **club invoices** (membership fees and shop sales you bill to your members). The [[financeLedgerLabel]] filter on [[navInvoices]] switches between them.

## Who may record payments {#payment-permission}

{{Payment}} and other changes to the club's books need a **current committee office**: [[paymentsRecordDenied]] Make sure the committee is up to date in [[navSettings]] › [[clubSettingsCommitteeTab]] (see [Committee](#committee)).

## Families and rebates {#families}

A {{family}} groups members who live together so they get one invoice and family rebates.

1. Open [[navFamilies]]. Type a [[familyName]] and click [[createFamily]].
2. Open the family and add the members **in rebate order**: rank 1 pays full price, rank 2 gets the second-member rebate, and so on.
3. Under [[receivesTheBill]], choose who receives the bill, or click [[addParentOrGuardian]] for a parent who is not a member.
4. Choose the [[deliveryLabel]]. [[billToDeliveryAuto]] is a safe default.

![Families](fig:families)

Use [[familyInvoicePreview]] to check the amounts before you bill.

## Membership fees {#fees}

[[navMembershipFees]] is the price list. Set it up once; it carries over to the next year.

1. Under [[membershipFee]], type a [[feeName]] (for example “Adults”) and an [[feeAmount]], then click [[saveFee]]. Add one fee per kind of dues, such as children, adults, family.
2. When a price changes, do **not** create a new fee: open the fee, enter the new amount and [[priceFrom]] date and click [[saveNewPrice]].
3. Under [[licenseFeeTitle]], set the amount you charge members for their LTF license, or leave 0.00.
4. Under [[billingsTitle]], click [[addBilling]] only if you bill the membership fee more than once a year (for example a spring bill). Then choose under [[licenseFeeBilling]] which bill carries the license fee – see [When the license fee is charged](#license-fee-season).
5. Under [[rebateRules]], click [[addRebate]] for rank 2, 3… Choose [[rebateKindPercent]] or [[rebateKindAmount]]. Tick [[rebateAppliesToLater]] so that every further child gets the same rebate.

![Membership fees](fig:fees)

> [!NOTE]
> The license fee is added once per member and season, on the bill chosen under [[licenseFeeBilling]]. Family rebates never reduce it.

## Billing the year {#billing}

Once fees and families are ready, billing the whole club takes a few clicks.
{: .lead}

![Membership billing](fig:billing)

<div class="legend" markdown="1">
1. The [[navBilling]] tab.
2. [[billingYear]] and, if your club bills more than once, the billing.
3. [[printPackAction]] – a PDF of all invoices to post or hand over.
4. [[reviewIssueAction]]
5. [[selectReady]]
6. Status filter.
</div>

1. Open [[navFinance]] › [[navBilling]] and choose the [[billingYear]].
2. Look for households marked [[billingBlocked]]. The reason is shown in the row: usually [[chooseBillRecipient]] (for a child) or a missing membership fee. Fix them in [[navFamilies]] or [[navMembershipFees]].
3. Click [[selectReady]].
4. Click [[reviewIssueAction]], check the totals in the confirmation and click [[issueInvoicesAction]].
5. Email invoices are sent at once. For the rest, click [[printPackAction]] and print the PDF. The total in the email is the same total as on the PDF. A paid invoice says the amount paid. An invoice that is not paid says the amount due. A reminder states the amount still due.

The households now show [[billingInvoiced]]. They turn [[billingPaid]] when you record the payment.
{: .result}

> [!NOTE]
> A member with a fee of 0.00 gets a bill of 0.00 marked paid, as proof of membership. This does not replace an LTF license.

## When the license fee is charged {#license-fee-season}

The Taekwondo season runs from September to September, like the Luxembourg school year. The {{license fee}} is normally charged with the **first bill of the season**. In the app, however, billings are counted per calendar year ([[billingYear]]), so the first bill of the season is not always [[billingInstallmentNumber|sequence=1]].
{: .lead}

- **One bill a year** (usually in autumn): it opens the season and carries the license fee. There is nothing to set.
- **Two bills a year**: the spring bill covers the second half of the running season, and the autumn bill opens the new season. The autumn bill is then the **second** bill of the calendar or financial year, and it is the one that should carry the license fee.

Example: a club bills in February and in October 2026.

| Bill | In the app | Season | License fee? |
|---|---|---|---|
| February 2026 | [[billingInstallmentNumber|sequence=1]], label “Spring” | second half of 2025/26 | no – already charged in October 2025 |
| October 2026 | [[billingInstallmentNumber|sequence=2]], label “Autumn” | start of 2026/27 | yes |

To set this up:
{: .proc}

1. Open [[navFinance]] › [[navMembershipFees]] and pick the [[billingYear]] under [[billingsTitle]].
2. Click [[addBilling]] and enter a [[billingLabel]] for the new bill, for example “Autumn”.
3. Under [[licenseFeeBilling]], choose [[billingInstallmentNumber|sequence=2]].

> [!NOTE]
> The app describes this rule in two places. [[navBilling]] says the license fee is added “on each member's first bill”; [[navMembershipFees]] says “on the billing chosen for that year”. Both mean the same bill: the one chosen under [[licenseFeeBilling]], which is the first bill of the season. A member who joins after that billing has started pays the license fee on the next bill. Invoices already issued stay as they are.

## Recording a payment {#record-payment}

1. Open [[navFinance]] › [[navInvoices]] and click [[recordPaymentButton]] next to the invoice.
2. Check the [[paymentDateLabel]]. It defaults to today.
3. [[paymentReferenceLabel]] is pre-filled with the invoice number, so it matches the bank transfer.
4. Choose the [[paymentMethodLabel]] and click [[recordPaymentButton]].

![Recording a payment](fig:record-payment)

> [!TIP]
> Ask parents to put the invoice number in the transfer communication. It makes bank matching (below) almost automatic.

## Cancelling an invoice, credit notes and refunds {#invoice-cancel}

On a club invoice, [[cancelInvoice]] stops that bill. A credit note reduces what is still owed. If the invoice was paid by card, a card refund can be started from the invoice. If the card provider does not confirm, the screen says so and you can try the same refund again or record a manual refund. Money that moves outside the app is recorded with [[refundRecord]].

[[navCreditNotes]] lists the credit notes on this club's member invoices. Search, filter by refund status or date, download the PDF, and export the current list as CSV.

## Paying the LTF {#pay-ltf}

LTF invoices for your license orders are in [[navInvoices]] with the [[financeLedgerLabel]] filter set to LTF.

Pay by bank transfer and put the invoice number in the communication. LTF Finance records the payment and activates the licenses.

Or pay by card. On an issued LTF invoice that still has an amount open, open the row menu or the invoice and click [[Common.payNow]]. You leave this app for the card company's page. That page shows one line for this LTF invoice, with the invoice number and the amount still open, and the fields for the card. Confirm the payment there. You come back to this app, the licenses are activated, and the page reads [[Checkout.successTitle]].

![Pay now, in the row menu of an LTF invoice](fig:pay-now)

If you use the card company's back link and do not pay, you return here and the page reads [[Checkout.cancelTitle]]. Nothing is charged and the licenses stay as they were. A club invoice sent to a member is not paid on this page. A member's sign-in does not open this card payment.

![Payment cancelled, with the way back to the club](fig:checkout-return)

On both pages, the button under the title is the way back. It names the role you left:

- [[Checkout.returnClub]] – the usual label when a club admin started from the club's invoices
- [[Checkout.returnLtf]]
- [[Checkout.returnFinance]]
- [[Checkout.returnMember]]
- [[Checkout.returnOps]]

Club invoices that you send to your own members are not paid with this button. Record those yourself. See [Recording a payment](#record-payment).

> [!NOTE]
> If the card page does not open, the screen says [[Common.paymentFailed]]. The invoice is unchanged. Pay it by bank transfer.

## Other income and expenses {#income-expenses}

- [[navIncome]]: click [[recordIncomeAction]] for subsidies, donations, sponsoring and other income. Attach a [[receiptLabel]] if you have one.
- [[navExpenses]]: the page for the club's own expenses. Its subtitle reads [[LtfFinance.clubExpensesSubtitle]] Click [[recordExpenseAction]]. The form confirms that the expense goes to your club's accounts, not the federation's: [[LtfFinance.clubExpenseFormSubtitle]] Fill in [[expenseDateLabel]], [[expenseCategoryLabel]], [[expenseDescriptionLabel]], [[expensePayeeLabel]] and [[expenseAmountLabel]]. Tick [[expenseAlreadyPaidLabel]] if the money has left the account and choose the [[paymentMethodLabel]]. You can attach a [[receiptLabel]] (PDF or image).

Wrong entry? Open it and use [[voidIncomeAction]] or [[voidExpenseAction]]. Voided entries stay visible for the auditors.

## Bank reconciliation {#bank}

[[navBank]] compares your bank statement with the books. No bank connection is used: you upload a file.

1. Download a CSV or CAMT.053 statement from your online banking.
2. In [[navBank]], click under [[bankFileLabel]] to choose the file, then click [[importStatementAction]].
3. Open the statement. Match each line to a payment, income or expense, or mark bank-only items such as fees as ignored.

![Bank reconciliation](fig:bank)

## Reports for the general assembly {#reports}

[[navReports]] prepares the income statement, the cash movement and a budget comparison for a [[reportYearLabel]]. Enter the [[openingCashTitle]] once per year and click [[saveOpeningCashAction]]. [[exportExcelAction]] downloads everything as a spreadsheet for the auditors.

![Financial reports](fig:reports)

## Subsidies {#subsidies}

[[navSubsidies]] prepares the yearly MyGuichet file for the ministry and fills extraordinary grant forms. The app does not send anything: you still file the application yourself.
{: .lead}

![The subsidies page](fig:subsidies)

1. Choose the [[subsidiesYear]]. The default filing deadline is 30 September.
2. Work through [[subsidiesChecklist]] until every point is green.
3. Upload the [[subsidiesRibFile]].
4. Under [[subsidiesCoaches]], set each coach's [[subsidiesEqf]] and upload the diploma. Coaches are appointed in [[navSettings]] › [[clubSettingsTrainersTab]].
5. Download the [[subsidiesTrainingList]] and the [[subsidiesTrainersList]]. The president or a delegated committee member certifies them.
6. Under [[subsidiesYouth]], type each child's national number and export the [[subsidiesExportYouth]].
7. Copy the [[subsidiesEffectifs]] table into MyGuichet.
8. After filing, record [[subsidiesSubmittedOn]], and later [[subsidiesPaidOn]] and [[subsidiesPaidAmount]]. The next time a president, vice president, treasurer or secretary opens the page, the amount is added to club income.

The scores are calculated as follows:

| Score | Rule used by the app |
|---|---|
| [[subsidiesVolunteerPoints]] | fewer than 50 licensed members: 150 · 50 to 200: 300 · more than 200: 500 |
| [[subsidiesCoachPoints]] | per coach, by qualification: EQF 1 and 2 = 20 · EQF 2 bis and 3 = 40 · EQF 4 = 60 · EQF 5 and 6 = 100 |
| [[subsidiesQualite]] | €150 per licensed athlete under 16 |

For trips to a championship or an international cup, use [[subsidiesExtraordinary]]: choose the [[subsidiesKind]], add athletes and officials, enter travel, stay and entry costs, click [[subsidiesCreateCase]] and then [[subsidiesDownloadForm]].

An official must be an adult with a license for that year. [[subsidiesOfficialsAdults]] The list offers the members who hold a license for the year, and only the adults among them can be officials. Saving a person who has no license for the year is refused.

![Officials on an extraordinary grant: licensed adults only](fig:subsidies-officials)

<div class="legend" markdown="1">
1. [[subsidiesOfficials]]
2. [[subsidiesOfficialsAdults]]
</div>

# Club admin: training and promotion {#club-training}

<p class="roles"><span class="chip">Club admin</span><span class="chip">Coach</span><span class="chip">Club management module</span></p>

[[navTraining]] has six tabs: [[trainingThisWeek]], [[trainingMonth]], [[trainingYear]], [[trainingTimetable]], [[trainingHolidays]] and [[trainingCoachHours]].

## The week {#training-week}

![The training week](fig:training-week)

<div class="legend" markdown="1">
1. The training tabs.
2. [[trainingAddSession]] – for a class on a school holiday or any extra date.
3. [[trainingOpenRoll]] – see [Taking the roll](#roll).
4. [[trainingCancel]] – for example when the hall is closed. Club admins only.
</div>

## Setting up the timetable {#timetable}

Do this once at the start of the season. Each class then repeats every week until the end date.
{: .lead}

1. Open [[trainingTimetable]].
2. Under [[trainingAddClass]], enter [[trainingClassName]], [[trainingAudience]], [[trainingWeekday]], [[trainingStarts]] and [[trainingEnds]], and the season [[subsidiesFrom]] / [[subsidiesTo]]. Choose the training venue from club settings. The place is optional. A class saved earlier with only a place name keeps that name.
3. Keep [[trainingSkipPublic]] and [[trainingSkipSchool]] ticked if the club pauses then.
4. Tick [[trainingCountsUnder16]] for classes that belong on the Qualité+ training list.
5. Choose the [[trainingUsualCoaches]] and the [[trainingRegulars]]. The regulars are pre-selected on every roll.
6. Click [[trainingAddClass]].

![Adding a weekly class](fig:timetable)

## Holidays {#holidays}

[[trainingHolidays]] lists Luxembourg's [[trainingPublicHolidays]] for the year. Add your [[trainingSchoolHolidays]] with [[trainingAddHoliday]]. Classes that skip holidays are left out automatically on those days.

![Public and school holidays](fig:holidays)

## Month and year views {#month-year}

[[trainingMonth]] shows the classes as a calendar; [[trainingYear]] shows one mark per class over the whole season. Open a day to take the roll.

![The month view](fig:month)

## Coach pay {#coach-pay}

[[trainingCoachHours]] adds up what each coach is owed.

1. Set [[trainingPayFrequency]] and the paydays, then click [[trainingSavePaydays]].
2. Under [[trainingPayRateTitle]], choose for each coach [[trainingBasisHourly]] or [[trainingBasisUnit]], enter the [[trainingRateColumn]] and click [[trainingSaveRate]].
3. Under [[trainingOutingsTitle]], add a row for a tournament, fuel or a hotel the club pays.

![Coach pay](fig:coach-pay)

> [!NOTE]
> Only held classes (roll saved) are paid. Every coach listed on a class gets that class in full.

## Promotion rules and belt tests {#promotion}

[[navPromotion]] says how many training hours a student needs before the next grade. Hours are counted from the student's last grade.
{: .lead}

![Promotion rules](fig:promotion)

To set a rule:
{: .proc}

1. Choose the [[trainingNextGrade]].
2. Enter the [[trainingRequiredHours]].
3. Under [[trainingHoursCount]], choose [[trainingHoursAll]] or one kind of class.
4. Click [[trainingSaveRule]].

To run a belt test:
{: .proc}

1. Under [[trainingBeltTests]], enter the name and [[trainingDate]] and click [[trainingAddBeltTest]].
2. Click [[trainingOpenTest]]. Candidates show their [[trainingHoursSoFar]] and whether they are [[trainingReady]] or [[trainingShort]].
3. On the day, click [[trainingPass]] or [[trainingFail]] for each candidate.

A pass records the new grade on the member's [[memberGradesTab]] tab.
{: .result}

![A belt test](fig:belt-test)

# Club admin: teams and competition {#club-teams}

<p class="roles"><span class="chip">Club admin</span><span class="chip">Coach</span><span class="chip">Competition module</span></p>

[[navTeams]] appears under [[Common.navGroupCompetition]] when the LTF has switched on [[moduleCompetition]]. A member can be on more than one team. Coaches can open these pages. The clothing list and the electronic-gear switches are for club admins.

## Teams {#teams}

![The teams list](fig:teams)

1. Open [[navTeams]] and click [[teamsAdd]]. The form opens beside the list.
2. Enter [[teamsName]]. Choose [[teamsDisciplineKyorugi]] or [[teamsDisciplinePoomsae]]. Click [[teamsSave]].
3. Open the team. [[teamsManageAction]] adds and removes people. Each person is [[teamRoleAthlete]] or [[teamRoleCoach]]. Coaches are listed first.
4. On the sheet, open [[teamCompetition]]. Enter [[teamCompetitionDate]] and [[teamCompetitionName]], then click [[teamCompetitionAdd]]. Age classes use that date's year. [[teamCompetitionRemove]] clears the date, the name and the category set. The squad, the weights and the pairs stay.
5. [[teamWeighIn]] records a weight for the whole squad on one date. A blank weight is skipped. [[teamExportCsv]] and [[teamExportPdf]] download the sheet.
6. For poomsae, [[teamGroupsTitle]] builds pairs and teams of three.
7. [[teamDuplicateAction]] copies the current squad onto a new team. Height and weight stay on each person.
8. [[teamHistory]] opens [[teamHistoryTitle]]: who was on the squad on the date you pick, and who was added or removed.

On [[navMembers]], [[teamsFilterNone]] lists members who are not on a team.

![The team sheet](fig:team-roster)

![Quick weigh-in for the squad](fig:team-weigh-in)

## Height and weight {#height-weight}

On the team sheet, expand a person and open [[heightWeightTitle]]. Click [[heightWeightAdd]] and record a dated weight, a height, or both. [[heightWeightHint]] They are not printed on the license card.

![Height and weight on the team sheet](fig:height-weight)

## Equipment sizes {#equipment}

Sizes are kept in three groups: [[gearProtectors]], [[gearEgear]] and [[gearClothingOther]]. On the member's overview, [[gearTitle]] leads to [[gearEdit]]. The same summary is on the team sheet.

The club decides which clothes it orders. Open [[navSettings]] › [[clubSettingsEquipmentTab]]. Under [[clothingSizesTitle]], click [[clothingAdd]] and enter the sizes you actually buy. [[clothingSizesHint]]

Under [[egearBrandsTitle]], switch [[gearDaedo]] or [[gearKpnp]] off if the club does not use that brand. [[egearBrandsHint]]

![Clothing sizes and electronic-gear brands](fig:equipment)

# Club admin: the club shop {#shop}

<p class="roles"><span class="chip">Club admin</span><span class="chip">Club management module</span></p>

[[navShop]] sells doboks, belts and protectors at the club desk. It has three tabs: [[shopTabSell]], [[shopTabItems]] and [[shopTabSales]].

## Adding an item {#shop-item}

1. Open [[shopTabItems]] and click [[shopAddItem]].
2. Tap [[shopPhoto]] to take a photo with your phone.
3. Enter [[shopItemName]], [[shopCategory]], [[shopPurchasePrice]] and [[shopSalePrice]].
4. Tick [[shopTrackStock]] if you want the app to stop selling when the shelf is empty.
5. Click [[saveItem]].
6. Under [[shopSizes]], add each size with its own prices and the number [[shopOnShelfNow]]. [[shopWarnBelow]] flags low stock.

![Editing an item with sizes](fig:shop-item)

When a box of goods arrives, open the item and use [[shopGoodsArrived]]. Then [[shopPrintStickersNext]] prints QR stickers on Avery Zweckform L7121-25 sheets.

## Selling at the desk {#shop-sell}

![The desk sale](fig:shop-sell)

<div class="legend" markdown="1">
1. Shop tabs.
2. [[shopScanCamera]] – scan the QR sticker on the item.
3. [[shopBasket]]
</div>

1. Open [[shopTabSell]]. Scan the sticker or tap the item and its size.
2. Under [[shopSoldTo]], search the member, or choose [[shopWalkIn]].
3. Choose [[shopPayCash]], [[shopPayCard]], [[shopPayOther]] or [[shopPayLater]].
4. Click [[shopCompleteSale]].

Unpaid sales wait in [[shopTabSales]] until you click [[shopMarkPaidCash]] or [[shopMarkPaidCard]].

## Counting stock {#shop-count}

Before a stock count, click [[shopPrintCountSheet]] on [[shopTabItems]] and then [[shopTakeCountSheet]]. Tick the printed sheet against the cupboard. [[shopPrintCatalogue]] prints a price list for the notice board.

# Calendar {#calendar}

<p class="roles"><span class="chip">All roles</span><span class="chip">Event calendar module</span></p>

The calendar is shared by the LTF and all clubs. Each event decides who can see it.
{: .lead}

![The calendar](fig:calendar)

<div class="legend" markdown="1">
1. [[Events.calendarNew]]
2. [[Events.calendarPrevMonth]]
3. [[Events.calendarNextMonth]]
4. In the menu, the number counts upcoming events; [[Events.calendarNavNew]] means there are events you have not opened yet.
</div>

## Creating an event {#new-event}

1. Click [[Events.calendarNew]].
2. Enter [[Events.calendarFieldTitle]], [[Events.calendarFieldStart]] and [[Events.calendarFieldEnd]] (or tick [[Events.calendarAllDay]]), [[Events.calendarFieldVenue]] and [[Events.calendarFieldAddress]].
3. Choose the [[Events.calendarFieldKind]]: [[Events.calendarKind_calendar]], [[Events.calendarKind_kyorugi]] or [[Events.calendarKind_poomsae]].
4. Under [[Events.calendarFieldVisibility]], choose who sees it (table below).
5. Click [[Events.calendarSave]].

![A new club event](fig:event-form)

<div class="legend" markdown="1">
1. [[Events.calendarFieldVisibility]] – the description under each choice tells you exactly who will see the event.
</div>

| Choice | Club event: who sees it | LTF event: who sees it |
|---|---|---|
| [[Events.calendarVisibility_public]] | members, admins and coaches of this club, plus LTF Admin | everyone signed in |
| [[Events.calendarVisibility_internal]] | this club's admins and coaches | LTF Admin, LTF Finance, club admins and coaches |
| [[Events.calendarVisibility_private]] | this club's admins only | LTF Admins only |
| [[Events.calendarVisibility_shared]] | LTF and every club's admins and coaches, plus this club's members | LTF and every club's admins and coaches |
| [[Events.calendarVisibility_presidents]] | – | LTF Admins and the current president of each club ticked under [[Events.calendarAudienceClubs]] |

> [!NOTE]
> The descriptions on screen also mention members. A member sees an event only with a sign-in, and only when the choice includes members. See [Roles](#roles).

> [!TIP]
> Planning a club tournament? Use [[Events.calendarVisibility_shared]] so other clubs see the date early and avoid clashes.

## Reminders {#reminders}

Open an event, choose a date in [[Events.calendarReminderOn]] and click [[Events.calendarReminderSave]]. On that day a reminder pops up when you are in the app. Click [[Events.calendarReminderSnooze]] or [[Events.calendarReminderGotIt]]. [[Events.calendarReminderClear]] removes it.

# Club admin: club profile, committee and admins {#club-settings}

<p class="roles"><span class="chip">Club admin</span></p>

[[navSettings]] stays pinned at the bottom of the club menu. The tabs include [[clubSettingsProfileTab]], [[clubSettingsAdminsTab]], [[clubSettingsTrainersTab]], [[clubSettingsCommitteeTab]] when club management is on, [[clubSettingsMembersTab]], [[clubSettingsPrintersTab]], [[clubSettingsMedicoTab]] when that feature is on, [[clubSettingsModulesTab]], [[clubSettingsFinanceTab]] when club management is on, and [[clubSettingsFeaturesTab]]. When the competition module is on, [[clubSettingsEquipmentTab]] is a further tab. See [Equipment sizes](#equipment).

![Club profile](fig:club-profile)

<div class="legend" markdown="1">
1. [[clubSettingsProfileTab]] – address, email, website and language.
2. [[clubSettingsTrainersTab]]
3. [[clubSettingsCommitteeTab]]
4. [[clubSettingsMembersTab]] – onboarding, publication consent and membership fees.
</div>

## Profile {#profile-tab}

Keep the [[clubEmailLabel]], [[clubWebsiteLabel]] and [[clubLanguageLabel]] correct. The LTF writes to you in that language. [[clubLanguageLabel]] can be English, Français, Deutsch, or Lëtzebuergesch. [[clubLanguageHint]] Every outgoing email is stacked in four languages, Luxembourgish first, then English, German and French. PDFs and other documents use the language chosen for that person, otherwise this language, otherwise English. French says licence. German says Lizenz. In German the income statement is Gewinn- und Verlustrechnung. The official subsidy lists stay in French. The club IBAN is kept with the payment methods on the Finance tab.

Set [[federationLabel]] to [[federationWt]] or [[federationItf]]. Enter the [[rcsNumberLabel]] when the club has one, for example B123456. [[headOfficeLabel]] is the registered office, not a training hall. It uses the same Luxembourg address lookup as a member address: street, number, postcode and locality stay separate. See [The club record](#club-record).

[[TrainingVenues.title]] lists the halls where the club trains. Click [[TrainingVenues.addVenue]], enter a name and an address, and save. A venue is not the head office.

[[modulePricesTitle]] shows what the federation charges this club for each module. The amount is an estimate. You can read it even when a module is off. You cannot change the price here. A minimum that is not higher than a flat price is not shown. The price you pay is the same.

Under [[Common.logoSectionTitle]], upload the logos used on invoices, cards and screens. After you choose a file, the page shows a preview. While it loads, it says [[Common.logoPreviewLoading]].

Click [[saveClub]].

## Coaches {#coaches-tab}

1. Open [[clubSettingsTrainersTab]].
2. Click a member on the left, then click the [[trainersDropColumn]] box on the right.
3. If the member has no email yet, enter one in [[trainerEmailPlaceholder]] and click [[trainerAdd]]. The coach receives a welcome email to set a password.
4. Tick [[trainerQualite]] for coaches who belong in the Qualité+ file.

![Coaches](fig:club-coaches)

> [!NOTE]
> Coaches must be active adult members of your own club. [[trainerRemove]] removes the coach role; the person stays a member.

## Committee {#committee}

The committee decides who may record payments, and its president receives meetings for club presidents.

1. Open [[clubSettingsCommitteeTab]]. If needed, click [[createCommittee]].
2. Under [[committeeOffices]], choose an office such as President, enter [[committeeStart]] and click [[addMandate]].
3. Click the office, then click the member who holds it.

![The club committee](fig:committee)

To correct an office that already has a holder, open the row menu and click [[committeeEditTerm]]. The panel is [[committeeEditTitle]]. The person field already shows the current holder, family name then given name, even when that person is not on the first page of members. Saving without a change keeps that person. A new office still starts empty, on [[committeeNeedMember]].

![Edit office, with the current holder already filled in](fig:committee-edit)

<div class="legend" markdown="1">
1. [[committeeColumnPerson]] – family name, then given name. The current holder is already filled in.
</div>

To hand an office to the next person, open [[committeeHistoryTitle]]. In the row menu click [[committeeReplaceTerm]]. The panel is [[committeeReplaceTitle]]. Choose the new person and the date of the election. [[committeeReplaceHint]] Click [[committeeSaveTerm]].

To close an office without naming a successor, use [[committeeEndTerm]]. [[committeeEndHint]]

The federation committee page works the same way. LTF Admin opens it from [[LtfAdmin.navCommittee]]. Handing over a federation office can search every adult, including someone with no club. People under 18 and inactive members are left out.

Linking a sign-in to a member who already holds a federation office opens the federation roles that office includes. In the usual setup, President gets LTF Admin in full and LTF Finance as view only, and Treasurer the other way round. Changing or clearing that sign-in moves or closes those roles. Someone still waiting to be placed in a club gets no federation role. An inactive member still gets the roles the setup allows. A contact needs a sign-in before a federation role is linked. A club office does not open a federation role.

> [!WARNING]
> When the treasurer changes, update the committee **before** the next payment run. Without a current office nobody in the club can record payments.

## Publication consent {#consent}

Open [[clubSettingsMembersTab]], then [[clubSettingsPublicationTab]]. The grid has one choice for [[ClubMgmt.mediaSocial]], one for [[ClubMgmt.webpage]] and one for [[ClubMgmt.printMedia]]. Each tick is saved immediately. Before posting photos, tick the channels and download [[publicationPdfList]] to get the list of members who must not be shown.

## Features {#features}

Open [[navSettings]] › [[clubSettingsFeaturesTab]]. Turn a feature off to hide it and stop its actions. Existing records stay. The menu and the buttons change at once, without a reload. LTF Admin has the same kind of tab on the federation [[LtfAdmin.navSettings]] page.

![Club features](fig:club-features)

## Club admins {#club-admins}

[[navClubAdmins]] decides who runs the club in the app.

1. Open [[navClubAdmins]]. Click your club on the right to list its members.
2. Click a member, then click the club again.
3. If the member has no sign-in yet, enter an email under [[adminEmailTitle]]. A welcome email is sent. The invited person sets an email and a password on [Your first password](#first-password).

![Club admins](fig:club-admins)

Under [[adminsCurrentTitle]] you can remove someone who should no longer administer the club. [[adminsLicensedOnly]] limits the list to members with a valid license.

The row menu can send the link again: [[accessSendInvite]] if that person has not chosen a password yet, or [[accessSendReset]] if they have. You can also copy the link. The same actions are on the LTF's club-admins page. See [Clubs and club admins](#ltf-clubs).

# The club year at a glance {#club-year}

A checklist for the busy volunteer. Each line links to the section that explains it.
{: .lead}

| When | Task | Section |
|---|---|---|
| Summer | Update committee, coaches, club profile | [Committee](#committee) |
| Before the season | Timetable, holidays, promotion rules | [Timetable](#timetable) |
| Before a competition | Team sheet, weigh-in, equipment sizes | [Teams](#teams) |
| September | Fees and family rebates | [Membership fees](#fees) |
| September | Order licenses for all athletes | [Ordering licenses](#order-licences) |
| September | Pay the LTF invoice | [Paying the LTF](#pay-ltf) |
| Once paid | Print license cards | [Printing cards](#print-cards) |
| By 30 September | Subsidy file | [Subsidies](#subsidies) |
| October | Bill membership fees | [Billing](#billing) |
| Every class | Take the roll | [Taking the roll](#roll) |
| Monthly | Record payments, import the bank statement | [Bank](#bank) |
| Before a grading | Belt test | [Promotion](#promotion) |
| Year end | Reports for the general assembly | [Reports](#reports) |

# LTF Admin {#ltf-admin}

<p class="roles"><span class="chip">LTF Admin</span></p>

The federation menu, under [[Common.navGroupLtfManagement]], contains [[LtfAdmin.navOverview]], [[LtfAdmin.navClubs]], [[LtfAdmin.navModulePurchases]], [[LtfAdmin.navMemberTransfers]], [[LtfAdmin.navMembers]], [[LtfAdmin.navParkedMembers]], [[LtfAdmin.navNationalTeam]], [[LtfAdmin.navLicenses]], [[LtfAdmin.navLicenseCards]] and [[LtfAdmin.navPrinting]], plus [[LtfAdmin.navCalendar]]. [[LtfAdmin.navSettings]] stays pinned at the bottom and holds club admins, the committee, printer profiles, the federation profile and [[LtfAdmin.ltfSettingsFeaturesTab]].

The envelope [[Common.noticesLabel]] shows photo reviews from every club, and médico-sportif reminders for competing athletes. Club fee reminders do not appear here. See [Notices](#notices).

![Notices for LTF Admin](fig:notices-ltf)

## Federation overview {#ltf-overview}

The overview counts clubs, members and licenses. It also lists what needs you: clubs without an admin, transfers that still have a fee, and members waiting for a license.

![The LTF overview](fig:ltf-overview)

## Clubs and club admins {#ltf-clubs}

[[LtfAdmin.navClubs]] lists all clubs. Open a club to edit its details, upload its logos (for invoices, printing and screens) and see its members.

![All clubs](fig:ltf-clubs)

![A club seen by the LTF](fig:ltf-club)

On the club's page, set [[LtfAdmin.federationLabel]] to [[LtfAdmin.federationWt]] or [[LtfAdmin.federationItf]], and the [[LtfAdmin.rcsNumberLabel]] when you have one (for example B123456). [[LtfAdmin.headOfficeLabel]] uses the Luxembourg address lookup. [[TrainingVenues.title]] lists training halls and is not the head office. The same fields are on the club's own [Profile](#profile-tab).

After you upload a logo, the page shows a preview. While it loads, it says [[Common.logoPreviewLoading]].

[[LtfAdmin.navClubAdmins]] works like the club page described in [Club admins](#club-admins), but for every club. The row menu sends a link again: [[accessSendInvite]] or [[accessCopyInvite]] when the person has not chosen a password yet, and [[accessSendReset]] or [[accessCopyReset]] when they have. Copying does not need an email address. Sending does. Each invitation link works once. See [Your first password](#first-password).

![Club admins for every club](fig:ltf-club-admins)

## Members, licenses and transfers {#ltf-licences}

- [[LtfAdmin.navMembers]] and [[LtfAdmin.navLicenses]] show all clubs at once. Use the club panel at the top to narrow the list. Click a column heading to sort. On the license list, [[editAction]] is in [[Common.rowActionsLabel]], and edit opens beside the list. [[deleteAction]] stays in that menu only when the license is not on an order and not on a print job. A billed federation license stays on its invoice. Tick one or more billed licenses, or open the row menu, and click [[Common.cancellationRequestAction]]. Enter a [[Common.cancellationReasonLabel]] and click [[Common.cancellationSendToFinance]]. Licenses on the same invoice become one Finance request. A waiting license shows [[Common.cancellationRequestedBadge]], cannot be activated, and cannot be requested again. If you also hold LTF Finance, the same window offers [[Common.cancellationApproveNow]]. Creating a license by hand follows the same overlap rule as a club order: a member cannot receive a second license that overlaps another license in the same group, including a license whose type was archived. On the members list, a small trophy after the name is [[Common.competingBadge]]. The heart-pulse mark is [[Common.medicoBadge]]. See [Médico-sportif](#medico) and [License cancellations](#ltf-cancellations).
- Filter members with [[LtfAdmin.staffFilterStaff]] to see federation staff. A person with no club is shown as [[LtfAdmin.noClub]]. [[LtfAdmin.staffAddAction]] opens beside the list. Leave the club on [[LtfAdmin.staffNoClubOption]] to license them as LTF staff, with no club order and no club invoice. [[LtfAdmin.staffIssueAction]] issues the license for the year you choose. The current year is active at once. A past staff license expires like a club license and then shows as expired.
- [[LtfAdmin.navParkedMembers]] lists people saved during an import until you assign a club and a sex, or delete the row. They are not in a club list, a license, a card, a team or a count. See [First-run setup](#setup).
- [[LtfAdmin.navMemberTransfers]] lists recent club changes, transfers with a fee and possible {{club tourists}} – members who changed club unusually often.

![Parked members waiting for a club](fig:parked-members)

![Federation transfers](fig:ltf-transfers)

## License cards {#ltf-cards}

[[LtfAdmin.navLicenseCards]] holds the card templates. Open a template in the designer to place the photo, name, grade, license number and QR code. The row menu also sets the default, saves a copy, exports or deletes the template. Publish a version and set it as the default: club admins print with it. [[LtfAdmin.navPrinting]] groups [[LtfAdmin.navLicenseCardPrintJobs]] and [[LtfAdmin.navPrinterProfiles]] the same way as in the club. Print jobs lists every club's jobs. Preview, save and delete are in the row menu. Printer profiles store how far a known printer shifts the card.

![The card designer](fig:designer)

![Print jobs from every club](fig:ltf-print-jobs)

## National team {#national-team}

[[LtfAdmin.navNationalTeam]] is the federation's page for the squads. LTF Admin can change it. LTF Finance can open the same page and only read it. Clubs do not open this page. On a club member they see [[nationalTeamBadge]], the squad, the season, and the coach name and role. The private staff file stays here.

The page has three parts: [[LtfAdmin.nationalTeamTabSelections]], [[LtfAdmin.nationalTeamTabStaff]] and [[LtfAdmin.nationalTeamTabLevels]]. Filters use [[LtfAdmin.nationalTeamSeason]], [[LtfAdmin.nationalTeamSquad]] and [[LtfAdmin.nationalTeamClub]]. Forms open beside the list.

![The national team](fig:national-team)

**Selections.** [[LtfAdmin.nationalTeamAddSquad]] adds a squad. [[LtfAdmin.nationalTeamAddSquadHint]] [[LtfAdmin.nationalTeamAddSelection]] adds an athlete from a club for the season. Set [[LtfAdmin.nationalTeamAgeClass]]. The classes include [[LtfAdmin.nationalTeamAgePupils]] and [[LtfAdmin.nationalTeamAgeMinimes]], which are regional and not World Taekwondo divisions, plus [[LtfAdmin.nationalTeamAgeCadet]], [[LtfAdmin.nationalTeamAgeJunior]] and [[LtfAdmin.nationalTeamAgeSenior]]. [[LtfAdmin.nationalTeamWeight]] may be left empty. Status is recorded as [[LtfAdmin.nationalTeamLevel]], [[LtfAdmin.nationalTeamCosl]] and [[LtfAdmin.nationalTeamSupport]] (Sportlycée or SSEA).

**Staff.** Open [[LtfAdmin.nationalTeamTabStaff]] and click [[LtfAdmin.nationalTeamStaffAdd]]. Roles include [[LtfAdmin.nationalTeamStaffNationalCoach]], [[LtfAdmin.nationalTeamStaffPhysiotherapist]] and [[LtfAdmin.nationalTeamStaffPhotographer]]. The name and the role are what a club is allowed to know. The private staff file stays on this page.

**Levels and season.** [[LtfAdmin.nationalTeamTabLevels]] holds the cadre levels and the season dates. [[LtfAdmin.nationalTeamSaveSeason]] stores the start and end. [[LtfAdmin.nationalTeamForbidOverlap]] keeps an athlete on one squad at a time.

## Federation settings {#ltf-settings}

[[LtfAdmin.navSettings]] holds the federation address, the [[clubTouristThresholdLabel]] and the import option [[importPrefixRewriteLabel]]. It also holds the federation's [[LtfAdmin.rcsNumberLabel]]. The address uses the Luxembourg lookup. [[LtfAdmin.federationOfficeHint]] The IBAN is shown here and is edited by LTF Finance. The [[LtfAdmin.ltfSettingsFeaturesTab]] tab turns federation features on or off. A feature that is off is hidden, and the records stay.

## Module purchases {#ltf-module-purchases}

[[LtfAdmin.navModulePurchases]] lists what each club bought. You can hold, extend or switch a purchase. Any override needs a reason. Switching a module off shows [[ClubAdmin.moduleSwitchedOff]] on the club screens, with that reason, until it is on again.

![Module purchases](fig:ltf-module-purchases)

![Federation settings](fig:ltf-settings)

# LTF Finance {#ltf-finance}

<p class="roles"><span class="chip">LTF Finance</span></p>

The finance menu contains [[LtfFinance.navOverview]], [[LtfFinance.navOrders]], [[LtfFinance.navModules]], [[LtfFinance.navInvoices]], [[LtfFinance.navCreditNotes]], [[LtfFinance.navLicenseCancellations]], [[LtfFinance.navManualInvoice]], [[LtfFinance.navPayments]], [[LtfFinance.navIncome]], [[LtfFinance.navExpenses]], [[LtfFinance.navBank]], [[LtfFinance.navReports]], [[LtfFinance.navAuditLog]] and [[LtfFinance.navNationalTeam]]. [[LtfFinance.navSettings]] stays pinned at the bottom and holds license prices, club fees, module fees and payment methods.

The envelope [[Common.noticesLabel]] lists finance items. Each line opens the matching finance page. A paid order whose license should already be active, and is still pending, is a warning. [[LtfFinance.navOrders]] then names the reason, for example that an active license of another type blocks it, or that the license year has ended. A license paid for a later year is shown as information. A pending cancellation request opens that request. See [Notices](#notices) and [License cancellations](#ltf-cancellations).

![Finance notices](fig:notices-finance)

![The finance overview](fig:fin-overview)

## License prices and ordering windows {#license-settings}

Open [[LtfFinance.navSettings]]. The licenses tabs include [[settingsTabLicenseTypes]], which defines each type and its [[currentYearWindowLabel]] and [[nextYearWindowLabel]], and [[settingsTabLicensePrices]], which stores prices with history: a new price applies from its [[priceEffectiveFromLabel]] date.

Click [[LtfFinance.createLicenseType]], or open a type from the list. Each type has an [[LtfFinance.licenseTypeExclusivityLabel]]. A new type starts as `primary`. Licenses in the same group cannot overlap for one member in the same period. Use a different group, such as recreational or competition, when both can be active together. Leave the field blank if this type does not exclude other types. An archived type still counts: an archived Semi license in the same group still blocks an Annual license for the same period. The same rule applies when a club checks who can be ordered, when a club places a batch order, when a single license is ordered, when LTF Admin creates a license by hand, and when a paid license is activated.

![License settings](fig:fin-settings)

![Creating a license type, with the exclusivity group](fig:license-type-form)

## Club fees {#club-fees}

[[settingsTabClubFees]] lists what the LTF charges clubs (affiliation, insurance…), [[clubFeeCadenceAnnual]], [[clubFeeCadencePerMember]], [[clubFeeCadencePerEvent]] or [[clubFeeCadenceOneOff]]. Open [[LtfFinance.navManualInvoice]], choose the [[clubFeeBillingYearLabel]], the fees and the clubs, and click the button that creates the invoices for that year. A club already invoiced for that year is skipped, so you can run it again safely. [[clubFeeBillingRecurringLabel]] repeats the billing monthly or yearly.

[[settingsTabModuleFees]] is the yearly price for [[moduleClubManagement]], [[moduleCompetition]], the event calendar, and bundles of those modules.

Click [[moduleFeeAdd]], choose the module, then [[moduleFeePricingFlat]] or [[moduleFeePricingPerMember]], and type the amount.

[[moduleFeeMinimumLabel]] is optional. The club pays at least that amount when the calculated price is lower. When that minimum is not higher than a flat price, [[modulePricesTitle]] on the club profile does not show it. The club still pays the same amount, and this page still shows the field.

A new price starts on the date you choose. Invoices already sent stay as they are. [[moduleFeeBillingHint]] Club admins can read the estimate on their profile. They cannot change it. An unpaid invoice does not turn the module off.

![Billing club fees](fig:fin-billing)

## Modules {#finance-modules}

[[LtfFinance.navModules]] lists each club module, the end date, the days left, the current price and any unpaid invoice. You can mark a bank transfer paid, grant a module without payment, or record a refund. A module that was switched off shows [[ClubAdmin.moduleSwitchedOff]] with the reason.

![Finance modules](fig:fin-modules)

## Invoices, payments and credit notes {#ltf-invoices}

1. Open [[LtfFinance.navInvoices]] and click an invoice.
2. When the club's transfer has arrived, click [[recordPaymentButton]]. Paid licenses become active.
3. To reduce what a club owes, enter a [[creditNoteAmountLabel]] and [[creditNoteReasonLabel]] and click [[addCreditNoteAction]]. A cancellation approved under [License cancellations](#ltf-cancellations) writes its own credit note. Do not add a second one for the same lines.
4. To chase an unpaid invoice, click [[sendReminderAction]]. [[lastRemindedAtLabel]] shows when you last did.

On a license invoice, the lines table has a [[Common.invoiceLineCredited]] column. After a cancellation is approved, that column names the credit note for each credited line. The credit-note number opens [[LtfFinance.navCreditNotes]].

[[LtfFinance.navCreditNotes]] lists every federation credit note, newest first. Search by credit-note number, invoice number, club or member. Filter by refund status or date. Download the PDF, export the current list as CSV, and open the original invoice. When the credit note came from a cancellation request, the row also opens that request.

The total in the email is the same total as on the PDF. A paid invoice says the amount paid. An invoice that is not paid says the amount due. That includes a license invoice marked paid in the same step as the email. A reminder states the amount still due, not the original total. The email itself is stacked in Luxembourgish, English, German and French. The PDF uses the language chosen for that person, otherwise the club language, otherwise English. See [Profile](#profile-tab).

On [[LtfFinance.navOrders]], [[LtfFinance.navInvoices]], and [[LtfFinance.navPayments]], search stays on the page and [[Common.filterGroupStatus]] opens as a small panel. [[Common.resetFilters]] returns it to all. Those lists do not tick rows. See [Ordering licenses](#order-licences).

![Federation invoices](fig:fin-invoice)

## License cancellations {#ltf-cancellations}

Club Admin and LTF Admin send billed licenses here when those licenses must be cancelled and credited. Requests are grouped by invoice, so several licenses on one invoice become one request.
{: .lead}

1. Open [[LtfFinance.navLicenseCancellations]], or open [[Common.noticesLabel]] and click the cancellation line. The list starts on [[LtfFinance.cancellationTabOpen]]. [[LtfFinance.cancellationTabApproved]], [[LtfFinance.cancellationTabDeclined]] and [[LtfFinance.filterAllTitle]] keep closed requests. The request page lists the invoice, the club, who asked, the reason, and each license.
2. Leave a tick on every license you will credit. Untick a license to leave it on the invoice.
3. Click [[LtfFinance.cancellationApproveAction]]. One partial credit note is issued on the original invoice, in one step, whether that invoice is still unpaid or already paid. The invoice itself is not rewritten. The approved licenses are revoked, with a history entry. The credit-note PDF lists the credited lines. A line already credited cannot be credited again.
4. To refuse, enter a [[LtfFinance.cancellationDeclineReasonLabel]] and click [[LtfFinance.cancellationDeclineAction]]. The licenses and the invoice stay as they are.

The requester sees the decision in [[Common.noticesLabel]]. After you approve or decline, the closed request stays on this list. Back opens the matching tab.
{: .result}

![Cancellation requests waiting for Finance](fig:fin-cancellations)

![A cancellation request, with approve and decline](fig:fin-cancellation)

## Federation books {#ltf-books}

[[LtfFinance.navIncome]], [[LtfFinance.navExpenses]], [[LtfFinance.navBank]] and [[LtfFinance.navReports]] work like the club pages in [Club admin: money](#club-money), for the federation's own accounts. [[LtfFinance.navAuditLog]] records who changed what.

![Federation reports](fig:fin-reports)

# Modules (technical administrator) {#ops}

<p class="roles"><span class="chip">Superuser</span></p>

The technical administrator opens the [[Common.openOpsConsole]]. [[navSettings]] stays pinned at the bottom of that menu. Under Modules, enter the code the LTF sent you and confirm it. Then choose the parts of the app each club may use. The list also names parts that have no pages yet, such as federation inventory and tournaments. You cannot turn those on. Turning a part on is separate from its price. Prices for club management, competition, the calendar and bundles are [module fees](#club-fees). An unpaid invoice does not turn the part off. Switching a module off asks for [[Ops.modulesSwitchOffReason]] and then shows [[ClubAdmin.moduleSwitchedOff]] with that reason.

![Ops – modules](fig:ops-modules)

## First-run setup {#setup}

[[Setup.title]] is for the technical administrator, once, before the federation works in the app. It is not the club import in [Importing club data](#import). It is hidden on the demonstration installation, and it locks when you finish.

Open the technical console. If setup is still open, the overview sends you to this page, and a bar at the top offers [[Setup.finishSetupBanner]]. [[Setup.welcomeBody]]

![First-run setup](fig:setup)

You bring in three files, in order. Nothing on this page sends an email, and email addresses in the files are ignored.

1. [[Setup.step_clubs]]. Upload the club export. A row named LTF is not created as a club. Federation (WT or ITF) is only a guess from the name: change it if it is wrong. An RCS number is optional; if you type one, use the form B123456. Click [[Setup.confirmClubs]].
2. [[Setup.step_members]]. Upload the member export. Match the columns, check the preview, then confirm. This is not the club import. Match the Member ID column to both the WT license id and the LTF license id. [[Import.autoMapButton]] does that. Leave Email unmatched. If [[importPrefixRewriteLabel]] is on, LUX- becomes LTF- on the LTF id only. Active or inactive follows the membership end year, not a separate column. This year or a later year, and a blank date, are [[Setup.active]]. An earlier year is [[Setup.inactive]], and the person is still imported. If the end date cannot be read, choose [[Setup.active]] or [[Setup.inactive]], or park the row. Do not guess.
3. Park a row when the club cell is empty, the club is not one you imported, or the end date cannot be read. Click [[Setup.parkRow]], or [[Setup.parkAllUnresolved]] for every row that can be parked. The status is [[Setup.statusParked]]. For an empty club cell, [[Setup.clubNotYet]] is a real choice and parks that person for later. [[Setup.ltfStaff]] is the choice when the person belongs to the federation rather than a club. You may confirm while parked rows remain. [[Setup.blockingTitle]] Click [[Setup.confirmMembers]].
4. [[Setup.step_admins]]. Upload the club-and-admin export. A ready row becomes a club admin linked to the member from the previous step. Click [[Setup.confirmAdmins]]. Nothing is emailed. [[Setup.copyLink]] copies one person's link. [[Setup.downloadLinks]] downloads them all.

[[Setup.linksOnce]]

> [!WARNING]
> [[Setup.downloadWarning]]

5. Click [[Setup.finish]]. [[Setup.doneIntro]] Send each club admin only their own link. They open [Your first password](#first-password).

Parked people are reviewed later under [[LtfAdmin.navParkedMembers]]. They stay out of club lists, licenses, cards, teams and counts until then.

# Questions and troubleshooting {#faq}

### I can't sign in.
Check the username (it is not always your email) and the password. If the page says your email isn't verified, see [Verifying your email](#verify-email). If you forgot your password, see [Forgotten password](#forgotten-password).

### Can members or parents sign in?
Parents cannot. A member aged 16 or over can sign in after a club admin or the LTF creates the sign-in. Nothing is emailed until you send the link. Younger members have no sign-in. The club keeps the data up to date. See [Roles](#roles). A member who can sign in sees [[Common.competingBadge]] and [[Common.medicoBadge]] on their own page.

### A menu item described here is missing.
Your role or your club's modules do not include it. See [Roles](#roles) and [Modules](#modules).

### I see the wrong club.
Open [[Common.selectedClubLabel]] at the top of the page. It is a small panel. Choose the club, or search with [[Common.clubSearchPlaceholder]] when the list is long. Every page then shows that club. See [The screen at a glance](#screen).

### “Only the president, vice president, treasurer…” appears when I record a payment.
You do not hold a current committee office. Ask the president to update the [Committee](#committee).

### A household is “Blocked” in billing.
Read the reason in the row. Usually a child needs a bill recipient (see [Families](#families)) or no membership fee is set (see [Membership fees](#fees)).

### I can't choose a license type when ordering.
The reason is written next to the type: the ordering window is closed, there is no price, or the members already have that license or another license in the same group. An archived type still counts. Windows, prices and groups are set by LTF Finance.

### Can I delete a billed license?
No. A license that is on an LTF invoice, or on a print job, stays. Club Admin and LTF Admin use [[Common.cancellationRequestAction]]. Finance then credits the billed lines. See [Cancelling a billed license](#cancel-licence).

### The printed card is shifted.
Print at 100 %, with no scaling, and ask the LTF for a printer profile if the card sits off the page (see [Printing license cards](#print-cards)).

### Dates look like mm/dd/yyyy.
Date fields follow your browser's language settings. Set your browser to English (United Kingdom), Luxembourgish, German or French to see day/month/year.

### The roll shows nobody.
On a new class, add students under [[trainingAddStudents]] and save. Next time, set them as [[trainingRegulars]] in the [[trainingTimetable]].

### The calendar menu shows a number.
It is the number of upcoming events you can see. The word [[Events.calendarNavNew]] appears when some of them are new to you.

### Where are my data protection rights?
If you can sign in, use the page in [Privacy and your data](#privacy). Members and parents ask their club or the LTF, who can export or correct the data.

### Can we pay online?
Yes. On an LTF invoice that the club still has to pay, [[Common.payNow]] opens the card company's page. It shows the invoice number and the amount still open. You enter the card and confirm. The app then says the payment succeeded and the licenses are activated. If you go back without paying, nothing is charged. Afterwards the button names the role you left, for example [[Checkout.returnClub]], [[Checkout.returnLtf]], [[Checkout.returnFinance]], [[Checkout.returnMember]] or [[Checkout.returnOps]]. A club invoice sent to a member is not paid here. You can still pay by bank transfer. See [Paying the LTF](#pay-ltf).
