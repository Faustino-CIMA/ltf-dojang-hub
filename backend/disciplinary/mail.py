"""Disciplinary emails. Stacked LB, EN, DE, FR through render_system_email."""

from __future__ import annotations

from django.conf import settings

from accounts.email_layout import STACK_LANGUAGES, render_system_email
from accounts.email_utils import send_resend_email

from .recipients import display_name

PROPOSED = {
    "en": {"none": "no sanction", "suspension": "a suspension", "revocation": "a revocation"},
    "fr": {"none": "aucune sanction", "suspension": "une suspension", "revocation": "une révocation"},
    "de": {"none": "keine Sanktion", "suspension": "eine Suspendierung", "revocation": "einen Entzug"},
    "lb": {"none": "keng Sanktioun", "suspension": "eng Suspensioun", "revocation": "en Entzuch"},
}
DECISION = {
    "en": {"no_sanction": "no sanction", "suspension": "a suspension", "revocation": "a revocation"},
    "fr": {"no_sanction": "aucune sanction", "suspension": "une suspension", "revocation": "une révocation"},
    "de": {"no_sanction": "keine Sanktion", "suspension": "eine Suspendierung", "revocation": "einen Entzug"},
    "lb": {"no_sanction": "keng Sanktioun", "suspension": "eng Suspensioun", "revocation": "en Entzuch"},
}
STATUS = {
    "en": {
        "draft": "Draft",
        "notified": "Notified",
        "defense_open": "Defense open",
        "defense_closed": "Defense closed",
        "decided": "Decided",
        "appeal_open": "Appeal open",
        "appeal_decided": "Appeal decided",
        "closed": "Closed",
        "withdrawn": "Withdrawn",
    },
    "fr": {
        "draft": "Brouillon",
        "notified": "Notifié",
        "defense_open": "Défense ouverte",
        "defense_closed": "Défense close",
        "decided": "Décidé",
        "appeal_open": "Appel ouvert",
        "appeal_decided": "Appel décidé",
        "closed": "Clos",
        "withdrawn": "Retiré",
    },
    "de": {
        "draft": "Entwurf",
        "notified": "Mitgeteilt",
        "defense_open": "Verteidigung offen",
        "defense_closed": "Verteidigung geschlossen",
        "decided": "Entschieden",
        "appeal_open": "Einspruch offen",
        "appeal_decided": "Einspruch entschieden",
        "closed": "Geschlossen",
        "withdrawn": "Zurückgezogen",
    },
    "lb": {
        "draft": "Entworf",
        "notified": "Matgedeelt",
        "defense_open": "Verteidegung op",
        "defense_closed": "Verteidegung zou",
        "decided": "Entscheet",
        "appeal_open": "Appell op",
        "appeal_decided": "Appell entscheet",
        "closed": "Zou",
        "withdrawn": "Zeréckgezunn",
    },
}

