"""Who competes, and the colour of the médico-sportif badge.

The stored result is a digit. This module never names that digit in words,
and it does not log the digit.
"""

from __future__ import annotations

from datetime import date

from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

_GUARDIAN_RELATIONS = ("mother", "father", "guardian")
_GUICHET = {
    "en": "https://guichet.public.lu/en/citoyens/loisirs/activites-sportives/pratique-activite-sportive/controle-medico-sportif.html",
    "fr": "https://guichet.public.lu/fr/citoyens/loisirs/activites-sportives/pratique-activite-sportive/controle-medico-sportif.html",
    "de": "https://guichet.public.lu/de/citoyens/loisirs/activites-sportives/pratique-activite-sportive/controle-medico-sportif.html",
    "lb": "https://guichet.public.lu/fr/citoyens/loisirs/activites-sportives/pratique-activite-sportive/controle-medico-sportif.html",
}
_NOTICE = {
    "en": (
        "A medical examination is now required",
        "A médico-sportif examination is now mandatory for a competition licence.",
        _GUICHET["en"],
    ),
    "fr": (
        "Un examen médical est maintenant exigé",
        "Un examen médico-sportif est maintenant obligatoire pour une licence de compétition.",
        _GUICHET["fr"],
    ),
    "de": (
        "Eine ärztliche Untersuchung ist jetzt erforderlich",
        "Eine médico-sportif Untersuchung ist jetzt für eine Wettkampflizenz Pflicht.",
        _GUICHET["de"],
    ),
    "lb": (
        "Eng medezinesch Untersuchung ass elo néideg",
        "Eng médico-sportif Untersuchung ass elo obligatoresch fir eng Kompetitiounslizenz.",
        _GUICHET["lb"],
    ),
}
_HELLO = {
    "en": ("Hello {name},", "Hello,"),
    "fr": ("Bonjour {name},", "Bonjour,"),
    "de": ("Guten Tag {name},", "Guten Tag,"),
    "lb": ("Moien {name},", "Moien,"),
}
_ADULT_LINE = {
    "en": "{hello} You are now marked as competing, so a médico-sportif examination is required.",
    "fr": "{hello} Vous êtes maintenant marqué comme membre en compétition, un examen médico-sportif est donc exigé.",
    "de": "{hello} Sie sind jetzt als Wettkampfteilnehmer markiert, deshalb ist eine médico-sportif Untersuchung Pflicht.",
    "lb": "{hello} Dir sidd elo als Member an der Competitioun markéiert, dofir ass eng médico-sportif Untersuchung obligatoresch.",
}
_MINOR_LINE = {
    "en": "{hello} {member} is now marked as competing, so a médico-sportif examination is required.",
    "fr": "{hello} {member} est maintenant marqué comme membre en compétition, un examen médico-sportif est donc exigé.",
    "de": "{hello} {member} ist jetzt als Wettkampfteilnehmer markiert, deshalb ist eine médico-sportif Untersuchung Pflicht.",
    "lb": "{hello} {member} ass elo als Member an der Competitioun markéiert, dofir ass eng médico-sportif Untersuchung obligatoresch.",
}


def age_on(born: date | None, today: date) -> int | None:
    if born is None:
        return None
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def badge_colour(outcome: int | None, reexam_year: int | None, today: date) -> str:
    """outline, green, amber, or red. No conclusion word."""
    if outcome is None or reexam_year is None:
        return "outline"
    if today > date(int(reexam_year), 12, 31):
        return "outline"
    if outcome == 0:
        return "green"
    if outcome in (1, 2):
        return "amber"
    if outcome == 3:
        return "red"
    return "outline"


def _read_only(request) -> bool:
    if request is None:
        return False
    if getattr(request, "desk_read_only", False):
        return True
    django_request = getattr(request, "_request", None)
    return bool(django_request is not None and getattr(django_request, "desk_read_only", False))


def _club_admin_of(user, member) -> bool:
    club_id = getattr(member, "club_id", None)
    if not club_id or getattr(user, "role", "") != "club_admin":
        return False
    return member.club.admins.filter(pk=user.pk).exists()


def may_set_competing(user, member, request=None) -> bool:
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if _read_only(request):
        return False
    role = getattr(user, "role", "")
    if role == "ltf_admin":
        return True
    return _club_admin_of(user, member)


def may_see_digit(user, member) -> bool:
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "role", "") == "ltf_admin":
        return True
    return _club_admin_of(user, member)


