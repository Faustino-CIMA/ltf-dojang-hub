"""Read a club médico-sportif list in memory and keep only a digit, a date, and a year.

The file is not stored, logged, or cached. A preview token remembers member ids
and digits until the reader confirms or cancels.
"""

from __future__ import annotations

import re
import secrets
from datetime import date
from io import BytesIO

from django.core.cache import cache

from members.competing import badge_colour, store_outcome
from members.ssn_identity import ssn_hmac

TITLE = "Conclusions des examens médico-sportif"
FOOTER = "Service Médico-Sportif"
HEADERS = (
    "Nom Prénom",
    "Matricule",
    "Date de naissance",
    "Discipline(s)",
    "Date de l'examen",
    "Conclusion",
    "Date de réexamen",
)
_CONCLUSIONS = (
    ("Apte temporairement", 1),
    ("Inapte temporairement", 2),
    ("Inapte", 3),
    ("Apte", 0),
)
_CACHE = "medico-list:"
_TTL = 600


class ListRefused(Exception):
    def __init__(self, code: str):
        self.code = code


def _text(data: bytes) -> str:
    from pypdf import PdfReader

    try:
        reader = PdfReader(BytesIO(data))
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception as exc:
        raise ListRefused("list_unreadable") from exc


def _day(value: str) -> date | None:
    match = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", value or "")
    if match is None:
        return None
    day, month, year = (int(part) for part in match.groups())
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _parse_row(line: str) -> dict | None:
    work = " ".join(line.replace("|", " ").split())
    if not work or "Matricule" in work:
        return None
    year = None
    match = re.search(r"(\d{4})$", work)
    if match is not None:
        year = int(match.group(1))
        work = work[: match.start()].strip()
    digit = None
    for phrase, value in _CONCLUSIONS:
        if work.endswith(phrase):
            digit = value
            work = work[: -len(phrase)].strip()
            break
    exam = None
    match = re.search(r"(\d{2}/\d{2}/\d{4})$", work)
    if match is not None:
        exam = _day(match.group(1))
        work = work[: match.start()].strip()
    parts = work.rsplit(" ", 1)
    discipline = parts[-1] if parts else ""
    work = parts[0] if len(parts) == 2 else ""
    born = None
    match = re.search(r"(\d{2}/\d{2}/\d{4})$", work)
    if match is not None:
        born = _day(match.group(1))
        work = work[: match.start()].strip()
    matricule = ""
    match = re.search(r"(\d+)$", work)
    if match is not None:
        matricule = match.group(1)
        work = work[: match.start()].strip()
    if not discipline and not matricule:
        return None
    return {
        "matricule": matricule,
        "born": born,
        "discipline": discipline,
        "exam": exam,
        "digit": digit,
        "year": year,
    }


def _rows(text: str) -> list[dict]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    start = 0
    for index, line in enumerate(lines):
        if "Matricule" in line and "Conclusion" in line:
            start = index + 1
            break
    parsed = []
    for line in lines[start:]:
        if FOOTER in line or line.startswith("Page "):
            break
        row = _parse_row(line)
        if row is not None:
            parsed.append(row)
    return parsed


def _usable(row: dict) -> bool:
    return (
        len(row["matricule"]) == 13
        and row["matricule"].isdigit()
        and row["born"] is not None
        and row["exam"] is not None
        and row["digit"] is not None
        and row["year"] is not None
        and 1900 <= row["year"] <= 2200
    )


def read_list(data: bytes, club) -> dict:
    """Return matches for one club. The bytes are not kept."""
    from .models import MemberRecord

    text = _text(data)
    if TITLE not in text or FOOTER not in text or any(header not in text for header in HEADERS):
        raise ListRefused("list_unreadable")
    club_name = str(getattr(club, "name", "") or "").strip()
    if not club_name or text.casefold().count(club_name.casefold()) < 2:
        raise ListRefused("club_mismatch")
    matched = []
    unmatched = 0
    for row in _rows(text):
        if "taekwondo" not in row["discipline"].casefold():
            continue
        if not _usable(row):
            unmatched += 1
            continue
        record = (
            MemberRecord.objects.select_related("member")
            .filter(ssn_key=ssn_hmac("LU", row["matricule"]), member__club_id=club.id)
            .first()
        )
        if record is None or record.member.date_of_birth != row["born"]:
            unmatched += 1
            continue
        matched.append(
            {
                "member_id": record.member_id,
                "digit": row["digit"],
                "examined_on": row["exam"].isoformat(),
                "reexam_year": row["year"],
            }
        )
    return {"matched": matched, "unmatched": unmatched}


def remember(actor_id: int, club_id: int, scope: str, member_id: int | None, rows: list[dict]) -> str:
    token = secrets.token_urlsafe(24)
    cache.set(
        _CACHE + token,
        {
            "actor_id": actor_id,
            "club_id": club_id,
            "scope": scope,
            "member_id": member_id,
            "rows": rows,
        },
        _TTL,
    )
    return token


def forget(token: str, actor_id: int) -> None:
    key = _CACHE + str(token or "")
    payload = cache.get(key)
    if not payload or payload.get("actor_id") != actor_id:
        return
    cache.delete(key)


def confirm(token: str, actor_id: int) -> dict | None:
    key = _CACHE + str(token or "")
    payload = cache.get(key)
    if not payload or payload.get("actor_id") != actor_id:
        return None
    cache.delete(key)
    from django.utils import timezone

    from members.models import Member

    written = []
    today = timezone.localdate()
    for row in payload.get("rows") or []:
        member = Member.objects.filter(pk=row["member_id"], club_id=payload["club_id"]).first()
        if member is None:
            continue
        store_outcome(member, int(row["digit"]), date.fromisoformat(row["examined_on"]), int(row["reexam_year"]))
        written.append(
            {
                "member_id": member.id,
                "colour": badge_colour(int(row["digit"]), int(row["reexam_year"]), today),
            }
        )
    return {
        "scope": payload["scope"],
        "member_id": payload.get("member_id"),
        "rows": written,
    }