COPY = {
    "notice_subject": {
        "en": "Disciplinary notice",
        "fr": "Avis disciplinaire",
        "de": "Disziplinarische Mitteilung",
        "lb": "Disziplinaresch Matdeelung",
    },
    "notice_hello": {
        "en": "Hello {name},",
        "fr": "Bonjour {name},",
        "de": "Guten Tag {name},",
        "lb": "Moien {name},",
    },
    "notice_hello_blank": {
        "en": "Hello,",
        "fr": "Bonjour,",
        "de": "Guten Tag,",
        "lb": "Moien,",
    },
    "notice_adult": {
        "en": "The federation has opened a disciplinary case about you.",
        "fr": "La fédération a ouvert un dossier disciplinaire vous concernant.",
        "de": "Der Verband hat ein Disziplinarverfahren gegen Sie eröffnet.",
        "lb": "De Verband huet en disziplinareschen Dossier iwwer Iech opgemaach.",
    },
    "notice_minor": {
        "en": "The federation has opened a disciplinary case about {member}.",
        "fr": "La fédération a ouvert un dossier disciplinaire concernant {member}.",
        "de": "Der Verband hat ein Disziplinarverfahren zu {member} eröffnet.",
        "lb": "De Verband huet en disziplinareschen Dossier iwwer {member} opgemaach.",
    },
    "notice_facts": {
        "en": "Facts: {facts}",
        "fr": "Faits : {facts}",
        "de": "Sachverhalt: {facts}",
        "lb": "Faiten: {facts}",
    },
    "notice_proposed": {
        "en": "Proposed sanction: {sanction}.",
        "fr": "Sanction proposée : {sanction}.",
        "de": "Vorgeschlagene Sanktion: {sanction}.",
        "lb": "Virgeschloe Sanktioun: {sanction}.",
    },
    "notice_deadline": {
        "en": "You can answer until the end of {date}.",
        "fr": "Vous pouvez répondre jusqu'à la fin du {date}.",
        "de": "Sie können bis zum Ende des {date} antworten.",
        "lb": "Dir kënnt bis zum Enn vum {date} äntweren.",
    },
    "notice_how": {
        "en": "Open the link to write your defense and add optional files. You may replace the defense once until that date.",
        "fr": "Ouvrez le lien pour écrire votre défense et ajouter des fichiers facultatifs. Vous pouvez remplacer la défense une fois jusqu'à cette date.",
        "de": "Öffnen Sie den Link, um Ihre Verteidigung zu schreiben und optionale Dateien hinzuzufügen. Sie können die Verteidigung bis zu diesem Datum einmal ersetzen.",
        "lb": "Maacht de Link op fir Är Verteidegung ze schreiwen an optional Fichieren derbäizesetzen. Dir kënnt d'Verteidegung bis zu deem Datum eemol ersetzen.",
    },
    "notice_regulation": {
        "en": "The current disciplinary regulation is linked from that page.",
        "fr": "Le règlement disciplinaire en vigueur est lié depuis cette page.",
        "de": "Die geltende Disziplinarordnung ist auf dieser Seite verlinkt.",
        "lb": "Dat aktuellt Disziplinarreglement ass op där Säit verlinkt.",
    },
    "notice_action": {
        "en": "Open the defense page",
        "fr": "Ouvrir la page de défense",
        "de": "Verteidigungsseite öffnen",
        "lb": "Verteidegungssäit opmaachen",
    },
    "decision_subject": {
        "en": "Disciplinary decision",
        "fr": "Décision disciplinaire",
        "de": "Disziplinarische Entscheidung",
        "lb": "Disziplinaresch Decisioun",
    },
    "decision_body": {
        "en": "The federation has recorded a decision: {decision}.",
        "fr": "La fédération a enregistré une décision : {decision}.",
        "de": "Der Verband hat eine Entscheidung festgehalten: {decision}.",
        "lb": "De Verband huet eng Decisioun festgehalen: {decision}.",
    },
    "decision_reason": {
        "en": "Reason: {reason}",
        "fr": "Motif : {reason}",
        "de": "Begründung: {reason}",
        "lb": "Grond: {reason}",
    },
    "decision_suspension": {
        "en": "Suspension dates: {start} to {end}.",
        "fr": "Dates de suspension : du {start} au {end}.",
        "de": "Zeitraum der Suspendierung: {start} bis {end}.",
        "lb": "Suspensioun: vum {start} bis den {end}.",
    },
    "decision_ban": {
        "en": "A new license is blocked until {date}.",
        "fr": "Une nouvelle licence est bloquée jusqu'au {date}.",
        "de": "Eine neue Lizenz ist bis zum {date} gesperrt.",
        "lb": "Eng nei Lizenz ass bis den {date} gespaart.",
    },
    "decision_ban_open": {
        "en": "A new license is blocked until LTF lifts the ban.",
        "fr": "Une nouvelle licence est bloquée jusqu'à ce que la fédération lève l'interdiction.",
        "de": "Eine neue Lizenz ist gesperrt, bis der Verband die Sperre aufhebt.",
        "lb": "Eng nei Lizenz ass gespaart, bis de Verband d'Spär ophieft.",
    },
    "decision_appeal": {
        "en": "You may appeal until the end of {date}.",
        "fr": "Vous pouvez faire appel jusqu'à la fin du {date}.",
        "de": "Sie können bis zum Ende des {date} Einspruch einlegen.",
        "lb": "Dir kënnt bis zum Enn vum {date} Appell aleeën.",
    },
    "decision_action": {
        "en": "Open the appeal page",
        "fr": "Ouvrir la page d'appel",
        "de": "Einspruchsseite öffnen",
        "lb": "Appellsäit opmaachen",
    },
    "reviewer_subject": {
        "en": "Disciplinary case update",
        "fr": "Mise à jour d'un dossier disciplinaire",
        "de": "Aktualisierung eines Disziplinarverfahrens",
        "lb": "Aktualiséierung vun engem disziplinareschen Dossier",
    },
    "reviewer_body": {
        "en": "A disciplinary case for {member} is now {status}.",
        "fr": "Un dossier disciplinaire pour {member} est maintenant {status}.",
        "de": "Ein Disziplinarverfahren zu {member} ist jetzt {status}.",
        "lb": "En disziplinareschen Dossier fir {member} ass elo {status}.",
    },
    "club_subject": {
        "en": "Club license notice",
        "fr": "Avis de licence du club",
        "de": "Hinweis zur Vereinslizenz",
        "lb": "Matdeelung iwwer d'Veeinslizenz",
    },
    "club_body": {
        "en": "A license matter for {member} is {status}. Dates: {dates}.",
        "fr": "Une question de licence pour {member} est {status}. Dates : {dates}.",
        "de": "Eine Lizenzangelegenheit zu {member} ist {status}. Daten: {dates}.",
        "lb": "Eng Lizenzfro fir {member} ass {status}. Datumer: {dates}.",
    },
    "club_action": {
        "en": "Open the club desk",
        "fr": "Ouvrir le bureau du club",
        "de": "Vereinsbereich öffnen",
        "lb": "Veräinsberäich opmaachen",
    },
    "reviewer_action": {
        "en": "Open the case",
        "fr": "Ouvrir le dossier",
        "de": "Fall öffnen",
        "lb": "Dossier opmaachen",
    },
    "effect_suspension_subject": {
        "en": "License suspended",
        "fr": "Licence suspendue",
        "de": "Lizenz suspendiert",
        "lb": "Lizenz suspendéiert",
    },
    "effect_reactivation_subject": {
        "en": "License restored",
        "fr": "Licence rétablie",
        "de": "Lizenz wiederhergestellt",
        "lb": "Lizenz restauréiert",
    },
    "effect_revocation_subject": {
        "en": "License revoked",
        "fr": "Licence révoquée",
        "de": "Lizenz entzogen",
        "lb": "Lizenz entzunn",
    },
    "effect_suspension_member": {
        "en": "The license is suspended until {date}. It is not valid during that time.",
        "fr": "La licence est suspendue jusqu'au {date}. Elle n'est pas valable pendant cette période.",
        "de": "Die Lizenz ist bis zum {date} suspendiert. Sie ist in dieser Zeit nicht gültig.",
        "lb": "D'Lizenz ass bis den {date} suspendéiert. Si ass an där Zäit net gülteg.",
    },
    "effect_suspension_member_open": {
        "en": "The license is suspended. It is not valid until LTF lifts the hold.",
        "fr": "La licence est suspendue. Elle n'est pas valable tant que la fédération n'a pas levé la suspension.",
        "de": "Die Lizenz ist suspendiert. Sie ist nicht gültig, bis der Verband die Sperre aufhebt.",
        "lb": "D'Lizenz ass suspendéiert. Si ass net gülteg, bis de Verband d'Spär ophieft.",
    },
    "effect_reactivation_member": {
        "en": "The license is active again, or expired if its dates have passed.",
        "fr": "La licence est de nouveau active, ou expirée si ses dates sont passées.",
        "de": "Die Lizenz ist wieder aktiv, oder abgelaufen, wenn ihre Daten vorbei sind.",
        "lb": "D'Lizenz ass erëm aktiv, oder ofgelaf wann hir Datumer eriwwer sinn.",
    },
    "effect_revocation_member": {
        "en": "The license is revoked. A new license is blocked until {date}. The fee stays paid.",
        "fr": "La licence est révoquée. Une nouvelle licence est bloquée jusqu'au {date}. Les frais restent payés.",
        "de": "Die Lizenz ist entzogen. Eine neue Lizenz ist bis zum {date} gesperrt. Die Gebühr bleibt bezahlt.",
        "lb": "D'Lizenz ass entzunn. Eng nei Lizenz ass bis den {date} gespaart. D'Gebühr bleift bezuelt.",
    },
    "effect_revocation_member_open": {
        "en": "The license is revoked. A new license is blocked until LTF lifts the ban. The fee stays paid.",
        "fr": "La licence est révoquée. Une nouvelle licence est bloquée jusqu'à ce que la fédération lève l'interdiction. Les frais restent payés.",
        "de": "Die Lizenz ist entzogen. Eine neue Lizenz ist gesperrt, bis der Verband die Sperre aufhebt. Die Gebühr bleibt bezahlt.",
        "lb": "D'Lizenz ass entzunn. Eng nei Lizenz ass gespaart, bis de Verband d'Spär ophieft. D'Gebühr bleift bezuelt.",
    },
    "effect_club": {
        "en": "A license for {member} is {status}. Dates: {dates}.",
        "fr": "Une licence pour {member} est {status}. Dates : {dates}.",
        "de": "Eine Lizenz für {member} ist {status}. Daten: {dates}.",
        "lb": "Eng Lizenz fir {member} ass {status}. Datumer: {dates}.",
    },
}