def is_guardian_of(user, member) -> bool:
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    from clubmgmt.models import MemberContact
    from clubmgmt.onboarding_models import OnboardingApplicant

    contacts = MemberContact.objects.filter(member=member, relation__in=_GUARDIAN_RELATIONS)
    if contacts.filter(person__user_id=user.id).exists():
        return True
    if contacts.filter(person__converted_member__user_id=user.id).exists():
        return True
    child_forms = OnboardingApplicant.objects.filter(member=member, role=OnboardingApplicant.Role.CHILD).values(
        "submission_id"
    )
    return OnboardingApplicant.objects.filter(
        submission_id__in=child_forms,
        role=OnboardingApplicant.Role.GUARDIAN,
        member__user_id=user.id,
    ).exists()


def may_see_colour(user, member) -> bool:
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if may_see_digit(user, member):
        return True
    if getattr(member, "user_id", None) == user.id:
        return True
    return is_guardian_of(user, member)


def _outcome_row(member):
    from clubmgmt.models import MedicoOutcome

    try:
        return member.medico_outcome
    except MedicoOutcome.DoesNotExist:
        return None


def viewer_scope(user, request=None) -> dict:
    """One lookup for a whole member list, so the badge does not add a query per row."""
    scope = {
        "user_id": None,
        "read_only": _read_only(request),
        "ltf": False,
        "club_ids": set(),
        "guardian_ids": set(),
    }
    if user is None or not getattr(user, "is_authenticated", False):
        return scope
    scope["user_id"] = user.id
    role = getattr(user, "role", "")
    if role == "ltf_admin":
        scope["ltf"] = True
    elif role == "club_admin":
        from clubs.models import Club

        scope["club_ids"] = set(Club.objects.filter(admins=user).values_list("id", flat=True))
    from clubmgmt.models import MemberContact
    from clubmgmt.onboarding_models import OnboardingApplicant

    contact_ids = MemberContact.objects.filter(
        relation__in=_GUARDIAN_RELATIONS, person__user_id=user.id
    ).values_list("member_id", flat=True)
    converted_ids = MemberContact.objects.filter(
        relation__in=_GUARDIAN_RELATIONS, person__converted_member__user_id=user.id
    ).values_list("member_id", flat=True)
    child_ids = OnboardingApplicant.objects.filter(
        role=OnboardingApplicant.Role.CHILD,
        member_id__isnull=False,
        submission_id__in=OnboardingApplicant.objects.filter(
            role=OnboardingApplicant.Role.GUARDIAN, member__user_id=user.id
        ).values("submission_id"),
    ).values_list("member_id", flat=True)
    scope["guardian_ids"] = set(contact_ids) | set(converted_ids) | set(child_ids)
    return scope


def competing_payload(member, scope: dict) -> dict:
    """Fields the viewer may receive. Missing keys mean the viewer sees nothing."""
    user_id = scope.get("user_id")
    if user_id is None:
        return {}
    club_id = getattr(member, "club_id", None)
    is_admin = bool(scope.get("ltf")) or club_id in scope.get("club_ids", set())
    can_colour = is_admin or getattr(member, "user_id", None) == user_id or member.id in scope.get("guardian_ids", set())
    if not is_admin and not can_colour:
        return {}
    payload: dict = {}
    if is_admin and not scope.get("read_only"):
        payload["can_set_competing"] = True
    if not can_colour and not is_admin:
        return payload
    payload["is_competing"] = bool(member.is_competing)
    row = _outcome_row(member)
    if is_admin:
        payload["medico_digit"] = row.outcome if row is not None else None
        payload["examined_on"] = row.examined_on.isoformat() if row is not None else None
        payload["reexam_year"] = row.reexam_year if row is not None else None
    if can_colour and (member.is_competing or row is not None):
        payload["competing_badge"] = badge_colour(
            row.outcome if row is not None else None,
            row.reexam_year if row is not None else None,
            timezone.localdate(),
        )
        if row is not None and "examined_on" not in payload:
            payload["examined_on"] = row.examined_on.isoformat()
            payload["reexam_year"] = row.reexam_year
    if getattr(member, "_guardian_email_missing", False):
        payload["guardian_email_missing"] = True
    return payload


def store_outcome(member, digit: int, examined_on: date, reexam_year: int):
    from clubmgmt.models import MedicoOutcome

    if digit not in (0, 1, 2, 3):
        raise PermissionDenied(detail="not_allowed")
    if reexam_year < 1900 or reexam_year > 2200:
        raise PermissionDenied(detail="not_allowed")
    row, _created = MedicoOutcome.objects.update_or_create(
        member=member,
        defaults={"outcome": digit, "examined_on": examined_on, "reexam_year": reexam_year},
    )
    member._state.fields_cache.pop("medico_outcome", None)
    if has_valid_medico(member):
        resolve_medico_exam_notice(member)
    return row


def has_valid_medico(member, today: date | None = None) -> bool:
    """True when a stored result is still inside its re-exam year."""
    today = today or timezone.localdate()
    row = _outcome_row(member)
    if row is None or row.reexam_year is None:
        return False
    return today <= date(int(row.reexam_year), 12, 31)


