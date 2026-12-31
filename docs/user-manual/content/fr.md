---
title: LTF Dojang Hub
subtitle: Manuel d'utilisation pour les clubs, les entraîneurs et la fédération
cover_roles: Administrateurs de club · Entraîneurs · LTF Admin · LTF Finance
ui: en
html_lang: fr
edition: décembre 2026
app_version: 0.13.1
pdf_name: LTF-Dojang-Hub-Manuel-utilisateur-FR.pdf
labels:
  manual: Manuel d'utilisation
  app_version: Version de l'application
  edition: Édition
  lang_name: Français
  contents: Sommaire
  figure: Figure
  tip: Astuce
  warning: Attention
  note: Bon à savoir
  glossary: Glossaire
  glossary_intro: "Les termes de ce manuel, avec l'intitulé anglais et luxembourgeois des captures. L'application peut aussi être réglée en français ou en allemand. Ce manuel montre les captures anglaises et cite donc les intitulés anglais."
  term: Terme
  en_screen: À l'écran (anglais)
  lb_screen: À l'écran (luxembourgeois)
  meaning: Signification
  index: Index
  page_abbr: p.
index_terms:
  - Absent = absents?
  - Adresse = adresses?
  - Passage de grade = passages? de grade
  - Relevé bancaire = relevés? bancaires?|CAMT\.053
  - Destinataire de la facture = destinataire|reçoit la facture
  - Calendrier = calendrier
  - Modèle de carte = modèles?
  - Administrateur de club = administrateurs? de club
  - Profil du club = Club profile|profil du club
  - Entraîneur = entraîneurs?
  - Rémunération des entraîneurs = rémunération
  - Comité = comité
  - Annulation = annulation|annuler
  - Note de crédit = notes? de crédit
  - Fichier CSV = CSV
  - Supprimer un membre = supprim(er|ez|ant)
  - E-mail = e-mails?
  - Dépenses = dépenses?
  - Famille = familles?
  - Remise familiale = remises?
  - Grade = grades?
  - Vacances = vacances|jours fériés
  - Import = import(er)?
  - Membre inactif = inactifs?
  - Recettes = recettes?
  - Facture = factures?
  - Langue = langue
  - Licence = licences?
  - Carte de licence = cartes?
  - Frais de licence = frais de licence
  - Cotisation = cotisations?
  - MyGuichet
  - Fenêtre de commande = fenêtres? de commande
  - Parents = parents?|tuteur
  - Mot de passe = mots? de passe
  - Paiement = paiements?
  - Photo = photos?
  - Profil d'imprimante = profils? d'imprimante|décalage
  - Lot d'impression = lot d'impression|liasse
  - Avis = avis
  - Compétition = compétition|compétiteur
  - Médico-sportif = médico-sportif|medico-sportif
  - Inscription = inscription|rejoindre
  - Règle de promotion = promotion|heures requises
  - Consentement de publication = consentement
  - Qualité+ = Qualité\+
  - Étiquette QR = étiquettes?
  - Rappel = rappels?
  - Rapports = rapports?
  - Rôle = rôles?
  - Appel = appel
  - Boutique = boutique|vente au comptoir
  - Se connecter = connecter|connexion
  - Stock = stocks?|inventaire
  - Subsides = subsides?
  - Horaire = horaire
  - Transfert = transferts?
  - Trésorier = trésorier
  - Nom d'utilisateur = nom d'utilisateur
  - Visibilité = visibilité|qui voit
  - Confidentialité = confidentialité|GDPR|RGPD
  - Saison = saisons?
  - Compétition = compétition
  - Équipement = équipement
  - Frais de module = frais de module
  - Équipe nationale = équipe nationale
  - Mis de côté = mis de côté
  - Équipe = équipes?
imprint: |
  <p><strong>LTF Dojang Hub – Manuel d'utilisation</strong><br>Édition de décembre 2026, pour la version 0.13.1 de l'application.</p>
  <p>Publié pour les clubs de la Fédération luxembourgeoise de taekwondo (LTF). Disponible en anglais, allemand, français et luxembourgeois.</p>
  <p>Toutes les captures d'écran proviennent d'une installation de démonstration remplie de clubs, de personnes et de montants fictifs. Toute ressemblance avec des personnes réelles est fortuite.</p>
  <p>Les cases bleues de ce manuel reprennent les <strong>intitulés anglais</strong> des captures. Dans l'application, vous pouvez aussi choisir le français, l'allemand ou le luxembourgeois. Le glossaire donne en plus l'intitulé luxembourgeois.</p>
  <p>L'application évolue sans cesse. Si votre écran diffère de ce manuel, c'est l'écran qui fait foi – signalez-le à la LTF pour que la prochaine édition soit mise à jour.</p>
---

# Bienvenue {#welcome}

LTF Dojang Hub, c'est là que votre club et la Fédération luxembourgeoise de taekwondo tiennent le quotidien : liste des membres, licences, appel, cotisations, boutique, et un seul calendrier partagé. La fédération contrôle les licences, imprime les cartes et tient ses propres comptes.