LICENSE_STATUS = {
    "en": {"suspended": "suspended", "revoked": "revoked", "active": "active", "expired": "expired"},
    "fr": {"suspended": "suspendue", "revoked": "révoquée", "active": "active", "expired": "expirée"},
    "de": {"suspended": "suspendiert", "revoked": "entzogen", "active": "aktiv", "expired": "abgelaufen"},
    "lb": {"suspended": "suspendéiert", "revoked": "entzunn", "active": "aktiv", "expired": "ofgelaf"},
}


def format_display_date(value) -> str:
    if value is None:
        return ""
    return value.strftime("%d.%m.%Y")


def _hello(language: str, name: str) -> str:
    cleaned = str(name or "").strip()
    if cleaned:
        return COPY["notice_hello"][language].format(name=cleaned)
    return COPY["notice_hello_blank"][language]


def defense_page_url(token: str) -> str:
    origin = str(getattr(settings, "FRONTEND_BASE_URL", "") or "").rstrip("/")
    locale = str(getattr(settings, "FRONTEND_DEFAULT_LOCALE", "en") or "en")
    return f"{origin}/{locale}/disciplinary/respond/{token}"


def _send(address: str, sections: list[dict], club) -> None:
    html, text = render_system_email(
        language="lb",
        club=club,
        subject=sections[0]["subject"],
        why="federation",
        federation=True,
        kind="disciplinary",
        sections=sections,
        sensitive=True,
    )
    send_resend_email(address, sections[0]["subject"], html, text)


