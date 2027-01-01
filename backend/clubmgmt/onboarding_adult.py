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
    JoinEmailProof,
    JoinInvite,
    OnboardingSubmission,
)
SIGNATURE_LIMIT = 2 * 1024 * 1024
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
    from .models import PHOTO_CONSENT_VERSION

    try:
        loaded = raw if isinstance(raw, dict) else _load(raw, {}, "publication_required")
    except JoinCodeError as exc:
        if exc.code == "publication_required":
            raise
        loaded = {}
    if not isinstance(loaded, dict):
        loaded = {}
    chosen = {}
    for key in ("publish_social", "publish_webpage", "publish_print"):
        if key not in loaded or not isinstance(loaded.get(key), bool):
            raise JoinCodeError("publication_required", 400, key)
        chosen[key] = loaded[key]
    chosen["photo_consent_at"] = timezone.now().isoformat()
    chosen["photo_consent_version"] = PHOTO_CONSENT_VERSION
    return chosen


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
    from disciplinary.identity import ssn_key_under_open_sanction

    if ssn_key_under_open_sanction(ssn_hmac(country, number)):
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
    signature = _required_signature(request.FILES.get("signature"))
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
        "photo_consent_at": publication["photo_consent_at"],
        "photo_consent_version": publication["photo_consent_version"],
        "email": proof.email,
        "communication_language": _communication_language(data.get("communication_language")),
    }
    audit = {
        "email": proof.email,
        "signed_at": timezone.now().isoformat(),
        "signer_name": f"{last_name} {first_name}",
        "photo_consent_at": publication["photo_consent_at"],
        "photo_consent_version": publication["photo_consent_version"],
    }
    from django.db import IntegrityError

    with transaction.atomic():
        row = OnboardingSubmission(
            club=club,
            ssn_country=country,
            social_security_number=number,
            ssn_key=ssn_hmac(country, number),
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
        row.save()
        proof.used_at = timezone.now()
        proof.save(update_fields=["used_at"])
        close_invite_token(token)
    return row


def _communication_language(value) -> str:
    from members.member_language import clean_language

    return clean_language(value)


def _required_signature(upload) -> bytes:
    if upload is None:
        raise JoinCodeError("signature_missing", 400)
    if getattr(upload, "size", 0) > SIGNATURE_LIMIT:
        raise JoinCodeError("file_too_large", 400)
    data = upload.read()
    if not data or not _has_ink(data):
        raise JoinCodeError("signature_missing", 400)
    return data

