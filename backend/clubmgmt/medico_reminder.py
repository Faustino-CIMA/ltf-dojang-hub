"""1 November reminder for club admins. Members are emailed only when an admin asks.

Nothing here writes a conclusion word or a digit into an email, a notice, or a log.
"""

from __future__ import annotations

from datetime import date

from django.conf import settings
from django.utils import timezone

from members.competing import _hello, age_on, badge_colour, guichet_url, guardian_recipients, member_display_name

_ADMIN = {
    "en": (
        "Competing members may need an examination",
        "Open the list of competing members aged 7 to 50 who may need a médico-sportif examination.",
    ),
    "fr": (
        "Des membres en compétition peuvent avoir besoin d'un examen",
        "Ouvrez la liste des membres en compétition de 7 à 50 ans qui peuvent avoir besoin d'un examen médico-sportif.",
    ),
    "de": (
        "Wettkampfteilnehmer können eine Untersuchung brauchen",
        "Öffnen Sie die Liste der Wettkampfteilnehmer von 7 bis 50 Jahren, die eine médico-sportif Untersuchung brauchen können.",
    ),
    "lb": (
        "Memberen an der Competitioun kënnen eng Untersuchung brauchen",
        "Maacht d'Lëscht vun de Memberen an der Competitioun vu 7 bis 50 Joer op, déi eng médico-sportif Untersuchung brauche kënnen.",
    ),
}
_MEMBER = {
    "en": (
        "A medical examination may be needed",
        "A médico-sportif examination may be needed for a competition licence.",
    ),
    "fr": (
        "Un examen médical peut être nécessaire",
        "Un examen médico-sportif peut être nécessaire pour une licence de compétition.",
    ),
    "de": (
        "Eine ärztliche Untersuchung kann nötig sein",
        "Eine médico-sportif Untersuchung kann für eine Wettkampflizenz nötig sein.",
    ),
    "lb": (
        "Eng medezinesch Untersuchung kann néideg sinn",
        "Eng médico-sportif Untersuchung kann fir eng Kompetitiounslizenz néideg sinn.",
    ),
}


def coming_year(today: date) -> int:
    """On 1 November the coming year is the next calendar year."""
    if today.month >= 11:
        return today.year + 1
    return today.year


def season_year(today: date) -> int:
    """The November of this season. January still belongs to the November just passed."""
    if today.month >= 11:
        return today.year
    return today.year - 1


def needs_exam(outcome: int | None, reexam_year: int | None, today: date) -> bool:
    coming = coming_year(today)
    if outcome is None or reexam_year is None:
        return True
    if today > date(int(reexam_year), 12, 31):
        return True
    if int(reexam_year) <= coming:
        return True
    return outcome in (1, 2)


def _club_language(club) -> str:
    from clubs.document_copy import resolve_document_language

    return resolve_document_language(club=club)


def _page_url(club, language: str) -> str:
    base = str(getattr(settings, "FRONTEND_BASE_URL", "") or "").rstrip("/")
    return f"{base}/{language}/dashboard/club/medico-reminders?club={club.id}"


def notify_club_admins(today: date | None = None) -> int:
    """Tell each club's admins once per year. Does not email members."""
    from accounts.email_utils import send_resend_email

    from members.models import AdminNotice

    from .models import MedicoReminderYear

    today = today or timezone.localdate()
    told = 0
    from clubs.models import Club

    for club in Club.objects.filter(is_active=True).prefetch_related("admins"):
        _row, created = MedicoReminderYear.objects.get_or_create(club=club, year=today.year)
        if not created:
            continue
        from accounts.email_layout import STACK_LANGUAGES, localized_url, render_system_email

        link = _page_url(club, "lb")
        sections = []
        for language in STACK_LANGUAGES:
            subject, sentence = _ADMIN[language]
            sections.append(
                {
                    "language": language,
                    "subject": subject,
                    "paragraphs": [sentence],
                    "action_url": localized_url(link, language),
                    "reminder": {"summary": sentence},
                }
            )
        html, text = render_system_email(
            language="lb",
            club=club,
            subject=sections[0]["subject"],
            why="club",
            kind="medico_admin",
            sections=sections,
        )
        subject = sections[0]["subject"]
        for admin in club.admins.all():
            address = str(getattr(admin, "email", "") or "").strip()
            if address:
                send_resend_email(address, subject, html, text)
        if not AdminNotice.objects.filter(
            club=club,
            kind=AdminNotice.Kind.MEDICO_REMINDER,
            resolved_at__isnull=True,
        ).exists():
            AdminNotice.objects.create(
                kind=AdminNotice.Kind.MEDICO_REMINDER,
                club=club,
            )
        told += 1
    return told