def resolve_medico_exam_notice(member) -> None:
    from .models import AdminNotice

    AdminNotice.objects.filter(
        member=member,
        kind=AdminNotice.Kind.MEDICO_EXAM,
        resolved_at__isnull=True,
    ).update(resolved_at=timezone.now())


def member_display_name(member) -> str:
    return f"{member.first_name} {member.last_name}".strip()


def guichet_url(language: str) -> str:
    return _GUICHET.get(language) or _GUICHET["fr"]


def _hello(language: str, name: str) -> str:
    named, blank = _HELLO[language]
    cleaned = str(name or "").strip()
    return named.format(name=cleaned) if cleaned else blank


def _language(member) -> str:
    from clubs.document_copy import resolve_document_language

    return resolve_document_language(member=member, club=getattr(member, "club", None))


def _remember(found: dict[str, tuple[str, str]], email: str, name: str) -> None:
    address = str(email or "").strip()
    if not address:
        return
    key = address.lower()
    cleaned = str(name or "").strip()
    previous = found.get(key)
    if previous is None or (cleaned and not previous[1]):
        found[key] = (address if previous is None else previous[0], cleaned or (previous[1] if previous else ""))


def guardian_recipients(member) -> list[tuple[str, str]]:
    """Guardian emails with the best name we have, one row per address."""
    from clubmgmt.models import MemberContact
    from clubmgmt.onboarding_models import OnboardingApplicant

    found: dict[str, tuple[str, str]] = {}
    contacts = MemberContact.objects.filter(member=member, relation__in=_GUARDIAN_RELATIONS).select_related(
        "person", "person__converted_member"
    )
    for contact in contacts:
        person = contact.person
        name = f"{person.first_name} {person.last_name}".strip()
        if not name and person.converted_member_id:
            name = member_display_name(person.converted_member)
        for row in person.emails.all():
            _remember(found, row.email, name)
    child_forms = OnboardingApplicant.objects.filter(member=member, role=OnboardingApplicant.Role.CHILD)
    guardians = OnboardingApplicant.objects.filter(
        submission_id__in=child_forms.values("submission_id"),
        role=OnboardingApplicant.Role.GUARDIAN,
    ).select_related("member", "submission")
    for guardian in guardians:
        name = member_display_name(guardian.member) if guardian.member_id else ""
        email = ""
        if guardian.member_id:
            email = str(guardian.member.email or "")
        if not email:
            email = str(getattr(guardian.submission, "email", "") or "")
        _remember(found, email, name)
    return list(found.values())


def _guardian_emails(member) -> list[str]:
    return [email for email, _name in guardian_recipients(member)]


def notify_competing_turned_on(member) -> None:
    """Tell a competing member aged 7 through 50. A minor's email goes to the guardians."""
    from accounts.email_utils import send_resend_email

    from .models import AdminNotice

    today = timezone.localdate()
    age = age_on(member.date_of_birth, today)
    if age is None or age < 7 or age > 50:
        return
    if has_valid_medico(member, today):
        return
    notice = AdminNotice.objects.filter(
        member=member,
        kind=AdminNotice.Kind.MEDICO_EXAM,
        resolved_at__isnull=True,
    ).first()
    if notice is None:
        AdminNotice.objects.create(
            kind=AdminNotice.Kind.MEDICO_EXAM,
            club_id=member.club_id,
            member=member,
        )
    else:
        notice.opened_at = timezone.now()
        notice.save(update_fields=["opened_at"])
    from accounts.email_layout import STACK_LANGUAGES, render_system_email

    def send_to(address: str, greeting_name: str, minor: bool) -> None:
        sections = []
        member_name = member_display_name(member)
        for language in STACK_LANGUAGES:
            subject, _sentence, link = _NOTICE[language]
            hello = _hello(language, greeting_name)
            if minor:
                sentence = _MINOR_LINE[language].format(hello=hello, member=member_name or "the member")
            else:
                sentence = _ADULT_LINE[language].format(hello=hello)
            sections.append(
                {
                    "language": language,
                    "subject": subject,
                    "paragraphs": [sentence],
                    "action_url": link,
                    "reminder": {"summary": sentence},
                }
            )
        html, text = render_system_email(
            language="lb",
            club=member.club,
            subject=sections[0]["subject"],
            why="federation",
            federation=True,
            kind="competing",
            sections=sections,
        )
        send_resend_email(address, sections[0]["subject"], html, text)

    if age < 18:
        recipients = guardian_recipients(member)
        if not recipients:
            member._guardian_email_missing = True
            return
        for address, name in recipients:
            send_to(address, name, True)
        return
    if str(member.email or "").strip():
        send_to(member.email, member_display_name(member), False)