Vous vous en servez si vous travaillez pour un club ou pour la fédération. Un administrateur de club peut donner un identifiant à un membre à partir de 16 ans. Les parents ne se connectent pas. Voir [Rôles](#roles).

La page publique est noire et rouge. Elle affiche [[Home.headlineOne]] [[Home.headlineClub]] [[Home.headlineAthlete]]. [[Home.signIn]] ouvre la page de connexion. Si vous êtes déjà connecté, cet endroit affiche [[Home.openDashboard]]. Une fois dedans, [[Home.welcomeLead]] suit l'affichage clair ou sombre que vous avez choisi.

## À qui s'adresse ce manuel ? {#audience}

Le manuel est organisé selon **ce que vous faites**, pas selon les écrans. Lisez les deux premiers chapitres, puis passez au chapitre de votre rôle.

| Vous êtes… | À lire |
|---|---|
| entraîneur | [Premiers pas](#getting-started), puis [Entraîneurs](#coaches), [Équipes et compétition](#club-teams) et [Calendrier](#calendar) |
| administrateur de club (président, secrétaire, trésorier, bénévole) | chapitres 2 à 11 – commencez par [L'année du club en un coup d'œil](#club-year) |
| au secrétariat de la LTF | [LTF Admin](#ltf-admin) ou [LTF Finance](#ltf-finance) |
| administrateur technique | [Modules (administrateur technique)](#ops) |

Les parents n'utilisent pas ce manuel. Qui peut se connecter est expliqué sous [Rôles](#roles).

## Comment lire ce manuel {#conventions}

- Une case bleue, comme [[Common.signOut]], reprend le texte anglais exact de l'écran.
- [[Common.navGroupClubManagement]] › [[navFinance]] › [[navBilling]] veut dire : ce groupe, puis cette page, puis cet onglet.
- Suivez les étapes numérotées dans l'ordre. Une ligne avec une coche dit ce qui doit être vrai ensuite.
- Les numéros rouges sur une image sont expliqués dans la liste dessous.

> [!TIP]
> Les astuces vous font gagner du temps.

> [!WARNING]
> Les encadrés « Attention » vous évitent des erreurs difficiles à corriger.

> [!NOTE]
> Les encadrés « Bon à savoir » expliquent pourquoi l'application se comporte ainsi.

# Premiers pas {#getting-started}

## Se connecter {#sign-in}

Ouvrez l'adresse que la LTF vous a communiquée. La page de connexion s'affiche.

![La page de connexion](fig:signin)

<div class="legend" markdown="1">
1. [[Common.languageLabel]] – le menu est ouvert : English, Français, Deutsch et Lëtzebuergesch.
2. [[Auth.username]] (nom d'utilisateur)
3. [[Auth.password]] (mot de passe)
4. [[Auth.submit]] – vous connecte.
</div>

Pour vous connecter :
{: .proc}

1. Saisissez votre nom d'utilisateur dans [[Auth.username]]. Il figure dans l'e-mail de bienvenue, par exemple `anne.reding`.
2. Saisissez votre mot de passe dans [[Auth.password]].
3. Cliquez sur [[Auth.submit]].

Vous arrivez sur la page d'accueil de votre rôle, par exemple l'aperçu du club ou l'aperçu de la fédération.
{: .result}

La page de connexion reprend le noir et le rouge de la page publique. [[Auth.forgotPassword]] se trouve avec le formulaire. Voir [Mot de passe oublié](#forgotten-password).

> [!NOTE]
> Il n'y a pas d'inscription sur cette page. Un administrateur de club ou la LTF crée votre identifiant. Voir [Administrateurs de club](#club-admins) et [Entraîneurs](#coaches-tab). Les parents n'en reçoivent pas.

## Votre premier mot de passe {#first-password}

Une nouvelle invitation ouvre [[AccountSetup.title]]. La page nomme votre rôle et votre organisation, par exemple [[AccountSetup.roleGrant|role=Club Admin;organisation=TKD Club Uelzecht (Demo)]].

1. Vérifiez [[AccountSetup.username]] et [[AccountSetup.name]]. Ils sont déjà remplis.
2. Saisissez l'adresse e-mail que vous utiliserez dans [[AccountSetup.email]].
3. Saisissez un mot de passe dans [[AccountSetup.password]] et à nouveau dans [[AccountSetup.confirmPassword]].
4. Cliquez sur [[AccountSetup.submit]].

![Nouveau compte : e-mail et mot de passe](fig:account-setup)

La page affiche [[AccountSetup.successTitle]]. Cliquez sur [[AccountSetup.signInNow]].
{: .result}

Un lien pour une personne qui a déjà un mot de passe ouvre [[Reset.title]] à la place. [[Reset.usernameLabel]] est rempli.

1. Saisissez un nouveau mot de passe dans [[Reset.passwordLabel]] puis à nouveau dans [[Reset.confirmPasswordLabel]].
2. Cliquez sur [[Reset.submit]], puis sur [[Reset.continueToLogin]].

> [!TIP]
> Laissez votre navigateur ou votre gestionnaire de mots de passe enregistrer le nom d'utilisateur avec le nouveau mot de passe. C'est justement pour cela que la page le pré-remplit.

Lors de la [première installation](#setup), ces liens ne sont pas envoyés par e-mail. L'administrateur technique copie le lien de chaque personne. Ensuite, un administrateur de club ou la LTF peut le renvoyer. Voir [Administrateurs de club](#club-admins).

## Confirmer votre adresse e-mail {#verify-email}

Si la page de connexion indique que votre e-mail n'est pas encore confirmé, ouvrez l'e-mail de confirmation et cliquez sur son lien. Pas d'e-mail ? Cliquez sur [[Auth.verifyLink]] sous le bouton de connexion, saisissez votre adresse e-mail et cliquez sur [[Verify.submit]].

## Mot de passe oublié {#forgotten-password}

Sur la page de connexion, cliquez sur [[Auth.forgotPassword]]. [[Auth.forgotTitle]] demande l'adresse e-mail du compte. Cliquez sur [[Auth.forgotSubmit]]. Si l'adresse est connue, un lien de réinitialisation est envoyé. La réponse est la même dans les deux cas, afin que la page ne révèle pas si un compte existe.

Pas d'e-mail ? Demandez à votre administrateur de club ou à la LTF. Dans la liste des administrateurs de club, le menu de la ligne propose [[accessSendInvite]] si la personne n'a pas encore choisi de mot de passe, ou [[accessSendReset]] si elle en a déjà un. Si le message ne part pas, le lien s'affiche à l'écran comme [[adminResetLink]]. L'administrateur technique peut aussi utiliser [[Ops.sendReset]] dans la console ops.

## Confidentialité et vos données {#privacy}

L'application a une page où vous gérez vous-même votre consentement et vos droits sur vos données. Elle ne figure pas dans le menu : vous l'ouvrez par son adresse.
{: .lead}

1. Connectez-vous.
2. Dans la barre d'adresse du navigateur, remplacez tout ce qui suit l'adresse de l'application par `/en/settings/privacy`, `/fr/settings/privacy`, `/de/settings/privacy` ou `/lb/settings/privacy`, puis appuyez sur Entrée.

![La page de confidentialité {small}](fig:privacy)

La page <span class="ui">Privacy &amp; GDPR</span> propose trois commandes :

- <span class="ui">I consent to data processing.</span> (je consens au traitement des données) – cochez ou décochez la case. Le changement est enregistré aussitôt.
- <span class="ui">Export my data</span> – affiche vos données sur la page, sous <span class="ui">Export preview</span> : les détails de votre identifiant et, s'il est lié à un membre, le nom, le grade et le club, les licences, l'historique des licences et des grades, et les détails de la photo. La page affiche les données. Elle n'enregistre pas de fichier.
- <span class="ui">Delete my data</span> – supprime votre identifiant.

> [!WARNING]
> <span class="ui">Delete my data</span> ne vous demande pas de confirmer.
>
> Votre identifiant est supprimé tout de suite, et vous êtes déconnecté. S'il est lié à un membre, la photo de profil disparaît, les notes de l'historique des grades sont effacées, et les adresses privées de ce membre sont retirées. Un administrateur qui supprime le même identifiant retire les mêmes adresses privées. Une adresse qui appartient à quelqu'un d'autre, par exemple un parent enregistré comme contact, reste. Une facture déjà envoyée garde l'adresse qui y était imprimée. La fiche du membre et les licences restent au club.

> [!NOTE]
> Cette page est en cours de révision. Pour l'instant, son texte n'existe qu'en anglais, même si vous utilisez l'application en français, en allemand ou en luxembourgeois.

## L'écran en un coup d'œil {#screen}

Chaque page a le même cadre : le menu à gauche, une barre en haut et la zone de travail au centre.

![L'aperçu du club et les principales zones de l'écran](fig:shell)

<div class="legend" markdown="1">
1. **Menu**. Il reste en place pendant que vous changez de page. Les groupes comprennent [[Common.navGroupClub]], [[Common.navGroupClubManagement]], [[Common.navGroupCompetition]] et [[Common.navGroupCalendar]]. Les pages de la fédération utilisent [[Common.navGroupLtfManagement]]. Vous ne voyez que ce que votre rôle et les modules de votre club permettent.
2. **Commande de club** – ouvre un petit panneau, [[Common.selectedClubLabel]]. Si la liste est longue, saisissez dans [[Common.clubSearchPlaceholder]]. Toutes les pages affichent alors le club choisi.
3. [[Common.noticesLabel]] – l'enveloppe. Un nombre dessus signifie que quelque chose attend. Voir [Avis](#notices).
4. [[Common.help]] – ouvre l'aide de la page en cours.
5. [[Common.headerMore]] – votre nom et votre rôle, [[Common.languageLabel]], [[Auth.mfaSecurity]], [[Common.themeLabel]] et [[Common.signOut]].
6. [[Common.sidebarCollapse]] – rétrécit le menu pour laisser plus de place aux tableaux. La version de l'application est affichée à côté.
7. [[navSettings]] reste épinglé en bas du menu pour les administrateurs de club, LTF Admin, LTF Finance et la console technique.
</div>

Modifier une fiche ouvre un panneau sur le côté. La liste reste derrière. Dans une liste, les actions de ligne sont dans [[Common.rowActionsLabel]]. Cliquez sur un en-tête de colonne pour trier.

[[Common.headerMore]] contient [[Common.themeLabel]] : [[Common.themeLight]], [[Common.themeDark]] ou [[Common.themeSystem]]. Les pages publiques restent noires et rouges. Dans l'application, ce choix règle le thème clair ou sombre, y compris la ligne d'accueil.

## Avis {#notices}

L'enveloppe dans l'en-tête est [[Common.noticesLabel]]. Ouvrez-la pour voir ce qui attend. S'il n'y a rien, elle dit [[Common.noticesEmpty]]. La liste suit le rôle ouvert. Changer de rôle ou de club la recharge.

- Un **administrateur de club** ne voit que le club actuellement choisi : photos à vérifier, rappels médico-sportifs, rappels de cotisation, un module désactivé avec le motif, et une annulation de licence facturée que Finance a approuvée ou refusée. Un rappel de cotisation ouvre [[navBilling]].
- **LTF Admin** voit les photos de tous les clubs, les rappels médico-sportifs seulement pour les sportifs de compétition, et une annulation de licence facturée que Finance a approuvée ou refusée. Les rappels de cotisation restent au club.
- **LTF Finance** voit les points de finance ; chaque ligne ouvre la page de finance correspondante. Une commande payée dont la licence devrait déjà être active et reste en attente est un avertissement. La liste des commandes indique pourquoi cette licence n'a pas pu être activée. Une licence payée pour une année suivante apparaît comme information, pas comme avertissement. Une demande en attente pour annuler des licences facturées ouvre cette demande. Voir [Annulations de licences](#ltf-cancellations).

![Avis pour l'administrateur de club](fig:notices-club)

> [!TIP]
> Sur un téléphone, ouvrez le menu en haut à gauche.

## Les rôles : qui peut faire quoi ? {#roles}

Votre rôle décide du menu que vous voyez. Un identifiant peut regrouper plusieurs rôles, par exemple administrateur de votre club et admin LTF. Dans ce cas, l'en-tête affiche [[Common.deskSwitcherLabel]]. Ouvrez la liste et choisissez le rôle dans lequel vous travaillez. Un rôle marqué [[Common.deskViewOnly]] peut ouvrir ses listes. Enregistrer, supprimer et importer restent fermés, et la commande indique [[Common.deskViewOnlyAction]]. Avec un seul rôle, l'en-tête affiche simplement ce rôle.

[[Common.openOpsConsole]] dans l'en-tête ouvre la console technique et sélectionne ce rôle. [[Common.deskSwitcherLabel]] le présente comme la ligne [[Common.roleSuperuser]], à côté de vos autres rôles. Choisir un rôle de club, LTF ou finances ouvre ce rôle. [[Common.openFederationDashboard]] ne reste que lorsque cette liste ne peut pas déjà ouvrir l'aperçu de la fédération.

![La liste des rôles, ouverte sur la console technique](fig:ops-desks)

<div class="legend" markdown="1">
1. [[Common.deskSwitcherLabel]] – la ligne [[Common.roleSuperuser]] est la console technique. Les autres lignes sont vos autres rôles.
</div>

L'admin LTF, les finances LTF, l'admin de club et la console technique demandent une application d'authentification. Pendant les 14 premiers jours, un avis vous le rappelle. Ensuite le rôle reste fermé tant que ce n'est pas fait.

Le menu de langue propose English, Français, Deutsch et Lëtzebuergesch. L'anglais reste le défaut.

| Rôle à l'écran | Personne type | Travail principal |
|---|---|---|
| [[Common.roleCoach]] | entraîneur | voit la semaine d'entraînement, fait l'appel, voit le calendrier |
| [[Common.roleClubAdmin]] | président, secrétaire, trésorier, bénévole | gère le club : membres, licences, finances, entraînements, boutique |
| [[Common.roleLtfAdmin]] | secrétariat fédéral | clubs, licences, cartes, transferts, équipe nationale, calendrier fédéral |
| [[Common.roleLtfFinance]] | trésorier fédéral | commandes, factures, paiements et comptes de la fédération |
| [[Common.roleSuperuser]] | administrateur technique | quelles parties de l'application chaque club peut utiliser, et les identifiants |

> [!NOTE]
> **Les parents ne se connectent pas.** Un membre à partir de 16 ans peut se connecter une fois qu'un administrateur de club ou la LTF a créé l'identifiant. L'e-mail part seulement quand vous envoyez le lien vous-même. Le club garde les données et répond aux questions.

Ce que chaque rôle voit dans le menu du club :

| Page | Entraîneur | Admin de club |
|---|---|---|
| [[navTraining]] | oui ¹ | oui |
| [[navTeams]] | si le module compétition est activé | si le module compétition est activé |
| [[Events.calendarTitle]] | oui | oui |
| [[navOverview]], [[navMembers]], [[navData]], [[navLicenses]], [[navPrintJobs]], [[navTransfers]], [[navPromotion]] | – ² | oui |
| [[navFinance]], [[navFamilies]], [[navShop]] | – | oui |
| [[navClubAdmins]], [[navSettings]] | – | oui |
{: .matrix}

¹ Les entraîneurs voient la semaine, font l'appel et indiquent qui a donné le cours. L'horaire, les vacances, les tarifs et les règles de promotion sont modifiés par les administrateurs de club. ² Ces pages apparaissent dans le menu d'un entraîneur, mais ne sont pas encore prévues pour les entraîneurs. Un entraîneur qui est aussi administrateur de club les utilise en tant qu'administrateur.

> [!NOTE]
> L'enregistrement des paiements est encore plus strict : il faut un mandat actuel au comité. Voir [Qui peut enregistrer des paiements ?](#payment-permission).

## Les modules : pourquoi certains menus manquent {#modules}

Des parties de l'application sont activées par club par la LTF sous forme de modules :

- **Gestion du club** (Club management) ajoute [[navFinance]], [[navFamilies]], [[navTraining]], [[navPromotion]] et [[navShop]] sous [[Common.navGroupClubManagement]].
- **Calendrier des événements** (Event calendar) ajoute [[Events.calendarTitle]] sous [[Common.navGroupCalendar]].
- [[moduleCompetition]] ajoute [[navTeams]] sous [[Common.navGroupCompetition]]. Voir [Équipes et compétition](#club-teams).

Même sans module, vous disposez des pages [[Common.navGroupClub]] : membres, licences, impression et transferts. Demandez à la LTF s'il vous manque un module.

La LTF fixe un prix annuel pour la gestion du club, la compétition, le calendrier des événements et les lots de ces modules. Une facture impayée ne désactive pas un module. Les administrateurs de club peuvent lire l'estimation sur le profil du club et commander un module dans [[navModules]]. Voir [Modules du club](#club-modules) et [Frais des clubs](#club-fees).

Un lot réunit au moins deux de ces modules à un prix forfaitaire. Si un module du lot est déjà actif, le lot affiche [[moduleOrderBlocked]] et il ne peut pas être commandé à nouveau.

Quand Ops ou LTF Admin désactive un module, tous les écrans de modules affichent [[ClubAdmin.moduleSwitchedOff]], même si un achat a encore une date de fin plus tardive. La désactivation demande un [[Ops.modulesSwitchOffReason]]. Le club voit ce motif et un avis jusqu'à ce que le module soit de nouveau actif.

## Modules du club {#club-modules}

Ouvrez [[navModules]] pour voir ce qui est actif, commander un module ou un lot, et lire un motif de désactivation. Le module s'active quand sa facture est payée. [[navSettings]] › [[clubSettingsModulesTab]] affiche [[modulePricesTitle]], l'estimation pour ce club.

![Modules du club](fig:club-modules)

![Un lot qui ne peut pas être commandé à nouveau](fig:module-order)

<div class="legend" markdown="1">
1. [[moduleStatusOn]] – un module déjà actif.
2. [[moduleOrderBlocked]] – un lot qui recouvre un module déjà actif. Il ne peut pas être commandé à nouveau.
</div>

# Entraîneurs {#coaches}

<p class="roles"><span class="chip">Entraîneur</span></p>

Un administrateur de club vous nomme entraîneur dans [[navSettings]] › [[clubSettingsTrainersTab]]. Vous recevez alors un identifiant qui affiche [[Common.roleCoach]].

> [!NOTE]
> Le rôle d'entraîneur est encore en construction. Ce chapitre décrit ce qui fonctionne aujourd'hui pour les entraîneurs : la semaine d'entraînement, l'appel et le calendrier. Quand le module compétition est activé, les entraîneurs ouvrent aussi [[navTeams]] (voir [Équipes et compétition](#club-teams)). D'autres fonctions pour les entraîneurs sont prévues.

## Votre semaine {#coach-week}

Ouvrez [[navTraining]]. L'onglet [[trainingThisWeek]] liste tous les cours de la semaine avec leur statut et leurs entraîneurs.

![La semaine d'entraînement d'un entraîneur](fig:coach-week)

## Faire l'appel {#roll}

Faites-le pendant ou juste après le cours. Cela prend moins d'une minute.
{: .lead}

![Faire l'appel pour un cours](fig:roll)

<div class="legend" markdown="1">
1. [[trainingSessionCoaches]] – ajoutez ou retirez les entraîneurs qui ont réellement donné le cours.
2. Filtres d'âge comme [[trainingAge_all]] – ils raccourcissent seulement la liste ; tout membre actif peut participer.
3. [[trainingOnTheRoll]] – les élèves marqués présents.
4. [[trainingMarkShown]] – coche d'un coup toutes les personnes de la liste affichée.
5. [[trainingSaveRoll]]
6. [[trainingAddStudents]] – cherchez toute autre personne venue au cours.
</div>

1. Dans [[navTraining]] › [[trainingThisWeek]], cliquez sur [[trainingOpenRoll]] à côté du cours.
2. Les élèves habituels sont déjà sur la liste. Cliquez sur un nom pour le retirer si l'élève était absent.
3. Sous [[trainingAddStudents]], cochez les autres personnes présentes. La recherche aide si la liste est longue.
4. Vérifiez [[trainingSessionCoaches]].
5. Cliquez sur [[trainingSaveRoll]].

Le cours apparaît désormais comme [[trainingStatus_held]] et ses heures comptent pour la prochaine ceinture de chaque élève (voir [Promotion](#promotion)) et pour la rémunération des entraîneurs.
{: .result}

> [!TIP]
> Faites l'appel sur votre téléphone au bord du tapis. La page est conçue pour les petits écrans.

## Le calendrier des entraîneurs {#coach-calendar}

Les entraîneurs voient les événements publics du club et aussi les événements [[calendarVisibility_internal]]. Le club peut ainsi partager les réunions d'entraîneurs avec ses seuls entraîneurs et administrateurs. Voir [Calendrier](#calendar).

# Administrateur de club : membres et licences {#club-members}

<p class="roles"><span class="chip">Admin de club</span></p>

## Aperçu du club {#club-overview}

[[navOverview]] est votre page d'accueil. Elle s'ouvre avec [[Home.welcomeLead]] et votre prénom. [[Home.welcomeAttention]] indique ce qui vous attend, ou [[Home.welcomeAllClear]] quand il n'y a rien. La page compte aussi les membres, les licences et les factures ouvertes. [[Home.welcomeAttention]] liste ce qui attend, et chaque ligne ouvre la bonne page.

![L'aperçu du club](fig:club-overview)

<div class="legend" markdown="1">
1. [[refreshAction]] – recharge les chiffres.
2. [[Home.welcomeAttention]] – si elle indique [[Home.welcomeAllClear]], rien ne vous attend.
</div>

## La liste des membres {#members-list}

[[navMembers]] liste toutes les personnes de votre club.

![La liste des membres](fig:members-list)

<div class="legend" markdown="1">
1. Recherche par nom.
2. [[Common.filterGroupStatus]] – [[filterActiveTitle]], [[filterInactiveTitle]] ou [[filterAllTitle]]. Le nombre indique combien de filtres de ce groupe sont actifs.
3. [[Common.filterGroupUser]]
4. [[Common.filterGroupPerson]] – le filtre d'équipe quand la compétition est activée.
5. Le menu [[membersMenuLabel]] : créer ou importer des membres.
6. [[Common.rowActionsLabel]] – [[editAction]] ou [[deleteAction]] pour cette ligne. [[editAction]] ouvre le formulaire à côté de la liste.
</div>

![Le menu des membres : créer ou importer](fig:members-menu)

La colonne [[sexLabel]] est un petit ♂ ou ♀. Cliquez sur un en-tête de colonne pour trier. [[membersMenuLabel]] et le menu de ligne s'ouvrent en petits panneaux.

Un petit trophée après un nom est [[Common.competingBadge]] : le membre est marqué comme compétiteur. Le signe cœur-pouls est [[Common.medicoBadge]]. Il montre le résultat par une couleur, pas par un diagnostic écrit. Il apparaît dès qu'un résultat est enregistré, même si le membre n'est pas marqué comme compétiteur. Un compétiteur sans résultat, ou avec un résultat qui n'est plus valable, montre encore le signe en contour. La liste des membres LTF utilise les deux mêmes signes.

La recherche reste sur la page. Les autres filtres s'ouvrent depuis [[Common.filterGroupStatus]], [[Common.filterGroupUser]] et [[Common.filterGroupPerson]]. [[Common.filterGroupUser]] est [[accountFilterNone]], [[accountFilterPending]], [[accountFilterActive]] ou [[accountFilterDisabled]]. Sur la liste LTF, [[Common.filterGroupPerson]] est [[LtfAdmin.staffFilterAll]], [[LtfAdmin.staffFilterClub]] ou [[LtfAdmin.staffFilterStaff]]. Sur la liste du club, [[Common.filterGroupPerson]] est le filtre d'équipe quand la compétition est activée, y compris [[teamsFilterNone]]. [[Common.resetFilters]] les ramène au départ habituel. Une coche reste quand vous cherchez, filtrez ou changez de page, jusqu'à [[clearSelection]] ou la fin de l'action. [[selectedMembersCountLabel|count=2]] compte aussi les lignes qui ne sont pas sur cette page. Les mêmes coches restent sur les listes de membres du club et de la LTF, les listes de licences du club et de la LTF, la liste des clubs LTF, les utilisateurs ops, les personnes mises de côté et la facturation du club. Le nombre de lignes peut être 50, 150, 300 ou toutes. Les tableaux de licences ont une colonne [[expiresLabel]]. Une date dans les 30 jours est un avertissement. Une date déjà passée est atténuée.

Cliquez sur un nom pour ouvrir le membre. Le menu [[Common.batchActionsLabel]] agit sur tous les membres cochés à la fois :

![Actions pour les membres sélectionnés](fig:members-actions)

<div class="legend" markdown="1">
1. [[actionOrderLicense]] – voir [Commander des licences](#order-licences).
2. [[actionChangeStatus]] – rendre des membres actifs ou inactifs.
</div>

Un administrateur de club crée un identifiant pour les membres de son club avec [[createUserAccounts]]. Un admin LTF peut le faire pour chaque membre, y compris quelqu'un sans club.

[[accountConfirm]] dit ce qui sera créé et qui est laissé de côté. [[accountNoEmailSent]] Il n'y a pas d'identifiant avant 16 ans. Enregistrez d'abord une date de naissance manquante. Les membres inactifs sont laissés de côté.

Quand les identifiants existent, un fichier de liens de première connexion est enregistré. [[accountFileWarning]] Lier un identifiant qui existe déjà ne crée pas ce fichier. La liste des membres et la fiche du membre montrent [[accountBadgeNone]], [[accountBadgePending]], [[accountBadgeActive]] ou [[accountBadgeDisabled]].

> [!WARNING]
> Préférez rendre un membre **inactif** plutôt que de le supprimer. Un membre inactif garde son historique. L'application refuse de supprimer un membre tant qu'une facture ouverte, une licence active, un transfert en attente ou un travail d'impression encore en cours y est lié. Quand la suppression est permise, la fiche du membre disparaît ; les factures déjà envoyées gardent le nom imprimé.

## Rejoindre le club {#join}

Des personnes peuvent demander à rejoindre le club sans identifiant. Dans [[navSettings]] › [[clubSettingsMembersTab]], ouvrez [[clubSettingsOnboardingTab]]. Activez [[onboardingPublicLink]], enregistrez, puis copiez [[onboardingLinkLabel]] ou téléchargez le code QR. Vous pouvez aussi envoyer une invitation personnelle. La première étape demande la langue. Le formulaire demande qui s'inscrit, le numéro de sécurité sociale, les choix de publication et une signature. Le formulaire signé attend sous [[navDocuments]]. Approuvez-le là. Une cotisation peut être choisie alors ou plus tard.

![La page publique d'inscription](fig:join)

![Formulaires d'inscription en attente d'une décision](fig:documents)

## Ajouter un membre {#add-member}

1. Dans [[navMembers]], ouvrez [[membersMenuLabel]] et cliquez sur [[createMember]]. Le formulaire s'ouvre à côté de la liste. La liste reste en place.
2. Remplissez [[firstNameLabel]], [[lastNameLabel]], [[sexLabel]] et [[dobLabel]].
3. Choisissez le [[ltfLicensePrefixLabel]]. Le numéro de licence LTF lui-même est attribué automatiquement à l'enregistrement. Ne remplissez [[Import.wtLicenseLabel]] que si le sportif possède déjà une licence World Taekwondo.
4. Le grade de ceinture s'ajoute après l'enregistrement, dans l'onglet [[memberGradesTab]].
5. Cliquez sur [[createMember]].

![Créer un membre](fig:member-new)

## Importer les données du club depuis un fichier {#import}

À utiliser quand votre club démarre avec l'application, ou pour ajouter ou actualiser ensemble les membres, les licences et les grades.
{: .lead}

[[navData]] a deux onglets : [[dataExportTab]] télécharge les listes du club, et [[dataImportTab]] relit un fichier. Ouvrez [[dataImportTab]]. Vous pouvez mettre cet onglet en favori, ou envoyer le lien à un autre administrateur de club.

L'import a quatre étapes : [[dataImportStep_file]], [[dataImportStep_map]], [[dataImportStep_review]] et [[dataImportStep_done]].

1. Sous [[dataImportDatasets]], cochez les listes voulues : [[dataImportSheet_members]], [[dataImportSheet_licences]] et [[dataImportSheet_grades]]. Quand la gestion du club est activée, vous pouvez aussi cocher [[dataEmails]], [[dataContacts]] et [[dataFamilies]].
2. Cliquez sur [[dataImportTemplateXlsx]] ou [[dataImportTemplateCsv]]. Le modèle ne contient que les listes cochées. [[dataImportTemplateHint]]
3. Remplissez le fichier : une ligne par personne ou fiche, une colonne par champ. Gardez la ligne d'en-tête.
4. Cliquez sur [[dataImportDropFile]], ou déposez le fichier sur cette zone. [[dataImportReplaceFile]] choisit un autre fichier. [[dataImportRemoveFile]] l'enlève.
5. Si le fichier est un CSV et que plusieurs listes sont cochées, choisissez [[dataImportCsvTarget]] pour indiquer à quelle liste le fichier appartient.
6. Cliquez sur [[dataImportUpload]].

![Choisir les listes et téléverser le fichier](fig:import)

Si le nom d'une feuille Excel n'est pas reconnu, [[dataImportAssignSheets]] permet de l'associer à une liste, ou de choisir [[dataImportSkipSheet]]. Cliquez ensuite sur [[dataImportContinue]].

À l'étape [[dataImportStep_map]], chaque colonne de votre fichier est à côté de [[dataImportSampleValues]] des premières lignes, pour voir ce que contient la colonne. Choisissez le [[dataImportTargetField]] correspondant. Un champ marqué d'une étoile est obligatoire. La page avertit avec [[dataImportMissingRequired|fields=Last name]] ou [[dataImportDuplicateTarget]] tant que chaque champ obligatoire n'est pas associé une seule fois. Saisissez un [[dataImportMappingName]] et cliquez sur [[dataImportSaveMapping]] pour réutiliser cette association plus tard depuis [[dataImportSavedList]]. Quand une date peut se lire jour-mois ou mois-jour, choisissez [[dataImportDateFormat]]. Les dates écrites avec des tirets, et les noms de grade comme `1. Dan`, sont lus et enregistrés sous la forme habituelle.

Sur une liste qui appartient à un membre — [[dataImportSheet_licences]], [[dataImportSheet_grades]], [[dataImportSheet_emails]], [[dataImportSheet_phones]], [[dataImportSheet_addresses]], [[dataImportSheet_contacts]] ou [[dataImportSheet_family_members]] — associez la colonne du membre à l'un de [[dataImportField_member_ref]], [[dataImportField_ltf_licenseid]] ou [[dataImportField_wt_licenseid]]. [[dataImportField_member_ref]] cherche d'abord l'identifiant de licence LTF, puis l'identifiant de licence WT, pour qu'un ancien fichier fonctionne encore. N'associez qu'un seul de ces trois champs. La page dit [[dataImportMissingMemberRef]] tant qu'aucun n'est associé, et [[dataImportMemberRefConflict]] si plus d'un est associé.

![Associer chaque colonne, avec des valeurs d'exemple](fig:import-map)

Cliquez sur [[dataImportCheck]]. Rien n'est encore enregistré. La page dit [[dataImportNothingSaved]]

À l'étape [[dataImportStep_review]], chaque ligne est [[dataImportStatusCreate]], [[dataImportStatusUpdate]], [[dataImportStatusSkip]] ou [[dataImportStatusError]]. Une mise à jour montre la valeur enregistrée, puis la nouvelle valeur. Un grand fichier n'affiche que les premières lignes, avec les erreurs et les doublons possibles en premier ([[dataImportPreviewTruncated]]). [[dataImportApplyUpdate]] et [[dataImportApplySkip]] règlent d'un coup chaque doublon correspondant, y compris les lignes qui ne sont pas à l'écran.

Une ligne de [[dataImportSheet_grades]] ou de [[dataImportSheet_licences]] dont le membre n'est pas dans le club et pas dans ce fichier apparaît tout de suite comme [[dataImportStatusError]] : [[dataImportCode_unknown_member]]. Rien n'est encore enregistré.

À l'étape [[dataImportStep_review]], une adresse luxembourgeoise est comparée à la liste officielle des rues. Quand une seule correspondance claire est trouvée, la rue, la localité ou le code postal est corrigé et la page dit [[dataImportCode_caclr_corrected]]. L'orthographe saisie et l'orthographe officielle sont toutes deux affichées. Cliquez sur [[dataImportKeepAddress]] pour garder l'orthographe du fichier. Quand la correspondance n'est pas claire, la ligne est un avertissement : [[dataImportCode_caclr_unmatched]], avec des adresses proposées que vous pouvez cliquer. Une adresse dont le pays n'est pas le Luxembourg reste telle qu'elle a été saisie.

Le sexe doit être M ou F. Des mots comme Male, Female, Homme, Femme, Männlich et Weiblich sont enregistrés comme M ou F. Toute autre valeur est refusée : [[dataImportCode_bad_sex]]

Si certaines lignes ont des erreurs, cliquez sur [[dataImportDownloadErrors]] pour enregistrer ces lignes, corrigez le fichier, ou cochez [[dataImportSkipErrors|count=1]] pour importer quand même les lignes valides.

![Vérifier les lignes avant tout enregistrement](fig:import-review)

Cliquez sur le bouton d'import. [[dataImportStep_done]] montre [[dataImportProgress|done=2;total=3]] pendant l'enregistrement. Quand l'import est terminé, les quatre étapes sont marquées comme faites. Une bannière verte dit [[dataImportFinished]] et montre [[dataImportResultCounts|created=1;updated=1;skipped=1;errors=0]]. Si certaines lignes n'ont pas été enregistrées, la bannière est un avertissement et dit [[dataImportFinishedPartial]].

![L'import terminé](fig:import-done)

> [!NOTE]
> [[dataImportWhichScreen]] [[Import.importMembers]] reste dans [[membersMenuLabel]] sous [[navMembers]] pour une simple liste de personnes. Il s'agit de l'import propre au club, pour un club qui utilise déjà l'application. Le premier import de tous les clubs par la fédération est une autre page, la [première installation](#setup), visible seulement par l'administrateur technique. Une cellule vide n'efface jamais une valeur déjà enregistrée.

## La fiche du membre {#member-record}

La page d'un membre comporte six onglets.

![La page d'un membre](fig:member-detail)

<div class="legend" markdown="1">
1. [[memberOverviewTab]] – nom, date de naissance, numéros de licence, ceinture.
2. [[memberClubRecordTab]] – ce dont seul le club a besoin (ci-dessous).
3. [[memberCurrentLicensesTab]] – la licence de l'année et l'aperçu de sa carte.
4. [[memberLicenseHistoryTab]] (historique des licences)
5. [[memberGradesTab]] (grades)
6. [[memberClubMovementsTab]] – transferts entre clubs.
7. [[editAction]] – ouvre le formulaire de l'aperçu. Il se trouve dans le menu de la ligne.
8. [[downloadStatementAction]] – un PDF des factures et paiements du membre.
</div>

Si le sportif est en équipe nationale, l'aperçu montre [[nationalTeamBadge]] avec la sélection et la saison. Vous ne pouvez pas le modifier ici. Le club voit aussi le nom et le rôle de l'entraîneur pour cette sélection. Le dossier privé du staff reste à la LTF. Voir [Équipe nationale](#national-team).

Quand le module compétition est activé, l'aperçu montre aussi [[teamsCardTitle]] et [[gearTitle]]. La taille et le poids sont notés sur la feuille d'équipe, pas dans un onglet ici. Voir [Taille et poids](#height-weight) et [Tailles d'équipement](#equipment).

Quand le membre est marqué comme compétiteur, l'aperçu montre [[Common.competingBadge]]. [[Common.medicoBadge]] apparaît dès qu'un résultat est enregistré, y compris si le membre n'est pas marqué comme compétiteur. Un compétiteur sans résultat encore valable montre encore le badge en contour.

### Le dossier du club {#club-record}

[[memberClubRecordTab]] contient les informations dont le club a besoin au quotidien. Tout est facultatif : remplissez ce que vous utilisez.

![Le dossier du club](fig:member-record)

<div class="legend" markdown="1">
1. [[ClubMgmt.paysLicenseFee]] – décochez pour un membre qui ne doit pas payer les frais de licence du club.
2. [[ClubMgmt.memberFeeLabel]] – la cotisation appliquée ; [[ClubMgmt.memberFeeDefault]] si vous n'y touchez pas.
3. [[ClubMgmt.deliveryLabel]] – [[ClubMgmt.deliveryEmail]], [[ClubMgmt.deliveryPost]] ou [[ClubMgmt.deliveryHand]] (en main propre).
4. [[ClubMgmt.contacts]] – parents, tuteurs, contacts d'urgence.
</div>

On y trouve aussi [[ClubMgmt.ssn]], [[ClubMgmt.joinedAt]], deux nationalités, [[ClubMgmt.emails]], [[ClubMgmt.phones]], [[ClubMgmt.addresses]] et [[ClubMgmt.mediaConsent]]. Le numéro de sécurité sociale reste masqué jusqu'à ce que vous cliquiez sur [[Verification.showNumber]]. Après un contrôle de carte, le numéro et le nom sont verrouillés ; voir [Contrôler la carte d'identité](#card-check). Cliquez sur [[ClubMgmt.saveRecord]] pour terminer.

Sous le dossier du club, le panneau médico-sportif permet de cocher [[Common.isCompeting]] et d'enregistrer un résultat avec [[Common.medicoEnterManually]]. Voir [Médico-sportif](#medico).

## Contrôler la carte d'identité {#card-check}

Dans le dossier du club, [[Verification.verifyMember]] lance un contrôle de carte. Le numéro reste masqué jusqu'à ce que vous cliquiez sur [[Verification.showNumber]]. Le téléphone lit le nom, la date de naissance et le numéro de sécurité sociale. L'image n'est pas conservée. Si le contrôle correspond, la page dit [[Verification.verifiedTitle]] et ces champs sont verrouillés. [[Verification.back]] est l'étape suivante. Le déverrouillage reste fermé jusqu'à ce que quelqu'un demande à corriger les champs et saisisse un motif.

## Médico-sportif {#medico}

Ouvrez [[navSettings]] › [[clubSettingsMedicoTab]]. Téléversez la liste du club avec [[Common.medicoListFile]]. Le fichier est lu puis écarté. L'aperçu montre le membre associé et une couleur.

![La liste médico-sportive du club](fig:medico)

Sur la page du membre, ouvrez [[memberClubRecordTab]]. Le panneau médico-sportif se trouve sous le dossier du club. Cochez [[Common.isCompeting]] quand le membre participe aux compétitions. Enregistrez un résultat avec [[Common.medicoEnterManually]] : la date de l'examen, l'année de réexamen et le résultat. Le résultat lui-même n'apparaît que par une couleur.

![Le panneau médico-sportif d'un membre](fig:medico-panel)

<div class="legend" markdown="1">
1. [[Common.isCompeting]] – marque le membre comme compétiteur.
2. [[Common.competingBadge]] – le trophée bleu, tant que le membre est marqué comme compétiteur.
3. [[Common.medicoBadge]] – le résultat par une couleur, pas par un diagnostic écrit.
</div>

Un membre marqué comme compétiteur, âgé de 7 à 50 ans, est informé que l'examen est nécessaire pour une licence de compétition. Si un résultat encore valable est déjà enregistré, cocher [[Common.isCompeting]] n'envoie pas cet e-mail et n'ouvre pas d'avis. Enregistrer un résultat encore valable ferme tout avis d'examen encore ouvert.

L'e-mail salue le membre par son nom. Pour un membre de moins de 18 ans, il part au tuteur, salue le tuteur par son nom et nomme l'enfant. Chaque partie linguistique renvoie à la page médico-sportive de Guichet.lu. La partie luxembourgeoise utilise la page française.

[[Common.medicoBadge]] apparaît dès qu'un résultat est enregistré, même si le membre n'est pas marqué comme compétiteur. Un compétiteur sans résultat, ou avec un résultat qui n'est plus valable, montre encore le badge en contour. [[Common.competingBadge]] apparaît dès que le membre est marqué comme compétiteur. Les mêmes signes apparaissent sur les listes de membres du club et de la LTF, l'aperçu, le panneau médico-sportif et la page d'un membre.

Pour une adresse au Luxembourg, saisissez une rue ou un code postal et choisissez une suggestion. La liste est le registre officiel des adresses luxembourgeoises. Le choix remplit [[ClubMgmt.street]], [[ClubMgmt.houseNumber]], [[ClubMgmt.postalCode]] et [[ClubMgmt.locality]] dans des champs séparés. Le champ rue ne garde que le nom de la rue. Un numéro peut comprendre une lettre, par exemple 12A.

Cochez [[ClubMgmt.useForInvoice]] sur l'adresse qui doit recevoir les factures. [[ClubMgmt.oneInvoiceAddressHint]]

> [!TIP]
> Pour un enfant, ajoutez le parent sous [[ClubMgmt.contacts]] et cochez [[ClubMgmt.alsoForFamily|name=the family]] : le même parent sert alors aussi pour les frères et sœurs.

### La photo d'un membre {#member-photo}

La photo est imprimée sur la carte de licence : une bonne photo évite une réimpression.

1. Ouvrez le membre et cliquez sur [[photoChangeButton]].
2. Déposez une image dans le cadre, cliquez sur [[photoSelectFileButton]], ou cliquez sur [[photoCameraButton]] puis sur [[photoCameraCaptureButton]].
3. Réglez [[photoZoomLabel]] et faites glisser l'image pour que le visage remplisse le cadre 8:10. L'encadré [[photoPreviewTitle]] montre le résultat.
4. [[photoRemoveBackgroundButton]] est déjà coché. L'arrière-plan est retiré pour vous, et la couleur sous [[photoBackgroundColorLabel]] est celle de la fédération. Décochez la case pour garder l'arrière-plan d'origine. Une barre indique la progression. Vous pouvez quand même enregistrer la photo si le retrait échoue.
5. Attendez que le contrôle du visage indique que la photo peut être enregistrée. Il cherche une seule personne, face à l'appareil. Si le contrôle ne peut pas être fait, vous pouvez quand même enregistrer. L'administrateur de club et LTF Admin vérifient tous deux la photo dans [[Common.noticesLabel]].
6. Cochez [[photoConsentLabel]].
7. Cliquez sur [[photoSaveButton]].

![L'éditeur de photo, avec le retrait de l'arrière-plan déjà coché](fig:member-photo)

> [!TIP]
> Un mur uni, une bonne lumière et un regard droit vers l'objectif donnent le meilleur résultat. Les photos JPEG, PNG et HEIC jusqu'à 10 Mo sont acceptées.

## Commander des licences {#order-licences}

Chaque sportif a besoin d'une licence LTF annuelle. Vous commandez les licences de plusieurs membres à la fois ; la LTF facture ensuite votre club.
{: .lead}

1. Dans [[navMembers]], cochez les membres qui ont besoin d'une licence.
2. Ouvrez [[Common.batchActionsLabel]] et cliquez sur [[actionOrderLicense]].
3. Choisissez l'[[yearLabel]]. Selon la politique fédérale, vous pouvez commander pour cette année ou précommander pour l'année suivante.
4. Sous [[orderLicenseAvailableTypesTitle]], cliquez sur un type de licence marqué [[orderLicenseStatusAvailable]].
5. Vérifiez [[orderLicenseReviewTitle]]. Les membres qui ont déjà cette licence figurent sous [[orderLicenseAlreadyLicensedTitle]] ; cliquez au besoin sur [[orderLicenseResolveDuplicatesAction]] ou [[orderLicenseResolveBlockedAction]].
6. Cliquez sur le bouton qui crée la commande pour l'année choisie.

La page affiche [[orderLicenseSuccessTitle]]. Les licences restent [[statusPending]] (en attente) jusqu'à ce que la LTF ait reçu votre paiement et les ait activées.
{: .result}

![Commander des licences pour deux membres](fig:order-licenses)

> [!NOTE]
> Un type de licence non disponible indique pourquoi, par exemple [[orderLicenseUnavailableReasonWindow]] ou [[orderLicenseUnavailableReasonNoPrice]]. Les fenêtres de commande et les prix sont fixés par la LTF.

Un membre ne peut pas détenir, ni avoir commandé, deux licences qui se chevauchent dans le même groupe pour la même période. Un type archivé compte encore : une licence Semi archivée bloque toujours une licence annuelle pour la même période. Lorsqu'un membre figure sous [[orderLicenseAlreadyLicensedTitle]], le contrôle nomme l'autre licence. Des types de groupes différents peuvent être détenus ensemble, par exemple une licence loisir et une licence compétition. La fédération fixe le groupe sur chaque type de licence.

La commande et sa facture apparaissent dans [[navFinance]] › [[navOrders]] et [[navInvoices]]. Sur ces listes, et sur [[navPayments]], la recherche reste sur la page. [[Common.filterGroupStatus]] s'ouvre en petit panneau. Sur les listes du club, [[financeLedgerLabel]] s'ouvre de la même façon. [[Common.resetFilters]] les ramène à tous. Ces listes ne cochent pas de lignes. Réglez la facture fédérale comme expliqué dans [Payer la LTF](#pay-ltf).

![Factures : Statut et Comptabilité s'ouvrent en panneaux](fig:invoices)

<div class="legend" markdown="1">
1. [[Common.filterGroupStatus]]
2. [[financeLedgerLabel]]
</div>

## La liste des licences {#licences}

[[navLicenses]] affiche chaque licence du club, avec [[filterActiveTitle]], [[filterPendingTitle]] ou [[filterExpiredTitle]] (active, en attente, expirée). Recherchez par membre, année ou statut. Cliquez sur un en-tête de colonne pour trier.

La colonne [[expiresLabel]] utilise les mêmes dates que le reste de l'application. Une date dans les 30 jours est un avertissement. Une date déjà passée est atténuée. Les coches de cette liste restent quand vous cherchez, filtrez ou changez de page.

Dans la liste des licences de la fédération, modifier est dans le menu de ligne, et le formulaire s'ouvre à côté de la liste. Une licence facturée ne peut pas y être supprimée. Voir [Membres, licences et transferts](#ltf-licences) et [Annuler une licence facturée](#cancel-licence).

![La liste des licences](fig:licences)

## Annuler une licence facturée {#cancel-licence}

Une licence déjà portée sur une facture LTF reste sur cette facture. Vous ne pouvez pas la supprimer. Demandez à Finance de l'annuler et de créditer la ligne facturée.
{: .lead}

1. Ouvrez [[navLicenses]]. Cochez une ou plusieurs licences facturées, ou ouvrez [[Common.rowActionsLabel]] sur une ligne facturée.
2. Ouvrez [[Common.batchActionsLabel]] si vous avez coché des lignes, puis cliquez sur [[Common.cancellationRequestAction]].
3. Vérifiez les factures dans la fenêtre. Les licences d'une même facture sont groupées. Saisissez un [[Common.cancellationReasonLabel]].
4. Cliquez sur [[Common.cancellationSendToFinance]].

La page indique que la demande attend Finance. Chaque licence choisie affiche [[Common.cancellationRequestedBadge]]. Cette licence ne peut pas être activée, et vous ne pouvez pas envoyer une seconde demande pour elle. Après le crédit par Finance, la liste affiche [[Common.cancellationCreditedBadge]]. Si Finance refuse, la licence reste comme elle était, et [[Common.noticesLabel]] vous le dit.
{: .result}

![Demander l'annulation et le crédit de licences facturées](fig:license-cancel-request)

> [!NOTE]
> L'administrateur de club ne peut demander que pour le club actuellement choisi. Une licence qui n'est pas sur une facture LTF émise ou payée ne peut pas être envoyée. Finance émet une note de crédit partielle par facture. La facture d'origine n'est pas réécrite. Voir [Annulations de licences](#ltf-cancellations).

## Imprimer les cartes de licence {#print-cards}

[[navPrinting]] liste les tâches d'impression de cartes du club. La même section ouvre aussi [[navPrinterProfiles]], où le décalage d'une imprimante est enregistré.

1. Ouvrez [[navPrinting]].
2. Ouvrez le menu de la ligne. Quand une tâche affiche [[printJobStatusSucceeded]], cliquez sur [[printJobPreviewPdfAction]] pour ouvrir le PDF, ou sur [[printJobDownloadPdfAction]] pour enregistrer `license-cards_<club>_<tâche>_<date>.pdf`. Imprimez le fichier à 100 % (sans « ajuster à la page »).
3. Le même menu contient [[printJobExecuteAction]], [[printJobRetryAction]] et [[printJobCancelAction]]. [[deleteAction]] est en dernier. Confirmez pour retirer un brouillon, une tâche réussie, une tâche échouée ou une tâche annulée. Si la tâche attend encore ou est en cours d'impression, annulez-la avant de la supprimer.

![Tâches d'impression](fig:print-jobs)

> [!TIP]
> Si la carte est décalée de quelques millimètres, demandez à la LTF un profil d'imprimante avec le bon décalage. Ne modifiez pas le dessin de la carte pour compenser.

## Transferts entre clubs {#transfers}

Un membre qui change de club est **envoyé** par l'ancien club et **accepté** par le nouveau. La licence et l'historique le suivent.
{: .lead}

Pour envoyer un membre vers un autre club :
{: .proc}

1. Ouvrez [[navTransfers]].
2. Cliquez sur le membre dans la colonne de gauche, puis sur le club de destination à droite. Les champs de recherche vous aident à les trouver.
3. Saisissez un [[transferFeeAmountLabel]] si votre club en demande, ou laissez 0 pour un transfert gratuit, et ajoutez une note.
4. Cliquez sur [[transferSendRequest]].

![Choisir le membre et le nouveau club](fig:transfers)

![L'indemnité, avant l'envoi de la demande](fig:transfer-request)

Pour répondre à une demande d'un autre club :
{: .proc}

1. Ouvrez [[navTransfers]]. Les demandes reçues figurent sous [[transferInboxTitle]] › [[transferIncomingLabel]].
2. Cliquez sur la demande. Lisez les messages ; écrivez-en un avec [[transferSendMessage]] si vous avez une question.
3. Cliquez sur [[transferAcceptAction]] ou sur [[transferRejectAction]].

![Répondre à un transfert entrant](fig:transfers-in)

<div class="legend" markdown="1">
1. Écrire un message à l'autre club.
2. [[transferSendMessage]]
3. [[transferAcceptAction]] (accepter)
4. [[transferRejectAction]] (refuser)
</div>

> [!NOTE]
> Le club d'origine peut annuler sa demande tant que l'autre club n'a pas répondu. Seuls les clubs qui ont un administrateur peuvent recevoir des transferts.

# Administrateur de club : les finances {#club-money}

<p class="roles"><span class="chip">Admin de club</span><span class="chip">Module gestion du club</span></p>

Sous [[navFinance]] se trouvent les comptes du club. Les onglets en haut sont : [[navOrders]], [[navInvoices]], [[navCreditNotes]], [[navPayments]], [[navBilling]], [[navMembershipFees]], [[navIncome]], [[navExpenses]], [[navBank]], [[navReports]] et [[navSubsidies]].

> [!NOTE]
> Les comptes du club contiennent deux sortes de factures : les **factures LTF** (licences que votre club achète à la fédération) et les **factures du club** (cotisations et ventes de la boutique facturées à vos membres). Le filtre [[financeLedgerLabel]] dans [[navInvoices]] passe de l'une à l'autre.

## Qui peut enregistrer des paiements ? {#payment-permission}

Les paiements et autres modifications des comptes du club exigent un **mandat actuel au comité** : [[paymentsRecordDenied]] Tenez le comité à jour dans [[navSettings]] › [[clubSettingsCommitteeTab]] (voir [Comité](#committee)).

## Familles et remises {#families}

Une famille regroupe les membres d'un même foyer : ils reçoivent une seule facture et des remises familiales.

1. Ouvrez [[navFamilies]]. Saisissez un [[familyName]] et cliquez sur [[createFamily]].
2. Ouvrez la famille et ajoutez les membres **dans l'ordre des remises** : le rang 1 paie plein tarif, le rang 2 obtient la remise du deuxième membre, et ainsi de suite.
3. Sous [[receivesTheBill]], choisissez qui reçoit la facture, ou cliquez sur [[addParentOrGuardian]] pour un parent qui n'est pas membre.
4. Choisissez la [[deliveryLabel]]. [[billToDeliveryAuto]] est un bon choix par défaut.

![Les familles](fig:families)

[[familyInvoicePreview]] vous permet de vérifier les montants avant de facturer.

## Les cotisations {#fees}

[[navMembershipFees]] est la liste de prix. Configurez-la une fois ; elle est reprise l'année suivante.

1. Sous [[membershipFee]], saisissez un [[feeName]] (par exemple « Adultes ») et un [[feeAmount]], puis cliquez sur [[saveFee]]. Créez une cotisation par type : enfants, adultes, famille…
2. Quand un prix change, ne créez **pas** de nouvelle cotisation : ouvrez la cotisation, saisissez le nouveau montant et la date [[priceFrom]], puis cliquez sur [[saveNewPrice]].
3. Sous [[licenseFeeTitle]], fixez le montant que vous facturez aux membres pour leur licence LTF, ou laissez 0,00.
4. Sous [[billingsTitle]], ne cliquez sur [[addBilling]] que si vous facturez la cotisation plusieurs fois par an (par exemple au printemps). Choisissez ensuite sous [[licenseFeeBilling]] la facture qui porte les frais de licence – voir [Quand les frais de licence sont facturés](#license-fee-season).
5. Sous [[rebateRules]], cliquez sur [[addRebate]] pour les rangs 2, 3… Choisissez [[rebateKindPercent]] ou [[rebateKindAmount]]. Cochez [[rebateAppliesToLater]] pour que chaque enfant suivant bénéficie de la même remise.

![Les cotisations](fig:fees)

> [!NOTE]
> Les frais de licence sont ajoutés une fois par membre et par saison, sur la facture choisie sous [[licenseFeeBilling]]. Les remises familiales ne les réduisent jamais.

## Facturer l'année {#billing}

Une fois les cotisations et les familles prêtes, facturer tout le club ne prend que quelques clics.
{: .lead}

![La facturation des cotisations](fig:billing)

<div class="legend" markdown="1">
1. L'onglet [[navBilling]].
2. [[billingYear]] et, si votre club facture plusieurs fois, la facturation.
3. [[printPackAction]] – un PDF de toutes les factures à envoyer par la poste ou à remettre en main propre.
4. [[reviewIssueAction]] (vérifier et émettre)
5. [[selectReady]]
6. Filtre de statut.
</div>

1. Ouvrez [[navFinance]] › [[navBilling]] et choisissez l'[[billingYear]].
2. Repérez les foyers marqués [[billingBlocked]]. La raison est indiquée dans la ligne, le plus souvent [[chooseBillRecipient]] (pour un enfant) ou une cotisation manquante. Corrigez-les dans [[navFamilies]] ou [[navMembershipFees]].
3. Cliquez sur [[selectReady]].
4. Cliquez sur [[reviewIssueAction]], vérifiez les totaux dans la confirmation et cliquez sur [[issueInvoicesAction]].
5. Les factures par e-mail partent immédiatement. Pour les autres, cliquez sur [[printPackAction]] et imprimez le PDF. Le total de l'e-mail est le même total que sur le PDF. Une facture payée indique le montant payé. Une facture qui n'est pas payée indique le montant dû. Un rappel indique le montant encore dû.

Les foyers affichent maintenant [[billingInvoiced]]. Ils passent à [[billingPaid]] quand vous enregistrez le paiement.
{: .result}

> [!NOTE]
> Un membre dont la cotisation est de 0,00 reçoit une facture de 0,00 marquée payée, comme preuve d'affiliation. Elle ne remplace pas une licence LTF.

## Quand les frais de licence sont facturés {#license-fee-season}

La saison de taekwondo va de septembre à septembre, comme l'année scolaire luxembourgeoise. Les frais de licence sont normalement facturés avec la **première facture de la saison**. Dans l'application, les facturations sont toutefois comptées par année civile ([[billingYear]]) : la première facture de la saison n'est donc pas toujours [[billingInstallmentNumber|sequence=1]].
{: .lead}

- **Une facture par an** (en général en automne) : elle ouvre la saison et porte les frais de licence. Il n'y a rien à régler.
- **Deux factures par an** : la facture de printemps couvre la seconde moitié de la saison en cours, celle d'automne ouvre la nouvelle saison. La facture d'automne est alors la **deuxième** facture de l'année civile ou de l'exercice, et c'est elle qui doit porter les frais de licence.

Exemple : un club facture en février et en octobre 2026.

| Facture | Dans l'application | Saison | Frais de licence ? |
|---|---|---|---|
| Février 2026 | [[billingInstallmentNumber|sequence=1]], libellé « Printemps » | seconde moitié de 2025/26 | non – déjà facturés en octobre 2025 |
| Octobre 2026 | [[billingInstallmentNumber|sequence=2]], libellé « Automne » | début de 2026/27 | oui |

Pour le configurer :
{: .proc}

1. Ouvrez [[navFinance]] › [[navMembershipFees]] et choisissez l'année ([[billingYear]]) sous [[billingsTitle]].
2. Cliquez sur [[addBilling]] et saisissez un [[billingLabel]] pour la nouvelle facture, par exemple « Automne ».
3. Sous [[licenseFeeBilling]], choisissez [[billingInstallmentNumber|sequence=2]].

> [!NOTE]
> L'application décrit cette règle à deux endroits. Sous [[navBilling]], elle indique que les frais de licence sont ajoutés « on each member's first bill » (sur la première facture du membre) ; sous [[navMembershipFees]], « on the billing chosen for that year » (sur la facturation choisie pour l'année). Il s'agit les deux fois de la même facture : celle choisie sous [[licenseFeeBilling]], c'est-à-dire la première facture de la saison. Un membre qui arrive après le début de cette facturation paie les frais de licence sur la facture suivante. Les factures déjà émises ne changent pas.

## Enregistrer un paiement {#record-payment}

1. Ouvrez [[navFinance]] › [[navInvoices]] et cliquez sur [[recordPaymentButton]] à côté de la facture.
2. Vérifiez la [[paymentDateLabel]]. Par défaut, c'est aujourd'hui.
3. La [[paymentReferenceLabel]] (communication) est pré-remplie avec le numéro de facture, pour correspondre au virement.
4. Choisissez le [[paymentMethodLabel]] et cliquez sur [[recordPaymentButton]].

![Enregistrer un paiement](fig:record-payment)

> [!TIP]
> Demandez aux parents d'indiquer le numéro de facture en communication du virement. Le rapprochement bancaire (ci-dessous) devient alors presque automatique.

## Annuler une facture, notes de crédit et remboursements {#invoice-cancel}

Sur une facture du club, [[cancelInvoice]] arrête cette facture. Une note de crédit réduit le montant encore dû. Si la facture a été payée par carte, un remboursement par carte peut être lancé depuis la facture. Si le prestataire de carte ne confirme pas, l'écran le dit, et vous pouvez réessayer le même remboursement ou enregistrer un remboursement manuel. L'argent qui circule hors de l'application s'enregistre avec [[refundRecord]].

[[navCreditNotes]] liste les avoirs sur les factures des membres de ce club. Recherchez, filtrez par statut de remboursement ou par date, téléchargez le PDF et exportez la liste actuelle en CSV.

## Payer la LTF {#pay-ltf}

Les factures LTF de vos commandes de licences se trouvent dans [[navInvoices]] avec le filtre [[financeLedgerLabel]] sur LTF.

Payez par virement et mettez le numéro de facture en communication. LTF Finance enregistre le paiement et active les licences.

Ou payez par carte. Sur une facture LTF déjà émise, s'il reste un montant à payer, ouvrez le menu de la ligne ou la facture et cliquez sur [[Common.payNow]]. Vous quittez cette application pour la page de la société de carte. Cette page montre une ligne pour cette facture LTF, avec le numéro et le montant encore ouvert, puis les champs de la carte. Confirmez le paiement là. Vous revenez dans cette application, les licences sont activées, et la page affiche [[Checkout.successTitle]].

![Payer maintenant, dans le menu de ligne d'une facture LTF](fig:pay-now)

Si vous utilisez le lien retour de la société de carte sans payer, vous revenez ici et la page affiche [[Checkout.cancelTitle]]. Rien n'est débité et les licences restent comme elles étaient. Une facture de club envoyée à un membre ne se paie pas sur cette page. L'identifiant d'un membre n'ouvre pas ce paiement par carte.

![Paiement annulé, avec le retour vers le club](fig:checkout-return)

Sur les deux pages, le bouton sous le titre est le chemin de retour. Il nomme le rôle que vous avez quitté :

- [[Checkout.returnClub]] – l'intitulé habituel quand un administrateur de club est parti des factures du club
- [[Checkout.returnLtf]]
- [[Checkout.returnFinance]]
- [[Checkout.returnMember]]
- [[Checkout.returnOps]]

Les factures du club que vous envoyez à vos propres membres ne se paient pas avec ce bouton. Enregistrez-les vous-même. Voir [Enregistrer un paiement](#record-payment).

> [!NOTE]
> Si la page de carte ne s'ouvre pas, l'écran indique [[Common.paymentFailed]]. La facture est inchangée. Payez-la par virement.

## Autres recettes et dépenses {#income-expenses}

- [[navIncome]] : cliquez sur [[recordIncomeAction]] pour les subsides, dons, sponsoring et autres recettes. Joignez un [[receiptLabel]] si vous en avez un.
- [[navExpenses]] : la page des dépenses propres du club. Son sous-titre indique [[LtfFinance.clubExpensesSubtitle]] Cliquez sur [[recordExpenseAction]]. Le formulaire confirme que la dépense est imputée aux comptes de votre club, pas à ceux de la fédération : [[LtfFinance.clubExpenseFormSubtitle]] Remplissez [[expenseDateLabel]], [[expenseCategoryLabel]], [[expenseDescriptionLabel]], [[expensePayeeLabel]] et [[expenseAmountLabel]]. Cochez [[expenseAlreadyPaidLabel]] si l'argent a déjà quitté le compte et choisissez le [[paymentMethodLabel]]. Vous pouvez joindre un justificatif sous [[receiptLabel]] (PDF ou image).

Une erreur de saisie ? Ouvrez l'écriture et utilisez [[voidIncomeAction]] ou [[voidExpenseAction]]. Les écritures annulées restent visibles pour les vérificateurs aux comptes.

## Rapprochement bancaire {#bank}

[[navBank]] compare votre relevé bancaire avec les comptes. Aucune connexion à la banque n'est utilisée : vous importez un fichier.

1. Téléchargez un relevé CSV ou CAMT.053 depuis votre banque en ligne.
2. Dans [[navBank]], choisissez le fichier sous [[bankFileLabel]], puis cliquez sur [[importStatementAction]].
3. Ouvrez le relevé. Associez chaque ligne à un paiement, une recette ou une dépense, ou marquez comme ignorées les opérations purement bancaires comme les frais.

![Le rapprochement bancaire](fig:bank)

## Rapports pour l'assemblée générale {#reports}

[[navReports]] prépare le compte de résultat, les mouvements de trésorerie et une comparaison budgétaire pour un [[reportYearLabel]]. Saisissez une fois par an la [[openingCashTitle]] et cliquez sur [[saveOpeningCashAction]]. [[exportExcelAction]] télécharge le tout sous forme de tableur pour les vérificateurs.

![Les rapports financiers](fig:reports)

## Subsides {#subsidies}

[[navSubsidies]] prépare le dossier annuel MyGuichet pour le ministère et remplit les formulaires de subsides extraordinaires. L'application n'envoie rien : c'est toujours vous qui déposez la demande.
{: .lead}

![La page des subsides](fig:subsidies)

1. Choisissez l'[[subsidiesYear]]. La date limite habituelle est le 30 septembre.
2. Parcourez la liste [[subsidiesChecklist]] jusqu'à ce que tous les points soient verts.
3. Téléversez le [[subsidiesRibFile]].
4. Sous [[subsidiesCoaches]], indiquez la [[subsidiesEqf]] de chaque entraîneur et téléversez son diplôme. Les entraîneurs sont nommés dans [[navSettings]] › [[clubSettingsTrainersTab]].
5. Téléchargez la [[subsidiesTrainingList]] et la [[subsidiesTrainersList]]. Le président ou un membre délégué du comité les certifie.
6. Sous [[subsidiesYouth]], saisissez le numéro d'identification national de chaque enfant et exportez la [[subsidiesExportYouth]].
7. Recopiez le tableau [[subsidiesEffectifs]] dans MyGuichet.
8. Après le dépôt, indiquez [[subsidiesSubmittedOn]], puis plus tard [[subsidiesPaidOn]] et [[subsidiesPaidAmount]]. La prochaine fois qu'un président, vice-président, trésorier ou secrétaire ouvre la page, le montant est ajouté aux recettes du club.

Les points sont calculés ainsi :

| Valeur | Règle appliquée par l'application |
|---|---|
| [[subsidiesVolunteerPoints]] | moins de 50 membres licenciés : 150 · de 50 à 200 : 300 · plus de 200 : 500 |
| [[subsidiesCoachPoints]] | par entraîneur, selon la qualification : EQF 1 et 2 = 20 · EQF 2 bis et 3 = 40 · EQF 4 = 60 · EQF 5 et 6 = 100 |
| [[subsidiesQualite]] | 150 € par sportif licencié de moins de 16 ans |

Pour un déplacement à un championnat ou une coupe internationale, utilisez [[subsidiesExtraordinary]] : choisissez le [[subsidiesKind]], ajoutez les sportifs et les officiels, saisissez les frais de voyage, de séjour et d'inscription, cliquez sur [[subsidiesCreateCase]] puis sur [[subsidiesDownloadForm]].

Un officiel doit être un adulte avec une licence pour cette année. [[subsidiesOfficialsAdults]] La liste propose les membres qui ont une licence pour l'année, et seuls les adultes parmi eux peuvent être officiels. Enregistrer une personne sans licence pour l'année est refusé.

![Officiels d'une subvention extraordinaire : adultes licenciés seulement](fig:subsidies-officials)

<div class="legend" markdown="1">
1. [[subsidiesOfficials]]
2. [[subsidiesOfficialsAdults]]
</div>

# Administrateur de club : entraînements et promotion {#club-training}

<p class="roles"><span class="chip">Admin de club</span><span class="chip">Entraîneur</span><span class="chip">Module gestion du club</span></p>

[[navTraining]] comporte six onglets : [[trainingThisWeek]], [[trainingMonth]], [[trainingYear]], [[trainingTimetable]], [[trainingHolidays]] et [[trainingCoachHours]].

## La semaine {#training-week}

![La semaine d'entraînement](fig:training-week)

<div class="legend" markdown="1">
1. Les onglets d'entraînement.
2. [[trainingAddSession]] – pour un cours pendant les vacances scolaires ou à une date supplémentaire.
3. [[trainingOpenRoll]] – voir [Faire l'appel](#roll).
4. [[trainingCancel]] – par exemple quand la salle est fermée. Réservé aux administrateurs de club.
</div>

## Créer l'horaire {#timetable}

À faire une fois en début de saison. Chaque cours se répète ensuite chaque semaine jusqu'à la date de fin.
{: .lead}

1. Ouvrez [[trainingTimetable]].
2. Sous [[trainingAddClass]], saisissez [[trainingClassName]], [[trainingAudience]], [[trainingWeekday]], [[trainingStarts]] et [[trainingEnds]], ainsi que la saison [[subsidiesFrom]] / [[subsidiesTo]]. Choisissez le lieu d'entraînement dans les paramètres du club. Le lieu est facultatif. Un cours enregistré plus tôt avec seulement un nom de lieu garde ce nom.
3. Laissez cochés [[trainingSkipPublic]] et [[trainingSkipSchool]] si le club fait une pause à ces moments-là.
4. Cochez [[trainingCountsUnder16]] pour les cours qui figurent sur la liste d'entraînements Qualité+.
5. Choisissez les [[trainingUsualCoaches]] et les [[trainingRegulars]]. Les élèves habituels sont présélectionnés à chaque appel.
6. Cliquez sur [[trainingAddClass]].

![Ajouter un cours hebdomadaire](fig:timetable)

## Les vacances {#holidays}

[[trainingHolidays]] liste les [[trainingPublicHolidays]] luxembourgeois de l'année. Ajoutez vos [[trainingSchoolHolidays]] avec [[trainingAddHoliday]]. Les cours qui sautent les vacances sont automatiquement supprimés ces jours-là.

![Jours fériés et vacances scolaires](fig:holidays)

## Vues mois et année {#month-year}

[[trainingMonth]] affiche les cours sous forme de calendrier ; [[trainingYear]] montre une marque par cours sur toute la saison. Ouvrez un jour pour faire l'appel.

![La vue mensuelle](fig:month)

## La rémunération des entraîneurs {#coach-pay}

[[trainingCoachHours]] additionne ce qui revient à chaque entraîneur.

1. Réglez [[trainingPayFrequency]] et les jours de paie, puis cliquez sur [[trainingSavePaydays]].
2. Sous [[trainingPayRateTitle]], choisissez pour chaque entraîneur [[trainingBasisHourly]] ou [[trainingBasisUnit]], saisissez le [[trainingRateColumn]] et cliquez sur [[trainingSaveRate]].
3. Sous [[trainingOutingsTitle]], ajoutez une ligne pour un tournoi, du carburant ou un hôtel payé par le club.

![La rémunération des entraîneurs](fig:coach-pay)

> [!NOTE]
> Seuls les cours donnés (appel enregistré) sont payés. Chaque entraîneur inscrit sur un cours touche le cours entier.

## Règles de promotion et passages de grade {#promotion}

[[navPromotion]] fixe le nombre d'heures d'entraînement nécessaires avant le grade suivant. Les heures sont comptées depuis le dernier grade de l'élève.
{: .lead}

![Les règles de promotion](fig:promotion)

Pour créer une règle :
{: .proc}

1. Choisissez le [[trainingNextGrade]].
2. Saisissez les [[trainingRequiredHours]].
3. Sous [[trainingHoursCount]], choisissez [[trainingHoursAll]] ou un type de cours.
4. Cliquez sur [[trainingSaveRule]].

Pour organiser un passage de grade :
{: .proc}

1. Sous [[trainingBeltTests]], saisissez le nom et la [[trainingDate]], puis cliquez sur [[trainingAddBeltTest]].
2. Cliquez sur [[trainingOpenTest]]. Les candidats affichent leurs [[trainingHoursSoFar]] et s'ils sont [[trainingReady]] (prêts) ou [[trainingShort]] (heures insuffisantes).
3. Le jour J, cliquez sur [[trainingPass]] ou [[trainingFail]] pour chaque candidat.

Une réussite enregistre le nouveau grade dans l'onglet [[memberGradesTab]] du membre.
{: .result}

![Un passage de grade](fig:belt-test)

# Administrateur de club : équipes et compétition {#club-teams}

<p class="roles"><span class="chip">Admin de club</span><span class="chip">Entraîneur</span><span class="chip">Module compétition</span></p>

[[navTeams]] apparaît sous [[Common.navGroupCompetition]] quand la LTF a activé [[moduleCompetition]]. Un membre peut être dans plus d'une équipe. Les entraîneurs peuvent ouvrir ces pages. La liste des vêtements et les interrupteurs du matériel électronique sont réservés aux administrateurs de club.

## Équipes {#teams}

![La liste des équipes](fig:teams)

1. Ouvrez [[navTeams]] et cliquez sur [[teamsAdd]]. Le formulaire s'ouvre à côté de la liste.
2. Saisissez [[teamsName]]. Choisissez [[teamsDisciplineKyorugi]] ou [[teamsDisciplinePoomsae]]. Cliquez sur [[teamsSave]].
3. Ouvrez l'équipe. [[teamsManageAction]] ajoute et retire des personnes. Chaque personne est [[teamRoleAthlete]] ou [[teamRoleCoach]]. Les entraîneurs sont listés en premier.
4. Sur la feuille, ouvrez [[teamCompetition]]. Saisissez [[teamCompetitionDate]] et [[teamCompetitionName]], puis cliquez sur [[teamCompetitionAdd]]. Les classes d'âge utilisent l'année de cette date. [[teamCompetitionRemove]] efface la date, le nom et le jeu de catégories. L'effectif, les poids et les paires restent.
5. [[teamWeighIn]] note un poids pour tout l'effectif à une date. Un poids vide est ignoré. [[teamExportCsv]] et [[teamExportPdf]] téléchargent la feuille.
6. En poomsae, [[teamGroupsTitle]] compose des paires et des équipes de trois.
7. [[teamDuplicateAction]] copie l'effectif actuel dans une nouvelle équipe. La taille et le poids restent sur chaque personne.
8. [[teamHistory]] ouvre [[teamHistoryTitle]] : qui était dans l'effectif à la date choisie, et qui a été ajouté ou retiré.

Dans [[navMembers]], [[teamsFilterNone]] liste les membres qui ne sont dans aucune équipe.

![La feuille d'équipe](fig:team-roster)

![Pesée rapide de l'effectif](fig:team-weigh-in)

## Taille et poids {#height-weight}

Sur la feuille d'équipe, déployez une personne et ouvrez [[heightWeightTitle]]. Cliquez sur [[heightWeightAdd]] et notez un poids daté, une taille, ou les deux. [[heightWeightHint]] Elles ne sont pas imprimées sur la carte de licence.

![Taille et poids sur la feuille d'équipe](fig:height-weight)

## Tailles d'équipement {#equipment}

Les tailles sont rangées en trois groupes : [[gearProtectors]], [[gearEgear]] et [[gearClothingOther]]. Dans l'aperçu du membre, [[gearTitle]] mène à [[gearEdit]]. Le même résumé figure sur la feuille d'équipe.

Le club décide des vêtements qu'il commande. Ouvrez [[navSettings]] › [[clubSettingsEquipmentTab]]. Sous [[clothingSizesTitle]], cliquez sur [[clothingAdd]] et saisissez les tailles que vous achetez vraiment. [[clothingSizesHint]]

Sous [[egearBrandsTitle]], désactivez [[gearDaedo]] ou [[gearKpnp]] si le club n'utilise pas cette marque. [[egearBrandsHint]]

![Tailles de vêtements et marques d'équipement électronique](fig:equipment)

# Administrateur de club : la boutique du club {#shop}

<p class="roles"><span class="chip">Admin de club</span><span class="chip">Module gestion du club</span></p>

[[navShop]] vend doboks, ceintures et protections à l'accueil du club. Il comporte trois onglets : [[shopTabSell]], [[shopTabItems]] et [[shopTabSales]].

## Ajouter un article {#shop-item}

1. Ouvrez [[shopTabItems]] et cliquez sur [[shopAddItem]].
2. Touchez [[shopPhoto]] pour prendre une photo avec votre téléphone.
3. Saisissez [[shopItemName]], [[shopCategory]], [[shopPurchasePrice]] et [[shopSalePrice]].
4. Cochez [[shopTrackStock]] si l'application ne doit pas vendre plus que ce qu'il y a en rayon.
5. Cliquez sur [[saveItem]].
6. Sous [[shopSizes]], ajoutez chaque taille avec ses propres prix et la quantité [[shopOnShelfNow]]. [[shopWarnBelow]] signale un stock bas.

![Modifier un article avec ses tailles](fig:shop-item)

Quand une livraison arrive, ouvrez l'article et utilisez [[shopGoodsArrived]]. [[shopPrintStickersNext]] imprime ensuite des étiquettes QR sur des planches Avery Zweckform L7121-25.

## Vendre au comptoir {#shop-sell}

![La vente au comptoir](fig:shop-sell)

<div class="legend" markdown="1">
1. Onglets de la boutique.
2. [[shopScanCamera]] – scanner l'étiquette QR de l'article.
3. [[shopBasket]] (panier)
</div>

1. Ouvrez [[shopTabSell]]. Scannez l'étiquette ou touchez l'article et sa taille.
2. Sous [[shopSoldTo]], cherchez le membre ou choisissez [[shopWalkIn]].
3. Choisissez [[shopPayCash]], [[shopPayCard]], [[shopPayOther]] ou [[shopPayLater]].
4. Cliquez sur [[shopCompleteSale]].

Les ventes non payées attendent dans [[shopTabSales]] jusqu'à ce que vous cliquiez sur [[shopMarkPaidCash]] ou [[shopMarkPaidCard]].

## L'inventaire {#shop-count}

Avant un inventaire, cliquez sur [[shopPrintCountSheet]] (onglet [[shopTabItems]]), puis sur [[shopTakeCountSheet]]. Cochez la feuille imprimée devant l'armoire. [[shopPrintCatalogue]] imprime une liste de prix pour le tableau d'affichage.

# Calendrier {#calendar}

<p class="roles"><span class="chip">Tous les rôles</span><span class="chip">Module calendrier</span></p>

Le calendrier est partagé par la LTF et tous les clubs. Chaque événement décide qui peut le voir.
{: .lead}

![Le calendrier](fig:calendar)

<div class="legend" markdown="1">
1. [[Events.calendarNew]] (nouvel événement)
2. [[Events.calendarPrevMonth]]
3. [[Events.calendarNextMonth]]
4. Dans le menu, le nombre indique les événements à venir ; [[Events.calendarNavNew]] signale des événements que vous n'avez pas encore ouverts.
</div>

## Créer un événement {#new-event}

1. Cliquez sur [[Events.calendarNew]].
2. Saisissez [[Events.calendarFieldTitle]], [[Events.calendarFieldStart]] et [[Events.calendarFieldEnd]] (ou cochez [[Events.calendarAllDay]]), [[Events.calendarFieldVenue]] et [[Events.calendarFieldAddress]].
3. Choisissez le [[Events.calendarFieldKind]] : [[Events.calendarKind_calendar]], [[Events.calendarKind_kyorugi]] ou [[Events.calendarKind_poomsae]].
4. Sous [[Events.calendarFieldVisibility]], choisissez qui le voit (tableau ci-dessous).
5. Cliquez sur [[Events.calendarSave]].

![Un nouvel événement de club](fig:event-form)

<div class="legend" markdown="1">
1. [[Events.calendarFieldVisibility]] – la description sous chaque choix indique exactement qui verra l'événement.
</div>

| Choix | Événement de club : qui le voit | Événement LTF : qui le voit |
|---|---|---|
| [[Events.calendarVisibility_public]] | membres, administrateurs et entraîneurs de ce club, plus LTF Admin | toutes les personnes connectées |
| [[Events.calendarVisibility_internal]] | administrateurs et entraîneurs de ce club | LTF Admin, LTF Finance, administrateurs de club et entraîneurs |
| [[Events.calendarVisibility_private]] | administrateurs de ce club uniquement | LTF Admins uniquement |
| [[Events.calendarVisibility_shared]] | la LTF et les administrateurs et entraîneurs de tous les clubs, plus les membres de ce club | la LTF et les administrateurs et entraîneurs de tous les clubs |
| [[Events.calendarVisibility_presidents]] | – | LTF Admins et le président en exercice de chaque club coché sous [[Events.calendarAudienceClubs]] |

> [!NOTE]
> Les descriptions à l'écran mentionnent aussi les membres. Un membre voit un événement seulement avec un identifiant, et seulement si le choix inclut les membres. Voir [Rôles](#roles).

> [!TIP]
> Vous organisez un tournoi de club ? Choisissez [[Events.calendarVisibility_shared]] : les autres clubs verront la date tôt et éviteront les doublons.

## Rappels {#reminders}

Ouvrez un événement, choisissez une date dans [[Events.calendarReminderOn]] et cliquez sur [[Events.calendarReminderSave]]. Ce jour-là, un rappel apparaît quand vous êtes dans l'application. Cliquez sur [[Events.calendarReminderSnooze]] ou [[Events.calendarReminderGotIt]]. [[Events.calendarReminderClear]] le supprime.

# Administrateur de club : profil, comité et administrateurs {#club-settings}

<p class="roles"><span class="chip">Admin de club</span></p>

[[navSettings]] reste épinglé en bas du menu du club. Les onglets comprennent [[clubSettingsProfileTab]], [[clubSettingsAdminsTab]], [[clubSettingsTrainersTab]], [[clubSettingsCommitteeTab]] quand la gestion du club est activée, [[clubSettingsMembersTab]], [[clubSettingsPrintersTab]], [[clubSettingsMedicoTab]] quand cette fonction est activée, [[clubSettingsModulesTab]], [[clubSettingsFinanceTab]] quand la gestion du club est activée, et [[clubSettingsFeaturesTab]]. Quand le module compétition est activé, [[clubSettingsEquipmentTab]] est un onglet de plus. Voir [Tailles d'équipement](#equipment).

![Le profil du club](fig:club-profile)

<div class="legend" markdown="1">
1. [[clubSettingsProfileTab]] – adresse, e-mail, site web et langue.
2. [[clubSettingsTrainersTab]] (entraîneurs)
3. [[clubSettingsCommitteeTab]] (comité)
4. [[clubSettingsMembersTab]] – inscription, consentement de publication et cotisations.
</div>

## Profil {#profile-tab}

Tenez à jour [[clubEmailLabel]], [[clubWebsiteLabel]] et [[clubLanguageLabel]]. La LTF vous écrit dans cette langue. [[clubLanguageLabel]] peut être English, Français, Deutsch ou Lëtzebuergesch. [[clubLanguageHint]] Chaque e-mail sortant est empilé en quatre langues, le luxembourgeois d'abord, puis l'anglais, l'allemand et le français. Les PDF et les autres documents utilisent la langue choisie pour cette personne, sinon cette langue, sinon l'anglais. Le français dit licence. L'allemand dit Lizenz. En allemand, le compte de résultat est Gewinn- und Verlustrechnung. Les listes officielles de subvention restent en français. L'IBAN du club se trouve avec les moyens de paiement dans l'onglet Finance.

Réglez [[federationLabel]] sur [[federationWt]] ou [[federationItf]]. Saisissez le [[rcsNumberLabel]] quand le club en a un, par exemple B123456. [[headOfficeLabel]] est le siège social, pas une salle d'entraînement. L'adresse utilise la même recherche luxembourgeoise qu'une adresse de membre : rue, numéro, code postal et localité restent séparés. Voir [Le dossier du club](#club-record).

[[TrainingVenues.title]] liste les salles où le club s'entraîne. Cliquez sur [[TrainingVenues.addVenue]], saisissez un nom et une adresse, puis enregistrez. Une salle n'est pas le siège.

[[modulePricesTitle]] montre ce que la fédération facture à ce club pour chaque module. Le montant est une estimation. Vous pouvez le lire même quand un module est désactivé. Vous ne pouvez pas changer le prix ici. Un minimum qui n'est pas plus haut qu'un prix forfaitaire n'est pas affiché. Le prix que vous payez est le même.

Sous [[Common.logoSectionTitle]], téléversez les logos utilisés sur les factures, les cartes et les écrans. Après le choix d'un fichier, la page affiche un aperçu. Pendant le chargement, elle indique [[Common.logoPreviewLoading]].

Cliquez sur [[saveClub]].

## Entraîneurs {#coaches-tab}

1. Ouvrez [[clubSettingsTrainersTab]].
2. Cliquez sur un membre à gauche, puis sur la case [[trainersDropColumn]] à droite.
3. Si le membre n'a pas encore d'adresse e-mail, saisissez-en une dans [[trainerEmailPlaceholder]] et cliquez sur [[trainerAdd]]. L'entraîneur reçoit un e-mail de bienvenue pour définir son mot de passe.
4. Cochez [[trainerQualite]] pour les entraîneurs qui figurent dans le dossier Qualité+.

![Les entraîneurs](fig:club-coaches)

> [!NOTE]
> Les entraîneurs doivent être des membres actifs et majeurs de votre propre club. [[trainerRemove]] retire le rôle d'entraîneur ; la personne reste membre.

## Comité {#committee}

Le comité détermine qui peut enregistrer des paiements, et son président reçoit les réunions destinées aux présidents de club.

1. Ouvrez [[clubSettingsCommitteeTab]]. Si nécessaire, cliquez sur [[createCommittee]].
2. Sous [[committeeOffices]], choisissez une fonction, par exemple President, saisissez [[committeeStart]] et cliquez sur [[addMandate]].
3. Cliquez sur la fonction, puis sur le membre qui l'occupe.

![Le comité du club](fig:committee)

Pour corriger une fonction qui a déjà un titulaire, ouvrez le menu de la ligne et cliquez sur [[committeeEditTerm]]. Le panneau s'intitule [[committeeEditTitle]]. Le champ personne montre déjà le titulaire actuel, nom de famille puis prénom, même quand cette personne n'est pas sur la première page des membres. Enregistrer sans changement garde cette personne. Une nouvelle fonction commence vide, sur [[committeeNeedMember]].

![Modifier la fonction, le titulaire actuel est déjà rempli](fig:committee-edit)

<div class="legend" markdown="1">
1. [[committeeColumnPerson]] – nom de famille, puis prénom. Le titulaire actuel est déjà rempli.
</div>

Pour transmettre une fonction à la personne suivante, ouvrez [[committeeHistoryTitle]]. Dans le menu de la ligne, cliquez sur [[committeeReplaceTerm]]. Le panneau s'intitule [[committeeReplaceTitle]]. Choisissez la nouvelle personne et la date de l'élection. [[committeeReplaceHint]] Cliquez sur [[committeeSaveTerm]].

Pour clôturer une fonction sans nommer de successeur, utilisez [[committeeEndTerm]]. [[committeeEndHint]]

La page du comité de la fédération fonctionne de la même façon. LTF Admin l'ouvre depuis [[LtfAdmin.navCommittee]]. Transmettre une fonction fédérale peut chercher chaque adulte, y compris sans club. Les personnes de moins de 18 ans et les membres inactifs sont laissés de côté.

Si vous liez un identifiant à un membre qui tient déjà une fonction fédérale, cette personne reçoit les rôles fédéraux que cette fonction comprend. Dans le réglage habituel, le président a LTF Admin en entier et LTF Finance en lecture seule, et le trésorier l'inverse. Changer ou retirer cet identifiant déplace ou ferme ces rôles. Quelqu'un qui attend encore d'être placé dans un club ne reçoit pas de rôle fédéral. Un membre inactif reçoit quand même les rôles que le réglage permet. Un contact a besoin d'un identifiant avant qu'un rôle fédéral soit lié. Une fonction de club n'ouvre pas de rôle fédéral.

> [!WARNING]
> Quand le trésorier change, mettez le comité à jour **avant** la prochaine série de paiements. Sans mandat actuel, personne au club ne peut enregistrer de paiement.

## Consentement de publication {#consent}

Ouvrez [[clubSettingsMembersTab]], puis [[clubSettingsPublicationTab]]. La grille a un choix pour [[ClubMgmt.mediaSocial]], un pour [[ClubMgmt.webpage]] et un pour [[ClubMgmt.printMedia]]. Chaque coche est enregistrée immédiatement. Avant de publier des photos, cochez les canaux et téléchargez [[publicationPdfList]] pour obtenir la liste des membres à ne pas montrer.

## Fonctionnalités {#features}

Ouvrez [[navSettings]] › [[clubSettingsFeaturesTab]]. Désactivez une fonction pour la masquer et arrêter ses actions. Les fiches existantes restent. Le menu et les boutons changent tout de suite, sans rechargement. LTF Admin a le même onglet sur la page [[LtfAdmin.navSettings]] de la fédération.

![Fonctionnalités du club](fig:club-features)

## Administrateurs de club {#club-admins}

[[navClubAdmins]] détermine qui gère le club dans l'application.

1. Ouvrez [[navClubAdmins]]. Cliquez sur votre club à droite pour lister ses membres.
2. Cliquez sur un membre, puis à nouveau sur le club.
3. Si le membre n'a pas encore d'identifiant, saisissez une adresse e-mail sous [[adminEmailTitle]]. Un e-mail de bienvenue part. La personne invitée choisit une adresse e-mail et un mot de passe sous [Votre premier mot de passe](#first-password).

![Les administrateurs de club](fig:club-admins)

Sous [[adminsCurrentTitle]], vous pouvez retirer une personne qui ne doit plus administrer le club. [[adminsLicensedOnly]] limite la liste aux membres titulaires d'une licence valable.

Le menu de la ligne peut renvoyer le lien : [[accessSendInvite]] si cette personne n'a pas encore choisi de mot de passe, ou [[accessSendReset]] si elle en a déjà un. Vous pouvez aussi copier le lien. Les mêmes actions figurent sur la page des administrateurs de club de la LTF. Voir [Clubs et administrateurs de club](#ltf-clubs).

# L'année du club en un coup d'œil {#club-year}

Une liste de contrôle pour les bénévoles pressés. Chaque ligne renvoie à la section qui l'explique.
{: .lead}

| Quand | Tâche | Section |
|---|---|---|
| Été | Mettre à jour comité, entraîneurs, profil du club | [Comité](#committee) |
| Avant la saison | Horaire, vacances, règles de promotion | [Horaire](#timetable) |
| Avant une compétition | Feuille d'équipe, pesée, tailles d'équipement | [Équipes](#teams) |
| Septembre | Cotisations et remises familiales | [Cotisations](#fees) |
| Septembre | Commander les licences de tous les sportifs | [Commander des licences](#order-licences) |
| Septembre | Payer la facture LTF | [Payer la LTF](#pay-ltf) |
| Après paiement | Imprimer les cartes de licence | [Imprimer les cartes](#print-cards) |
| Avant le 30 septembre | Dossier de subsides | [Subsides](#subsidies) |
| Octobre | Facturer les cotisations | [Facturation](#billing) |
| À chaque cours | Faire l'appel | [Faire l'appel](#roll) |
| Chaque mois | Enregistrer les paiements, importer le relevé | [Rapprochement bancaire](#bank) |
| Avant un examen | Passage de grade | [Promotion](#promotion) |
| Fin d'année | Rapports pour l'assemblée générale | [Rapports](#reports) |

# LTF Admin {#ltf-admin}

<p class="roles"><span class="chip">LTF Admin</span></p>

Le menu de la fédération, sous [[Common.navGroupLtfManagement]], contient [[LtfAdmin.navOverview]], [[LtfAdmin.navClubs]], [[LtfAdmin.navModulePurchases]], [[LtfAdmin.navMemberTransfers]], [[LtfAdmin.navMembers]], [[LtfAdmin.navParkedMembers]], [[LtfAdmin.navNationalTeam]], [[LtfAdmin.navLicenses]], [[LtfAdmin.navLicenseCards]] et [[LtfAdmin.navPrinting]], ainsi que [[LtfAdmin.navCalendar]]. [[LtfAdmin.navSettings]] reste épinglé en bas et contient les administrateurs de club, le comité, les profils d'imprimante, le profil de la fédération et [[LtfAdmin.ltfSettingsFeaturesTab]].

L'enveloppe [[Common.noticesLabel]] montre les photos de tous les clubs, et les rappels médico-sportifs pour les sportifs de compétition. Les rappels de cotisation n'apparaissent pas ici. Voir [Avis](#notices).

![Avis pour LTF Admin](fig:notices-ltf)

## Aperçu de la fédération {#ltf-overview}

L'aperçu compte les clubs, les membres et les licences. Il signale aussi ce qui vous attend : les clubs sans administrateur, les transferts dont l'indemnité est encore ouverte, et les membres qui attendent une licence.

![L'aperçu LTF](fig:ltf-overview)

## Clubs et administrateurs de club {#ltf-clubs}

[[LtfAdmin.navClubs]] liste tous les clubs. Ouvrez un club pour modifier ses coordonnées, téléverser ses logos (pour les factures, l'impression et l'écran) et voir ses membres.

![Tous les clubs](fig:ltf-clubs)

![Un club vu par la LTF](fig:ltf-club)

Sur la page du club, réglez [[LtfAdmin.federationLabel]] sur [[LtfAdmin.federationWt]] ou [[LtfAdmin.federationItf]], et le [[LtfAdmin.rcsNumberLabel]] quand vous en avez un (par exemple B123456). [[LtfAdmin.headOfficeLabel]] utilise la recherche d'adresse luxembourgeoise. [[TrainingVenues.title]] liste les salles d'entraînement et n'est pas le siège. Les mêmes champs figurent dans le [Profil](#profile-tab) du club.

Après le téléversement d'un logo, la page affiche un aperçu. Pendant le chargement, elle indique [[Common.logoPreviewLoading]].

[[LtfAdmin.navClubAdmins]] fonctionne comme la page du club décrite dans [Administrateurs de club](#club-admins), mais pour tous les clubs. Le menu de la ligne renvoie un lien : [[accessSendInvite]] ou [[accessCopyInvite]] quand la personne n'a pas encore choisi de mot de passe, et [[accessSendReset]] ou [[accessCopyReset]] quand elle en a déjà un. Copier ne demande pas d'adresse e-mail. Envoyer, si. Chaque lien d'invitation ne fonctionne qu'une fois. Voir [Votre premier mot de passe](#first-password).

![Administrateurs de club pour tous les clubs](fig:ltf-club-admins)

## Membres, licences et transferts {#ltf-licences}

- [[LtfAdmin.navMembers]] et [[LtfAdmin.navLicenses]] affichent tous les clubs à la fois. Réduisez la liste avec le sélecteur de club en haut. Cliquez sur un en-tête de colonne pour trier. Dans la liste des licences, [[editAction]] est dans [[Common.rowActionsLabel]], et la modification ouvre le formulaire à côté de la liste. [[deleteAction]] reste dans ce menu seulement si la licence n'est ni sur une commande ni sur une tâche d'impression. Une licence fédérale facturée reste sur sa facture. Cochez une ou plusieurs licences facturées, ou ouvrez le menu de ligne, puis cliquez sur [[Common.cancellationRequestAction]]. Saisissez un [[Common.cancellationReasonLabel]] et cliquez sur [[Common.cancellationSendToFinance]]. Les licences d'une même facture deviennent une seule demande pour Finance. Une licence en attente affiche [[Common.cancellationRequestedBadge]], ne peut pas être activée et ne peut pas être demandée une seconde fois. Si vous avez aussi LTF Finance, la même fenêtre propose [[Common.cancellationApproveNow]]. Créer une licence à la main suit la même règle de chevauchement qu'une commande de club : un membre ne peut pas recevoir une seconde licence qui chevauche une autre licence du même groupe, y compris une licence dont le type a été archivé. Dans la liste des membres, un petit trophée après le nom est [[Common.competingBadge]]. Le signe cœur-pouls est [[Common.medicoBadge]]. Voir [Médico-sportif](#medico) et [Annulations de licences](#ltf-cancellations).
- Filtrez les membres avec [[LtfAdmin.staffFilterStaff]] pour voir le personnel de la fédération. Une personne sans club est indiquée par [[LtfAdmin.noClub]]. [[LtfAdmin.staffAddAction]] ouvre le formulaire à côté de la liste. Laissez le club sur [[LtfAdmin.staffNoClubOption]] pour la licencier comme personnel LTF, sans commande de club et sans facture de club. [[LtfAdmin.staffIssueAction]] délivre la licence pour l'année choisie. L'année en cours est active tout de suite. Une licence de personnel d'une année passée expire comme une licence de club, puis s'affiche comme expirée.
- [[LtfAdmin.navParkedMembers]] liste les personnes mises de côté pendant un import, jusqu'à ce que vous leur attribuiez un club et un sexe, ou que vous supprimiez la ligne. Elles ne figurent pas dans une liste de club, une licence, une carte, une équipe ou un décompte. Voir [Première installation](#setup).
- [[LtfAdmin.navMemberTransfers]] liste les derniers changements de club, les transferts avec indemnité et les éventuels « touristes de club » – des membres qui ont changé de club anormalement souvent.

![Membres mis de côté, en attente d'un club](fig:parked-members)

![Les transferts vus par la fédération](fig:ltf-transfers)

## Cartes de licence {#ltf-cards}

[[LtfAdmin.navLicenseCards]] contient les modèles de carte. Ouvrez un modèle dans l'éditeur pour placer la photo, le nom, le grade, le numéro de licence et le code QR. Le menu de la ligne définit aussi le modèle par défaut, en enregistre une copie, l'exporte ou le supprime. Publiez une version et définissez-la par défaut : les administrateurs de club imprimeront avec elle. [[LtfAdmin.navPrinting]] regroupe [[LtfAdmin.navLicenseCardPrintJobs]] et [[LtfAdmin.navPrinterProfiles]] comme dans le club. Les tâches d'impression listent celles de tous les clubs. L'aperçu, l'enregistrement et la suppression sont dans le menu de la ligne. Les profils d'imprimante enregistrent de combien une imprimante connue décale la carte.

![L'éditeur de cartes](fig:designer)

![Travaux d'impression de tous les clubs](fig:ltf-print-jobs)

## Équipe nationale {#national-team}

[[LtfAdmin.navNationalTeam]] est la page de la fédération pour les sélections. LTF Admin peut la modifier. LTF Finance peut ouvrir la même page et seulement la lire. Les clubs n'ouvrent pas cette page. Sur un membre de club, ils voient [[nationalTeamBadge]], la sélection, la saison, ainsi que le nom et le rôle de l'entraîneur. Le dossier privé du staff reste ici.

La page a trois parties : [[LtfAdmin.nationalTeamTabSelections]], [[LtfAdmin.nationalTeamTabStaff]] et [[LtfAdmin.nationalTeamTabLevels]]. Les filtres utilisent [[LtfAdmin.nationalTeamSeason]], [[LtfAdmin.nationalTeamSquad]] et [[LtfAdmin.nationalTeamClub]]. Les formulaires s'ouvrent à côté de la liste.

![L'équipe nationale](fig:national-team)

**Sélections.** [[LtfAdmin.nationalTeamAddSquad]] ajoute une sélection. [[LtfAdmin.nationalTeamAddSquadHint]] [[LtfAdmin.nationalTeamAddSelection]] ajoute un sportif d'un club pour la saison. Réglez [[LtfAdmin.nationalTeamAgeClass]]. Les classes comprennent [[LtfAdmin.nationalTeamAgePupils]] et [[LtfAdmin.nationalTeamAgeMinimes]], qui sont régionales et ne sont pas des divisions World Taekwondo, plus [[LtfAdmin.nationalTeamAgeCadet]], [[LtfAdmin.nationalTeamAgeJunior]] et [[LtfAdmin.nationalTeamAgeSenior]]. [[LtfAdmin.nationalTeamWeight]] peut rester vide. Le statut est noté comme [[LtfAdmin.nationalTeamLevel]], [[LtfAdmin.nationalTeamCosl]] et [[LtfAdmin.nationalTeamSupport]] (Sportlycée ou SSEA).

**Staff.** Ouvrez [[LtfAdmin.nationalTeamTabStaff]] et cliquez sur [[LtfAdmin.nationalTeamStaffAdd]]. Les rôles comprennent [[LtfAdmin.nationalTeamStaffNationalCoach]], [[LtfAdmin.nationalTeamStaffPhysiotherapist]] et [[LtfAdmin.nationalTeamStaffPhotographer]]. Le nom et le rôle sont ce qu'un club a le droit de savoir. Le dossier privé du staff reste sur cette page.

**Niveaux et saison.** [[LtfAdmin.nationalTeamTabLevels]] contient les niveaux de cadre et les dates de la saison. [[LtfAdmin.nationalTeamSaveSeason]] enregistre le début et la fin. [[LtfAdmin.nationalTeamForbidOverlap]] garde un sportif dans une seule sélection à la fois.

## Paramètres de la fédération {#ltf-settings}

[[LtfAdmin.navSettings]] contient l'adresse de la fédération, le [[clubTouristThresholdLabel]] et l'option d'import [[importPrefixRewriteLabel]]. Il contient aussi le [[LtfAdmin.rcsNumberLabel]] de la fédération. L'adresse utilise la recherche luxembourgeoise. [[LtfAdmin.federationOfficeHint]] L'IBAN s'affiche ici et se modifie par LTF Finance. L'onglet [[LtfAdmin.ltfSettingsFeaturesTab]] active ou désactive les fonctions de la fédération. Une fonction désactivée est masquée, et les fiches restent.

## Achats de modules {#ltf-module-purchases}

[[LtfAdmin.navModulePurchases]] liste ce que chaque club a acheté. Vous pouvez retenir, prolonger ou désactiver un achat. Toute dérogation demande un motif. Désactiver un module affiche [[ClubAdmin.moduleSwitchedOff]] sur les écrans du club, avec ce motif, jusqu'à ce qu'il soit de nouveau actif.

![Achats de modules](fig:ltf-module-purchases)

![Les paramètres de la fédération](fig:ltf-settings)

# LTF Finance {#ltf-finance}

<p class="roles"><span class="chip">LTF Finance</span></p>

Le menu des finances contient [[LtfFinance.navOverview]], [[LtfFinance.navOrders]], [[LtfFinance.navModules]], [[LtfFinance.navInvoices]], [[LtfFinance.navCreditNotes]], [[LtfFinance.navLicenseCancellations]], [[LtfFinance.navManualInvoice]], [[LtfFinance.navPayments]], [[LtfFinance.navIncome]], [[LtfFinance.navExpenses]], [[LtfFinance.navBank]], [[LtfFinance.navReports]], [[LtfFinance.navAuditLog]] et [[LtfFinance.navNationalTeam]]. [[LtfFinance.navSettings]] reste épinglé en bas et contient les prix de licence, les frais des clubs, les frais de module et les moyens de paiement.

L'enveloppe [[Common.noticesLabel]] liste les points de finance. Chaque ligne ouvre la page de finance correspondante. Une commande payée dont la licence devrait déjà être active et reste en attente est un avertissement. [[LtfFinance.navOrders]] indique alors le motif, par exemple qu'une licence active d'un autre type la bloque, ou que l'année de licence est terminée. Une licence payée pour une année suivante apparaît comme information. Une demande d'annulation en attente ouvre cette demande. Voir [Avis](#notices) et [Annulations de licences](#ltf-cancellations).

![Avis de finance](fig:notices-finance)

![L'aperçu des finances](fig:fin-overview)

## Prix des licences et fenêtres de commande {#license-settings}

Ouvrez [[LtfFinance.navSettings]]. Les onglets de licence comprennent [[settingsTabLicenseTypes]], qui définit chaque type avec sa [[currentYearWindowLabel]] et sa [[nextYearWindowLabel]], et [[settingsTabLicensePrices]], qui conserve les prix avec leur historique : un nouveau prix s'applique à partir de sa date [[priceEffectiveFromLabel]].

Cliquez sur [[LtfFinance.createLicenseType]], ou ouvrez un type dans la liste. Chaque type a un [[LtfFinance.licenseTypeExclusivityLabel]]. Un nouveau type commence à `primary`. Les licences du même groupe ne peuvent pas se chevaucher pour un membre sur la même période. Utilisez un autre groupe, par exemple loisir ou compétition, lorsque les deux peuvent être actives ensemble. Laissez le champ vide si ce type n'exclut pas les autres. Un type archivé compte encore : une licence Semi archivée du même groupe bloque toujours une licence annuelle pour la même période. La même règle s'applique lorsqu'un club vérifie qui peut être commandé, lorsqu'un club passe une commande groupée, lorsqu'une licence unique est commandée, lorsque LTF Admin crée une licence à la main, et lorsqu'une licence payée est activée.

![Les paramètres de licence](fig:fin-settings)

![Créer un type de licence, avec le groupe d'exclusivité](fig:license-type-form)

## Frais des clubs {#club-fees}

[[settingsTabClubFees]] liste ce que la LTF facture aux clubs (affiliation, assurance…) : [[clubFeeCadenceAnnual]], [[clubFeeCadencePerMember]], [[clubFeeCadencePerEvent]] ou [[clubFeeCadenceOneOff]]. Ouvrez [[LtfFinance.navManualInvoice]], choisissez l'[[clubFeeBillingYearLabel]], les frais et les clubs, puis cliquez sur le bouton qui crée les factures pour cette année. Un club déjà facturé pour cette année est ignoré : vous pouvez relancer l'opération sans risque. [[clubFeeBillingRecurringLabel]] répète la facturation chaque mois ou chaque année.

[[settingsTabModuleFees]] est le prix annuel de [[moduleClubManagement]], [[moduleCompetition]], du calendrier des événements et des lots de ces modules.

Cliquez sur [[moduleFeeAdd]], choisissez le module, puis [[moduleFeePricingFlat]] ou [[moduleFeePricingPerMember]], et saisissez le montant.

[[moduleFeeMinimumLabel]] est facultatif. Le club paie au moins ce montant quand le prix calculé est plus bas. Quand ce minimum n'est pas plus haut qu'un prix forfaitaire, [[modulePricesTitle]] sur le profil du club ne l'affiche pas. Le club paie le même montant, et cette page montre toujours le champ.

Un nouveau prix commence à la date que vous choisissez. Les factures déjà envoyées restent telles quelles. [[moduleFeeBillingHint]] Les administrateurs de club peuvent lire l'estimation sur leur profil. Ils ne peuvent pas la modifier. Une facture impayée ne désactive pas le module.

![Facturer les frais des clubs](fig:fin-billing)

## Modules {#finance-modules}

[[LtfFinance.navModules]] liste chaque module de club, la date de fin, les jours restants, le prix actuel et toute facture encore ouverte. Vous pouvez marquer un virement comme payé, accorder un module sans paiement, ou enregistrer un remboursement. Un module désactivé affiche [[ClubAdmin.moduleSwitchedOff]] avec le motif.

![Modules de finance](fig:fin-modules)

## Factures, paiements et notes de crédit {#ltf-invoices}

1. Ouvrez [[LtfFinance.navInvoices]] et cliquez sur une facture.
2. Quand le virement du club est arrivé, cliquez sur [[recordPaymentButton]]. Les licences payées deviennent actives.
3. Pour réduire ce qu'un club doit, saisissez un [[creditNoteAmountLabel]] et un [[creditNoteReasonLabel]], puis cliquez sur [[addCreditNoteAction]]. Une annulation approuvée dans [Annulations de licences](#ltf-cancellations) écrit sa propre note de crédit. N'en ajoutez pas une seconde pour les mêmes lignes.
4. Pour relancer une facture impayée, cliquez sur [[sendReminderAction]]. [[lastRemindedAtLabel]] indique la date de votre dernière relance.

Sur une facture de licence, le tableau des lignes a une colonne [[Common.invoiceLineCredited]]. Après une annulation approuvée, cette colonne nomme la note de crédit pour chaque ligne créditée. Le numéro d'avoir ouvre [[LtfFinance.navCreditNotes]].

[[LtfFinance.navCreditNotes]] liste chaque avoir de la fédération, le plus récent d'abord. Recherchez par numéro d'avoir, numéro de facture, club ou membre. Filtrez par statut de remboursement ou par date. Téléchargez le PDF, exportez la liste actuelle en CSV et ouvrez la facture d'origine. Lorsque l'avoir vient d'une demande d'annulation, la ligne ouvre aussi cette demande.

Le total de l'e-mail est le même que celui du PDF. Une facture payée indique le montant payé. Une facture qui n'est pas payée indique le montant dû. Cela vaut aussi pour une facture de licence marquée payée dans la même étape que l'envoi. Une relance indique le montant encore dû, pas le total d'origine. L'e-mail lui-même est empilé en luxembourgeois, anglais, allemand et français. Le PDF utilise la langue choisie pour cette personne, sinon la langue du club, sinon l'anglais. Voir [Profil](#profile-tab).

Sur [[LtfFinance.navOrders]], [[LtfFinance.navInvoices]] et [[LtfFinance.navPayments]], la recherche reste sur la page et [[Common.filterGroupStatus]] s'ouvre en petit panneau. [[Common.resetFilters]] le ramène à tous. Ces listes ne cochent pas de lignes. Voir [Commander des licences](#order-licences).

![Factures de la fédération](fig:fin-invoice)

## Annulations de licences {#ltf-cancellations}

L'administrateur de club et LTF Admin envoient ici les licences facturées lorsqu'elles doivent être annulées et créditées. Les demandes sont groupées par facture : plusieurs licences d'une même facture deviennent une seule demande.
{: .lead}

1. Ouvrez [[LtfFinance.navLicenseCancellations]], ou ouvrez [[Common.noticesLabel]] et cliquez sur la ligne d'annulation. La liste commence sur [[LtfFinance.cancellationTabOpen]]. [[LtfFinance.cancellationTabApproved]], [[LtfFinance.cancellationTabDeclined]] et [[LtfFinance.filterAllTitle]] gardent les demandes closes. La page de la demande indique la facture, le club, qui a demandé, le motif et chaque licence.
2. Laissez la coche sur chaque licence que vous allez créditer. Décochez une licence pour la laisser sur la facture.
3. Cliquez sur [[LtfFinance.cancellationApproveAction]]. Une note de crédit partielle est émise sur la facture d'origine, en une seule étape, que cette facture soit encore impayée ou déjà payée. La facture elle-même n'est pas réécrite. Les licences approuvées sont révoquées, avec une entrée d'historique. Le PDF de la note de crédit liste les lignes créditées. Une ligne déjà créditée ne peut pas l'être une seconde fois.
4. Pour refuser, saisissez un [[LtfFinance.cancellationDeclineReasonLabel]] et cliquez sur [[LtfFinance.cancellationDeclineAction]]. Les licences et la facture restent comme elles sont.

La personne qui a demandé voit la décision dans [[Common.noticesLabel]]. Après l'approbation ou le refus, la demande close reste sur cette liste. Retour ouvre l'onglet correspondant.
{: .result}

![Demandes d'annulation en attente de Finance](fig:fin-cancellations)

![Une demande d'annulation, avec approbation et refus](fig:fin-cancellation)

## Les comptes de la fédération {#ltf-books}

[[LtfFinance.navIncome]], [[LtfFinance.navExpenses]], [[LtfFinance.navBank]] et [[LtfFinance.navReports]] fonctionnent comme les pages du club décrites dans [Administrateur de club : les finances](#club-money), pour les comptes propres de la fédération. [[LtfFinance.navAuditLog]] enregistre qui a modifié quoi.

![Les rapports de la fédération](fig:fin-reports)

# Modules (administrateur technique) {#ops}

<p class="roles"><span class="chip">Superuser</span></p>

L'administrateur technique ouvre la [[Common.openOpsConsole]]. [[navSettings]] reste épinglé en bas de ce menu. Sous Modules, saisissez le code que la LTF vous a envoyé et confirmez-le. Choisissez ensuite les parties de l'application que chaque club peut utiliser. La liste nomme aussi des parties qui n'ont pas encore de pages, comme l'inventaire fédéral et les tournois. Vous ne pouvez pas les activer. Activer une partie est distinct de son prix. Les prix de la gestion du club, de la compétition, du calendrier et des lots sont les [frais de module](#club-fees). Une facture impayée ne désactive pas la partie. Désactiver un module demande [[Ops.modulesSwitchOffReason]] puis affiche [[ClubAdmin.moduleSwitchedOff]] avec ce motif.

![Ops – modules](fig:ops-modules)

## Première installation {#setup}

[[Setup.title]] est pour l'administrateur technique, une seule fois, avant que la fédération travaille dans l'application. Ce n'est pas l'import du club décrit dans [Importer les données du club depuis un fichier](#import). La page est masquée sur l'installation de démonstration, et elle se verrouille quand vous avez terminé.

Ouvrez la console technique. Si l'installation est encore ouverte, l'aperçu vous envoie sur cette page, et une bande en haut propose [[Setup.finishSetupBanner]]. [[Setup.welcomeBody]]

![Première installation](fig:setup)

Vous apportez trois fichiers, dans l'ordre. Rien sur cette page n'envoie d'e-mail, et les adresses e-mail dans les fichiers sont ignorées.

1. [[Setup.step_clubs]]. Téléversez l'export des clubs. Une ligne nommée LTF n'est pas créée comme club. La fédération (WT ou ITF) n'est qu'une hypothèse tirée du nom : changez-la si elle est fausse. Un numéro RCS est facultatif ; si vous en saisissez un, utilisez la forme B123456. Cliquez sur [[Setup.confirmClubs]].
2. [[Setup.step_members]]. Téléversez l'export des membres. Associez les colonnes, vérifiez l'aperçu, puis confirmez. Ce n'est pas l'import du club. Associez la colonne Member ID à la fois à l'identifiant de licence WT et à l'identifiant de licence LTF. [[Import.autoMapButton]] le fait. Laissez Email sans association. Si [[importPrefixRewriteLabel]] est activé, LUX- devient LTF- uniquement sur l'identifiant LTF. Actif ou inactif suit l'année de fin d'affiliation, pas une colonne séparée. Cette année ou une année plus tard, et une date vide, sont [[Setup.active]]. Une année antérieure est [[Setup.inactive]], et la personne est quand même importée. Si la date de fin ne peut pas être lue, choisissez [[Setup.active]] ou [[Setup.inactive]], ou mettez la ligne de côté. Ne devinez pas.
3. Mettez une ligne de côté quand la cellule du club est vide, quand le club n'est pas l'un de ceux que vous avez importés, ou quand la date de fin ne peut pas être lue. Cliquez sur [[Setup.parkRow]], ou sur [[Setup.parkAllUnresolved]] pour chaque ligne qui peut être mise de côté. Le statut est [[Setup.statusParked]]. Pour une cellule de club vide, [[Setup.clubNotYet]] est un vrai choix et met cette personne de côté pour plus tard. [[Setup.ltfStaff]] est le choix quand la personne appartient à la fédération plutôt qu'à un club. Vous pouvez confirmer tant que des lignes mises de côté restent. [[Setup.blockingTitle]] Cliquez sur [[Setup.confirmMembers]].
4. [[Setup.step_admins]]. Téléversez l'export des clubs et des administrateurs. Une ligne prête devient un administrateur de club lié au membre de l'étape précédente. Cliquez sur [[Setup.confirmAdmins]]. Rien n'est envoyé par e-mail. [[Setup.copyLink]] copie le lien d'une personne. [[Setup.downloadLinks]] les télécharge tous.

[[Setup.linksOnce]]

> [!WARNING]
> [[Setup.downloadWarning]]

5. Cliquez sur [[Setup.finish]]. [[Setup.doneIntro]] Envoyez à chaque administrateur de club uniquement son propre lien. La personne ouvre [Votre premier mot de passe](#first-password).

Les personnes mises de côté sont revues plus tard sous [[LtfAdmin.navParkedMembers]]. Jusque-là, elles restent hors des listes de club, des licences, des cartes, des équipes et des décomptes.

# Questions et dépannage {#faq}

### Je n'arrive pas à me connecter.
Vérifiez le nom d'utilisateur (ce n'est pas toujours votre adresse e-mail) et le mot de passe. Si la page indique que votre e-mail n'est pas confirmé, voir [Confirmer votre adresse e-mail](#verify-email). Mot de passe oublié ? Voir [Mot de passe oublié](#forgotten-password).

### Les membres ou les parents peuvent-ils se connecter ?
Les parents, non. Un membre à partir de 16 ans peut se connecter une fois qu'un administrateur de club ou la LTF a créé l'identifiant. L'e-mail part seulement quand vous envoyez le lien. Les plus jeunes n'ont pas d'identifiant. Le club tient les données à jour. Voir [Rôles](#roles). Un membre qui peut se connecter voit [[Common.competingBadge]] et [[Common.medicoBadge]] sur sa propre page.

### Un menu décrit ici est absent.
Votre rôle ou les modules de votre club ne le comprennent pas. Voir [Rôles](#roles) et [Modules](#modules).

### Je vois le mauvais club.
Ouvrez [[Common.selectedClubLabel]] en haut de la page. C'est un petit panneau. Choisissez le club, ou cherchez avec [[Common.clubSearchPlaceholder]] quand la liste est longue. Toutes les pages affichent alors ce club. Voir [L'écran en un coup d'œil](#screen).

### « Only the president, vice president, treasurer… » s'affiche quand j'enregistre un paiement.
Vous n'avez pas de mandat actuel au comité. Demandez au président de mettre le [Comité](#committee) à jour.

### Un foyer est « Blocked » dans la facturation.
Lisez la raison dans la ligne. Le plus souvent, un enfant a besoin d'un destinataire de facture (voir [Familles](#families)) ou aucune cotisation n'est définie (voir [Cotisations](#fees)).

### Je ne peux pas choisir de type de licence lors de la commande.
La raison est indiquée à côté du type : la fenêtre de commande est fermée, il n'y a pas de prix, ou les membres ont déjà cette licence ou une autre licence du même groupe. Un type archivé compte encore. Les fenêtres, les prix et les groupes sont fixés par LTF Finance.

### Puis-je supprimer une licence facturée ?
Non. Une licence portée sur une facture LTF, ou sur une tâche d'impression, reste. L'administrateur de club et LTF Admin utilisent [[Common.cancellationRequestAction]]. Finance crédite ensuite les lignes facturées. Voir [Annuler une licence facturée](#cancel-licence).

### La carte imprimée est décalée.
Imprimez à 100 %, sans réduction, et demandez à la LTF un profil d'imprimante si la carte n'est pas dans la page (voir [Imprimer les cartes de licence](#print-cards)).

### Les dates s'affichent au format mm/dd/yyyy.
Les champs de date suivent la langue de votre navigateur. Réglez-le sur français, allemand, luxembourgeois ou anglais (Royaume-Uni) pour voir jour/mois/année.

### L'appel ne montre personne.
Pour un nouveau cours, ajoutez des élèves sous [[trainingAddStudents]] et enregistrez. Pour la fois suivante, inscrivez-les comme [[trainingRegulars]] dans l'[[trainingTimetable]].

### Le menu du calendrier affiche un nombre.
C'est le nombre d'événements à venir que vous pouvez voir. Le mot [[Events.calendarNavNew]] apparaît quand certains sont nouveaux pour vous.

### Comment exercer mes droits en matière de protection des données ?
Si vous pouvez vous connecter, utilisez la page décrite dans [Confidentialité et vos données](#privacy). Les membres et les parents s'adressent à leur club ou à la LTF, qui peuvent exporter ou corriger les données.

### Peut-on payer en ligne ?
Oui. Sur une facture LTF que le club doit encore payer, [[Common.payNow]] ouvre la page de la société de carte. Elle montre le numéro de facture et le montant encore ouvert. Vous saisissez la carte et confirmez. L'application indique ensuite que le paiement a réussi et que les licences sont activées. Si vous revenez sans payer, rien n'est débité. Ensuite, le bouton nomme le rôle que vous avez quitté, par exemple [[Checkout.returnClub]], [[Checkout.returnLtf]], [[Checkout.returnFinance]], [[Checkout.returnMember]] ou [[Checkout.returnOps]]. Une facture de club envoyée à un membre ne se paie pas ici. Vous pouvez toujours payer par virement. Voir [Payer la LTF](#pay-ltf).