def send_subject_notice(case, recipients: list[tuple[str, str]], token: str, *, minor: bool) -> None:
    member = case.subject_member
    facts = str(case.summary or "")
    due = format_display_date(case.defense_due_on)
    url = defense_page_url(token)
    member_name = display_name(member)
    for address, greeting_name in recipients:
        sections = []
        for language in STACK_LANGUAGES:
            paragraphs = [
                _hello(language, greeting_name),
                COPY["notice_minor"][language].format(member=member_name)
                if minor
                else COPY["notice_adult"][language],
                COPY["notice_facts"][language].format(facts=facts),
                COPY["notice_proposed"][language].format(
                    sanction=PROPOSED[language].get(case.proposed_sanction, case.proposed_sanction)
                ),
                COPY["notice_deadline"][language].format(date=due),
                COPY["notice_how"][language],
            ]
            if case.regulation_version_id:
                paragraphs.append(COPY["notice_regulation"][language])
            sections.append(
                {
                    "language": language,
                    "subject": COPY["notice_subject"][language],
                    "paragraphs": paragraphs,
                    "action_label": COPY["notice_action"][language],
                    "action_url": url,
                }
            )
        _send(address, sections, member.club)


def send_decision_notice(case, recipients: list[tuple[str, str]], token: str) -> None:
    member = case.subject_member
    url = defense_page_url(token)
    for address, greeting_name in recipients:
        sections = []
        for language in STACK_LANGUAGES:
            paragraphs = [
                _hello(language, greeting_name),
                COPY["decision_body"][language].format(
                    decision=DECISION[language].get(case.decision, case.decision)
                ),
            ]
            reason = str(case.decision_reason or "").strip()
            if reason:
                paragraphs.append(COPY["decision_reason"][language].format(reason=reason))
            if case.decision == case.Decision.SUSPENSION:
                paragraphs.append(
                    COPY["decision_suspension"][language].format(
                        start=format_display_date(case.suspension_starts_on),
                        end=format_display_date(case.suspension_ends_on),
                    )
                )
            if case.decision == case.Decision.REVOCATION and case.revocation_ban_mode == case.BanMode.OPEN_ENDED:
                paragraphs.append(COPY["decision_ban_open"][language])
            elif case.decision == case.Decision.REVOCATION and case.revocation_ban_until:
                paragraphs.append(
                    COPY["decision_ban"][language].format(date=format_display_date(case.revocation_ban_until))
                )
            if case.appeal_due_on:
                paragraphs.append(
                    COPY["decision_appeal"][language].format(date=format_display_date(case.appeal_due_on))
                )
            sections.append(
                {
                    "language": language,
                    "subject": COPY["decision_subject"][language],
                    "paragraphs": paragraphs,
                    "action_label": COPY["decision_action"][language],
                    "action_url": url,
                }
            )
        _send(address, sections, member.club)