def _outcome(member):
    from .models import MedicoOutcome

    try:
        return member.medico_outcome
    except MedicoOutcome.DoesNotExist:
        return None


def reminder_rows(club, today: date | None = None) -> list[dict]:
    from members.models import Member

    from .models import MedicoReminder

    today = today or timezone.localdate()
    season = season_year(today)
    reminded = {
        row.member_id: row.sent_on
        for row in MedicoReminder.objects.filter(member__club=club, season_year=season)
    }
    rows = []
    members = Member.objects.filter(club=club, is_competing=True, is_active=True).select_related("medico_outcome")
    for member in members.order_by("last_name", "first_name", "id"):
        age = age_on(member.date_of_birth, today)
        if age is None or age < 7 or age > 50:
            continue
        outcome = _outcome(member)
        digit = outcome.outcome if outcome is not None else None
        year = outcome.reexam_year if outcome is not None else None
        if not needs_exam(digit, year, today):
            continue
        sent = reminded.get(member.id)
        rows.append(
            {
                "id": member.id,
                "last_name": member.last_name,
                "first_name": member.first_name,
                "colour": badge_colour(digit, year, today),
                "reminded_on": sent.isoformat() if sent else None,
                "selected": sent is None,
            }
        )
    return rows


def send_reminders(club, member_ids: list[int], actor, today: date | None = None) -> int:
    """Email the selected members. A minor's email goes to the guardians, not the child."""
    from accounts.email_utils import send_resend_email

    from members.models import Member

    from .models import MedicoReminder

    today = today or timezone.localdate()
    season = season_year(today)
    allowed = {row["id"] for row in reminder_rows(club, today)}
    sent = 0
    for member_id in member_ids:
        if member_id not in allowed:
            continue
        member = Member.objects.select_related("club").filter(pk=member_id, club=club).first()
        if member is None:
            continue
        from accounts.email_layout import STACK_LANGUAGES, render_system_email

        age = age_on(member.date_of_birth, today)
        minor = age is not None and age < 18
        if minor:
            recipients = guardian_recipients(member)
        else:
            address = str(member.email or "").strip()
            recipients = [(address, member_display_name(member))] if address else []
        if not recipients:
            continue
        member_name = member_display_name(member)
        for address, greeting_name in recipients:
            sections = []
            for language in STACK_LANGUAGES:
                subject, sentence = _MEMBER[language]
                hello = _hello(language, greeting_name)
                if minor and member_name:
                    sentence = f"{hello} {member_name}: {sentence}"
                else:
                    sentence = f"{hello} {sentence}"
                sections.append(
                    {
                        "language": language,
                        "subject": subject,
                        "paragraphs": [sentence],
                        "action_url": guichet_url(language),
                        "reminder": {"summary": sentence},
                    }
                )
            html, text = render_system_email(
                language="lb",
                club=club,
                subject=sections[0]["subject"],
                why="club",
                kind="medico_member",
                sections=sections,
            )
            send_resend_email(address, sections[0]["subject"], html, text)
        MedicoReminder.objects.update_or_create(
            member=member,
            season_year=season,
            defaults={"sent_on": today, "sent_by": actor},
        )
        sent += 1
    return sent
