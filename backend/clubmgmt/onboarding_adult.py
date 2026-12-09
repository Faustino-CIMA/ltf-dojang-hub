"""Store one adult join application. It does not create a member."""

import hashlib
import io
import json
from datetime import date, datetime

from django.db import transaction
from django.utils import timezone
from PIL import Image

from clubs.iso3166 import normalize_country_code
from members.models import Member
from members.ssn_countries import COUNTRIES, SsnError, birth_agrees, validate_ssn

from .models import MemberContact
from .onboarding_code import JoinCodeError
from .onboarding_invite import close_invite_token
from .onboarding_resume import RESUME_PLACEHOLDER, read_resume
from .onboarding_invite import invite_state
from .onboarding_models import (
    ClubOnboardingSettings,
    HealthQuestion,
    JoinEmailProof,
    JoinInvite,
    OnboardingSubmission,
)
from .publication import publication_social_allowed

FILE_LIMIT = 8 * 1024 * 1024
SIGNATURE_LIMIT = 2 * 1024 * 1024
SUMMARY_LIMIT = 1000
_PHOTO_TYPES = {"image/jpeg", "image/png", "image/webp"}
_MEDICO_TYPES = _PHOTO_TYPES | {"application/pdf"}
_PHOTO_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
_MEDICO_SUFFIXES = _PHOTO_SUFFIXES | {".pdf"}
_RELATIONS = {choice for choice, _label in MemberContact.Relation.choices}


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _flag(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def _clip(value, limit: int) -> str:
    return str(value or "").strip()[:limit]


def _load(value, fallback, code: str):
    if isinstance(value, (dict, list)):
        return value
    if not str(value or "").strip():
        return fallback
    try:
        return json.loads(value)
    except json.JSONDecodeError as exc:
        raise JoinCodeError(code, 400) from exc


def _years(born: date, today: date) -> int:
    years = today.year - born.year
    if (today.month, today.day) < (born.month, born.day):
        years -= 1
    return years


def _names_match(last_name: str, first_name: str, typed: str) -> bool:
    parts = typed.split()
    last_parts = last_name.split()
    if len(parts) <= len(last_parts):
        return False
    typed_last = Member.normalize_last_name(" ".join(parts[: len(last_parts)]))
    typed_first = Member.normalize_first_name(" ".join(parts[len(last_parts) :]))
    return typed_last == last_name and typed_first == first_name


def _has_ink(data: bytes) -> bool:
    try:
        image = Image.open(io.BytesIO(data)).convert("RGBA")
    except Exception:
        return False
    pixels = list(image.getdata())
    if not pixels:
        return False
    visible = [pixel for pixel in pixels if pixel[3] > 16]
    if not visible:
        return False
    if len(visible) < len(pixels):
        return True
    corner = pixels[0]
    return any(
        abs(pixel[0] - corner[0]) + abs(pixel[1] - corner[1]) + abs(pixel[2] - corner[2]) > 24 for pixel in pixels
    )


def _suffix(upload) -> str:
    name = str(getattr(upload, "name", "") or "").lower()
    content = str(getattr(upload, "content_type", "") or "").split(";")[0].strip().lower()
    suffix = ""
    if "." in name:
        suffix = name[name.rfind(".") :][:10]
    if content in allowed or suffix in {".jpg", ".jpeg", ".png", ".webp", ".pdf"}:
        return suffix if suffix in {".jpg", ".jpeg", ".png", ".webp", ".pdf"} else ".bin"
    return ""


def _file_ok(upload, data: bytes, types: set[str], suffixes: set[str]) -> bool:
    if not data:
        return False
    content = str(getattr(upload, "content_type", "") or "").split(";")[0].strip().lower()
    name = str(getattr(upload, "name", "") or "").lower()
    suffix = name[name.rfind(".") :] if "." in name else ""
    return content in types or suffix in suffixes


def _club_for_submit(token: str):
    kind, club = invite_state(token)
    if kind == "open":
        return club
    # Confirming an invite marks it used. The proof, not a second visit, files the application.
    if kind == "invite_used":
        invite = JoinInvite.objects.select_related("club").filter(token_hash=_digest(token)).first()
        if (
            invite is not None
            and invite.club.is_active
            and not invite.revoked_at
            and invite.expires_at > timezone.now()
        ):
            return invite.club
        raise JoinCodeError("invite_used", 410)
    status = 404 if kind == "not_found" else 410
    raise JoinCodeError(kind, status)


def resolve_proof(request, club, token: str, raw) -> JoinEmailProof:
    text = str(raw or "").strip()
    if text and text != RESUME_PLACEHOLDER:
        try:
            return _proof(club, text)
        except JoinCodeError:
            pass
    resumed = read_resume(request, token)
    if resumed is not None and resumed.club_id == club.id:
        return resumed
    raise JoinCodeError("email_unverified", 403)


def _proof(club, raw: str) -> JoinEmailProof:
    token = str(raw or "").strip()
    if not token:
        raise JoinCodeError("email_unverified", 403)
    row = (
        JoinEmailProof.objects.filter(
            club=club,
            token_hash=_digest(token),
            used_at__isnull=True,
            expires_at__gt=timezone.now(),
        )
        .order_by("-id")
        .first()
    )
    if row is None:
        raise JoinCodeError("email_unverified", 403)
    return row


def _address(raw) -> dict:
    loaded = raw if isinstance(raw, dict) else _load(raw, {}, "address_required")
    if not isinstance(loaded, dict):
        raise JoinCodeError("address_required", 400)
    country = normalize_country_code(loaded.get("country") or "LU")
    if len(country) != 2 or not country.isalpha():
        country = "LU"
    postal = _clip(loaded.get("postal_code"), 12)
    locality = _clip(loaded.get("locality"), 80)
    street = _clip(loaded.get("street"), 120)
    house = _clip(loaded.get("house_number"), 20)
    if not postal or not locality or not street or not house:
        raise JoinCodeError("address_required", 400)
    from members.person_data import postal_code_problem

    postal_problem = postal_code_problem(postal, country)
    if postal_problem:
        raise JoinCodeError(postal_problem, 400, "postal_code")
    return {
        "postal_code": postal,
        "locality": locality,
        "street": street,
        "house_number": house,
        "line2": _clip(loaded.get("line2"), 120),
        "country": country,
        "use_for_invoice": True,
    }


def _contacts(raw) -> list[dict]:
    loaded = raw if isinstance(raw, list) else _load(raw, [], "contact_invalid")
    if not isinstance(loaded, list) or len(loaded) > 3:
        raise JoinCodeError("contact_invalid", 400)
    contacts = []
    for row in loaded:
        if not isinstance(row, dict):
            raise JoinCodeError("contact_invalid", 400)
        last_name = Member.normalize_last_name(row.get("last_name"))
        first_name = Member.normalize_first_name(row.get("first_name"))
        relation = _clip(row.get("relation"), 20)
        phone = _clip(row.get("phone"), 40)
        if not any((last_name, first_name, relation, phone)):
            continue
        if not last_name or not first_name or relation not in _RELATIONS or not phone:
            raise JoinCodeError("contact_invalid", 400)
        from members.person_data import name_code, phone_code

        for field_name, value in (("contact_last_name", last_name), ("contact_first_name", first_name)):
            code = name_code(value)
            if code:
                raise JoinCodeError(code, 400, field_name)
        phone_problem = phone_code(phone)
        if phone_problem:
            raise JoinCodeError(phone_problem, 400, "contact_phone")
        contacts.append(
            {
                "last_name": last_name,
                "first_name": first_name,
                "relation": relation,
                "phone": phone,
                "is_primary": not contacts,
            }
        )
    return contacts


def _publication(raw) -> dict:
    try:
        loaded = raw if isinstance(raw, dict) else _load(raw, {}, "address_required")
    except JoinCodeError:
        loaded = {}
    if not isinstance(loaded, dict):
        loaded = {}
    return {
        "publish_social": publication_social_allowed(loaded),
        "publish_webpage": _flag(loaded.get("publish_webpage")),
        "publish_print": _flag(loaded.get("publish_print")),
    }


def _health(data) -> tuple[bool, list[str], str]:
    questions = list(HealthQuestion.objects.all())
    known = {row.code for row in questions}
    loaded = data.get("health_codes")
    if isinstance(loaded, str):
        loaded = _load(loaded, [], "health_unknown")
    if loaded is None:
        loaded = []
    if not isinstance(loaded, list):
        raise JoinCodeError("health_unknown", 400)
    chosen = []
    for item in loaded:
        code = str(item or "").strip()
        if not code:
            continue
        if code not in known or code in chosen:
            if code not in known:
                raise JoinCodeError("health_unknown", 400)
            continue
        chosen.append(code)
    codes = [row.code for row in questions if row.code in set(chosen)]
    none = _flag(data.get("health_none"))
    summary = _clip(data.get("medical_summary"), SUMMARY_LIMIT)
    if none and codes:
        raise JoinCodeError("health_conflict", 400)
    if "other" in codes and not summary:
        raise JoinCodeError("summary_required", 400)
    if summary and "other" not in codes:
        raise JoinCodeError("summary_refused", 400)
    if (none or codes or summary) and not _flag(data.get("health_consent")):
        raise JoinCodeError("health_consent", 400)
    return none, codes, summary


def submit_adult(request, token: str) -> OnboardingSubmission:
    club = _club_for_submit(token)
    data = request.data
    proof = resolve_proof(request, club, token, data.get("proof"))
    last_name = Member.normalize_last_name(data.get("last_name"))
    first_name = Member.normalize_first_name(data.get("first_name"))
    if not last_name or not first_name:
        raise JoinCodeError("name_required", 400)
    from members.person_data import dob_code, name_code, phone_code

    for field_name, value in (("last_name", last_name), ("first_name", first_name)):
        code = name_code(value)
        if code:
            raise JoinCodeError(code, 400, field_name)
    try:
        born = datetime.strptime(_clip(data.get("date_of_birth"), 10), "%Y-%m-%d").date()
    except ValueError as exc:
        raise JoinCodeError("dob_invalid", 400, "date_of_birth") from exc
    if dob_code(born):
        raise JoinCodeError("dob_invalid", 400, "date_of_birth")
    today = timezone.localdate()
    if _years(born, today) < 18:
        raise JoinCodeError("age_child", 400)
    sex = _clip(data.get("sex"), 1).upper()
    if sex not in {"M", "F"}:
        raise JoinCodeError("sex_invalid", 400)
    nationality = normalize_country_code(data.get("nationality"))
    if len(nationality) != 2 or not nationality.isalpha():
        raise JoinCodeError("nationality_invalid", 400)
    country = _clip(data.get("ssn_country"), 2).upper()
    if country not in COUNTRIES:
        raise JoinCodeError("ssn_country", 400)
    try:
        number = validate_ssn(country, data.get("social_security_number"))
    except SsnError as exc:
        if exc.ssn_code == "country":
            raise JoinCodeError("ssn_country", 400) from exc
        raise JoinCodeError("ssn_invalid", 400) from exc
    if not number:
        raise JoinCodeError("ssn_invalid", 400)
    if not birth_agrees(country, number, born):
        raise JoinCodeError("ssn_invalid", 400)
    from members.ssn_identity import member_ssn_taken, ssn_hmac, submission_ssn_taken

    if member_ssn_taken(country, number) or submission_ssn_taken(country, number):
        raise JoinCodeError("ssn_unaccepted", 400)
    address = _address(data.get("address"))
    home = _clip(data.get("phone_home"), 40)
    mobile = _clip(data.get("phone_mobile"), 40)
    if not home and not mobile:
        raise JoinCodeError("phone_required", 400)
    for field_name, phone_number in (("phone_home", home), ("phone_mobile", mobile)):
        problem = phone_code(phone_number)
        if problem:
            raise JoinCodeError(problem, 400, field_name)
    phones = []
    if home:
        phones.append({"label": "home", "number": home})
    if mobile:
        phones.append({"label": "mobile", "number": mobile})
    contacts = _contacts(data.get("emergency"))
    publication = _publication(data.get("publication"))
    none, codes, summary = _health(data)
    consent = _flag(data.get("health_consent"))
    typed = " ".join(str(data.get("signer_name") or "").split())
    if not typed:
        raise JoinCodeError("signer_required", 400)
    if not _names_match(last_name, first_name, typed):
        raise JoinCodeError("signer_mismatch", 400)
    signature = _required_signature(request.FILES.get("signature"))
    settings = ClubOnboardingSettings.objects.filter(club=club).first()
    medico_rule = settings.medico_requirement if settings else ClubOnboardingSettings.Requirement.OPTIONAL
    medico = _optional_file(
        request.FILES.get("medico"), medico_rule, "medico_required", "medico_invalid", _MEDICO_TYPES, _MEDICO_SUFFIXES
    )
    application = {
        "last_name": last_name,
        "first_name": first_name,
        "date_of_birth": born.isoformat(),
        "sex": sex,
        "nationality": nationality,
        "address": address,
        "phones": phones,
        "emergency_contacts": contacts,
        "publication": publication,
        "email": proof.email,
        "health_consent": consent,
    }
    audit = {
        "email": proof.email,
        "signed_at": timezone.now().isoformat(),
        "signer_name": f"{last_name} {first_name}",
        "health_consent": consent,
    }
    from django.db import IntegrityError

    with transaction.atomic():
        row = OnboardingSubmission(
            club=club,
            ssn_country=country,
            social_security_number=number,
            ssn_key=ssn_hmac(country, number),
            health_answers=json.dumps({"none": none, "codes": codes}, separators=(",", ":")),
            medical_summary=summary,
            audit_payload=json.dumps(audit, separators=(",", ":")),
            application=application,
        )
        try:
            row.save()
        except IntegrityError as exc:
            if "clubmgmt_submission_one_ssn" in str(exc):
                raise JoinCodeError("ssn_unaccepted", 400) from exc
            raise
        row.store_signature(signature, "signature.png")
        if medico:
            row.store_medico(medico[0], f"medico{medico[1]}")
        row.save()
        proof.used_at = timezone.now()
        proof.save(update_fields=["used_at"])
        close_invite_token(token)
    return row


def _required_signature(upload) -> bytes:
    if upload is None:
        raise JoinCodeError("signature_missing", 400)
    if getattr(upload, "size", 0) > SIGNATURE_LIMIT:
        raise JoinCodeError("file_too_large", 400)
    data = upload.read()
    if not data or not _has_ink(data):
        raise JoinCodeError("signature_missing", 400)
    return data


def _optional_file(upload, rule: str, missing: str, invalid: str, types: set[str], suffixes: set[str]):
    if rule == ClubOnboardingSettings.Requirement.HIDDEN or upload is None:
        if rule == ClubOnboardingSettings.Requirement.REQUIRED:
            raise JoinCodeError(missing, 400)
        return None
    if getattr(upload, "size", 0) > FILE_LIMIT:
        raise JoinCodeError("file_too_large", 400)
    data = upload.read()
    if not _file_ok(upload, data, types, suffixes):
        raise JoinCodeError(invalid, 400)
    suffix = _suffix(upload)
    return data, suffix or ".bin"