def send_reviewer_notice(case, address: str) -> None:
    if not str(address or "").strip():
        return
    member_name = display_name(case.subject_member)
    origin = str(getattr(settings, "FRONTEND_BASE_URL", "") or "").rstrip("/")
    locale = str(getattr(settings, "FRONTEND_DEFAULT_LOCALE", "en") or "en")
    url = f"{origin}/{locale}/dashboard/ltf/disciplinary"
    sections = []
    for language in STACK_LANGUAGES:
        sentence = COPY["reviewer_body"][language].format(
            member=member_name,
            status=STATUS[language].get(case.status, case.status),
        )
        sections.append(
            {
                "language": language,
                "subject": COPY["reviewer_subject"][language],
                "paragraphs": [sentence],
                "action_label": COPY["reviewer_action"][language],
                "action_url": url,
            }
        )
    _send(address, sections, case.subject_club)


OPEN_BAN_DATES = {
    "en": "until lifted by LTF",
    "fr": "jusqu'à levée par la fédération",
    "de": "bis zur Aufhebung durch den Verband",
    "lb": "bis de Verband d'Spär ophieft",
}


def club_dates_line(case, language: str = "en") -> str:
    parts = []
    if case.defense_due_on:
        parts.append(format_display_date(case.defense_due_on))
    if case.suspension_starts_on:
        parts.append(format_display_date(case.suspension_starts_on))
    if case.suspension_ends_on:
        parts.append(format_display_date(case.suspension_ends_on))
    if case.revocation_ban_mode == case.BanMode.OPEN_ENDED and case.decision == case.Decision.REVOCATION:
        parts.append(OPEN_BAN_DATES.get(language, OPEN_BAN_DATES["en"]))
    elif case.revocation_ban_until:
        parts.append(format_display_date(case.revocation_ban_until))
    if case.appeal_due_on:
        parts.append(format_display_date(case.appeal_due_on))
    return ", ".join(parts) if parts else "—"


def club_notice_dates_line(case) -> str:
    """Club envelope dates. An open-ended ban stores a token the screen translates."""
    parts = []
    if case.defense_due_on:
        parts.append(format_display_date(case.defense_due_on))
    if case.suspension_starts_on:
        parts.append(format_display_date(case.suspension_starts_on))
    if case.suspension_ends_on:
        parts.append(format_display_date(case.suspension_ends_on))
    if case.revocation_ban_mode == case.BanMode.OPEN_ENDED and case.decision == case.Decision.REVOCATION:
        parts.append("until_lifted")
    elif case.revocation_ban_until:
        parts.append(format_display_date(case.revocation_ban_until))
    if case.appeal_due_on:
        parts.append(format_display_date(case.appeal_due_on))
    return ", ".join(parts) if parts else "—"


def send_license_effect_notices(case, effect: str) -> None:
    """Club and member notices for suspension, reactivation, and revocation."""
    from members.age import is_underage_member

    from .notices import refresh_club_notice
    from .recipients import notice_recipients

    refresh_club_notice(case)
    member = case.subject_member
    recipients = notice_recipients(member)
    minor = is_underage_member(member)
    until = None
    if effect == "suspension":
        until = case.suspension_ends_on
    elif effect == "revocation":
        until = case.revocation_ban_until
    license_status = "suspended" if effect == "suspension" else "revoked" if effect == "revocation" else "active"
    if case.license_id:
        case.license.refresh_from_db()
        license_status = case.license.status
    member_name = display_name(member)
    for address, greeting_name in recipients:
        sections = []
        for language in STACK_LANGUAGES:
            if effect == "suspension" and until:
                body = COPY["effect_suspension_member"][language].format(date=format_display_date(until))
            elif effect == "suspension":
                body = COPY["effect_suspension_member_open"][language]
            elif effect == "revocation" and case.revocation_ban_mode == case.BanMode.OPEN_ENDED:
                body = COPY["effect_revocation_member_open"][language]
            elif effect == "revocation":
                body = COPY["effect_revocation_member"][language].format(
                    date=format_display_date(until) or "—"
                )
            else:
                body = COPY["effect_reactivation_member"][language]
            paragraphs = [_hello(language, greeting_name), body]
            if minor:
                paragraphs.insert(1, COPY["notice_minor"][language].format(member=member_name))
            sections.append(
                {
                    "language": language,
                    "subject": COPY[f"effect_{effect}_subject"][language],
                    "paragraphs": paragraphs,
                }
            )
        _send(address, sections, member.club)
    if case.subject_club_id:
        for admin in case.subject_club.admins.all():
            if not str(admin.email or "").strip():
                continue
            sections = []
            for language in STACK_LANGUAGES:
                sentence = COPY["effect_club"][language].format(
                    member=member_name,
                    status=LICENSE_STATUS[language].get(license_status, license_status),
                    dates=club_dates_line(case, language),
                )
                sections.append(
                    {
                        "language": language,
                        "subject": COPY["club_subject"][language],
                        "paragraphs": [sentence],
                        "action_label": COPY["club_action"][language],
                        "action_url": f"{str(getattr(settings, 'FRONTEND_BASE_URL', '') or '').rstrip('/')}/{str(getattr(settings, 'FRONTEND_DEFAULT_LOCALE', 'en') or 'en')}/dashboard/club",
                    }
                )
            _send(admin.email, sections, case.subject_club)


def send_club_notice(case, address: str) -> None:
    if not str(address or "").strip() or case.subject_club_id is None:
        return
    member_name = display_name(case.subject_member)
    origin = str(getattr(settings, "FRONTEND_BASE_URL", "") or "").rstrip("/")
    locale = str(getattr(settings, "FRONTEND_DEFAULT_LOCALE", "en") or "en")
    url = f"{origin}/{locale}/dashboard/club"
    sections = []
    for language in STACK_LANGUAGES:
        sentence = COPY["club_body"][language].format(
            member=member_name,
            status=STATUS[language].get(case.status, case.status),
            dates=club_dates_line(case, language),
        )
        sections.append(
            {
                "language": language,
                "subject": COPY["club_subject"][language],
                "paragraphs": [sentence],
                "action_label": COPY["club_action"][language],
                "action_url": url,
            }
        )
    _send(address, sections, case.subject_club)
