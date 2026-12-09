"""Store one child-and-guardian application. It does not create a member or a family."""

import json

from django.db import IntegrityError, transaction
from django.utils import timezone

from clubs.iso3166 import normalize_country_code
from members.models import Member
from members.ssn_countries import COUNTRIES, SsnError, birth_agrees, validate_ssn
from members.ssn_identity import member_ssn_taken, ssn_hmac, submission_ssn_taken

from .onboarding_adult import (
    _address,
    _clip,
    _contacts,
    _flag,
    _health,
    _names_match,
    _optional_file,
    _publication,
    _required_signature,
    _years,
    resolve_proof,
)
from .onboarding_adult import _club_for_submit
from .onboarding_code import JoinCodeError
from .onboarding_invite import close_invite_token
from .onboarding_models import ClubOnboardingSettings, OnboardingApplicant, OnboardingSubmission

_MEDICO_TYPES = {"image/jpeg", "image/png", "image/webp", "application/pdf"}
_MEDICO_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}


def submit_child(request, token: str) -> OnboardingSubmission:
    club = _club_for_submit(token)
    data = request.data
    proof = resolve_proof(request, club, token, data.get("proof"))
    guardian = _guardian(data)
    joining = _joining_guardian(data) if _flag(data.get("also_joining")) else None
    children = _children(data.get("children"))
    numbers = []
    if joining is not None:
        numbers.append((joining["ssn_country"], joining["social_security_number"]))
    numbers.extend((child["ssn_country"], child["social_security_number"]) for child in children)
    _unique_numbers(numbers)
    address = _address(data.get("address"))
    contacts = _contacts(data.get("emergency"))
    typed = " ".join(str(data.get("signer_name") or "").split())
    if not typed:
        raise JoinCodeError("signer_required", 400)
    if not _names_match(guardian["last_name"], guardian["first_name"], typed):
        raise JoinCodeError("signer_mismatch", 400)
    signature = _required_signature(request.FILES.get("signature"))
    settings = ClubOnboardingSettings.objects.filter(club=club).first()
    medico_rule = settings.medico_requirement if settings else ClubOnboardingSettings.Requirement.OPTIONAL
    guardian_medico = None
    if joining is not None:
        guardian_medico = _optional_file(
            request.FILES.get("guardian_medico"),
            medico_rule,
            "medico_required",
            "medico_invalid",
            _MEDICO_TYPES,
            _MEDICO_SUFFIXES,
        )
    child_files = []
    for index, _child in enumerate(children):
        child_files.append(
            _optional_file(
                request.FILES.get(f"medico_{index}"),
                medico_rule,
                "medico_required",
                "medico_invalid",
                _MEDICO_TYPES,
                _MEDICO_SUFFIXES,
            )
        )
    application = {
        "kind": "child",
        "guardian": {
            "last_name": guardian["last_name"],
            "first_name": guardian["first_name"],
            "email": proof.email,
            "mobile": guardian["mobile"],
            "relation": guardian["relation"],
            "also_joining": joining is not None,
        },
        "children": [
            {
                "last_name": child["last_name"],
                "first_name": child["first_name"],
                "date_of_birth": child["date_of_birth"],
                "sex": child["sex"],
                "nationality": child["nationality"],
                "publication": child["publication"],
            }
            for child in children
        ],
        "address": address,
        "emergency_contacts": contacts,
        "email": proof.email,
    }
    if joining is not None:
        application["guardian"].update(
            {
                "date_of_birth": joining["date_of_birth"],
                "sex": joining["sex"],
                "nationality": joining["nationality"],
                "publication": joining["publication"],
            }
        )
    audit = {
        "email": proof.email,
        "signed_at": timezone.now().isoformat(),
        "signer_name": f"{guardian['last_name']} {guardian['first_name']}",
    }
    with transaction.atomic():
        row = OnboardingSubmission(
            club=club,
            audit_payload=json.dumps(audit, separators=(",", ":")),
            application=application,
        )
        row.save()
        row.store_signature(signature, "signature.png")
        row.save()
        if joining is not None:
            person = _store_person(row, OnboardingApplicant.Role.GUARDIAN, 0, joining)
            if guardian_medico:
                person.store_medico(guardian_medico[0], f"medico{guardian_medico[1]}")
                person.save()
        for index, child in enumerate(children):
            person = _store_person(row, OnboardingApplicant.Role.CHILD, index, child)
            medico = child_files[index]
            if medico:
                person.store_medico(medico[0], f"medico{medico[1]}")
                person.save()
        proof.used_at = timezone.now()
        proof.save(update_fields=["used_at"])
        close_invite_token(token)
    return row


def _guardian(data) -> dict:
    last_name = Member.normalize_last_name(data.get("guardian_last_name"))
    first_name = Member.normalize_first_name(data.get("guardian_first_name"))
    mobile = _clip(data.get("guardian_mobile"), 40)
    relation = _clip(data.get("guardian_relation"), 20)
    if not last_name or not first_name or not mobile or not relation:
        raise JoinCodeError("name_required", 400)
    from members.person_data import name_code, phone_code

    for field_name, value in (("guardian_last_name", last_name), ("guardian_first_name", first_name)):
        code = name_code(value)
        if code:
            raise JoinCodeError(code, 400, field_name)
    mobile_problem = phone_code(mobile)
    if mobile_problem:
        raise JoinCodeError(mobile_problem, 400, "guardian_mobile")
    from .models import MemberContact

    if relation not in {choice for choice, _label in MemberContact.Relation.choices}:
        raise JoinCodeError("contact_invalid", 400)
    return {"last_name": last_name, "first_name": first_name, "mobile": mobile, "relation": relation}


def _joining_guardian(data) -> dict:
    born = _born(data.get("guardian_date_of_birth"), adult=True)
    identity = _identity(
        data.get("guardian_sex"),
        data.get("guardian_nationality"),
        data.get("guardian_ssn_country"),
        data.get("guardian_social_security_number"),
        born,
    )
    none, codes, summary = _health(_prefixed(data, "guardian_"))
    return {
        "date_of_birth": born.isoformat(),
        **identity,
        "publication": _publication(data.get("guardian_publication")),
        "health_none": none,
        "health_codes": codes,
        "medical_summary": summary,
        "health_consent": _flag(data.get("guardian_health_consent")),
    }


def _children(raw) -> list[dict]:
    loaded = raw if isinstance(raw, list) else _load_children(raw)
    if not isinstance(loaded, list) or not loaded:
        raise JoinCodeError("child_required", 400)
    if len(loaded) > 8:
        raise JoinCodeError("child_required", 400)
    children = []
    for row in loaded:
        if not isinstance(row, dict):
            raise JoinCodeError("child_invalid", 400)
        last_name = Member.normalize_last_name(row.get("last_name"))
        first_name = Member.normalize_first_name(row.get("first_name"))
        if not last_name or not first_name:
            raise JoinCodeError("name_required", 400)
        from members.person_data import name_code

        for field_name, value in (("last_name", last_name), ("first_name", first_name)):
            code = name_code(value)
            if code:
                raise JoinCodeError(code, 400, field_name)
        born = _born(row.get("date_of_birth"), adult=False)
        identity = _identity(
            row.get("sex"),
            row.get("nationality"),
            row.get("ssn_country"),
            row.get("social_security_number"),
            born,
        )
        none, codes, summary = _health(row)
        children.append(
            {
                "last_name": last_name,
                "first_name": first_name,
                "date_of_birth": born.isoformat(),
                **identity,
                "publication": _publication(row.get("publication")),
                "health_none": none,
                "health_codes": codes,
                "medical_summary": summary,
                "health_consent": _flag(row.get("health_consent")),
            }
        )
    return children


def _load_children(raw):
    from .onboarding_adult import _load

    return _load(raw, [], "child_invalid")


def _born(value, *, adult: bool):
    from datetime import datetime

    try:
        born = datetime.strptime(_clip(value, 10), "%Y-%m-%d").date()
    except ValueError as exc:
        raise JoinCodeError("dob_invalid", 400) from exc
    from members.person_data import dob_code

    if dob_code(born):
        raise JoinCodeError("dob_invalid", 400, "date_of_birth")
    today = timezone.localdate()
    years = _years(born, today)
    if adult and years < 18:
        raise JoinCodeError("age_child", 400)
    if not adult and years >= 18:
        raise JoinCodeError("age_adult", 400)
    return born


def _identity(sex_raw, nationality_raw, country_raw, number_raw, born) -> dict:
    sex = _clip(sex_raw, 1).upper()
    if sex not in {"M", "F"}:
        raise JoinCodeError("sex_invalid", 400)
    nationality = normalize_country_code(nationality_raw)
    if len(nationality) != 2 or not nationality.isalpha():
        raise JoinCodeError("nationality_invalid", 400)
    country = _clip(country_raw, 2).upper()
    if country not in COUNTRIES:
        raise JoinCodeError("ssn_country", 400)
    try:
        number = validate_ssn(country, number_raw)
    except SsnError as exc:
        if exc.ssn_code == "country":
            raise JoinCodeError("ssn_country", 400) from exc
        raise JoinCodeError("ssn_invalid", 400) from exc
    if not number:
        raise JoinCodeError("ssn_invalid", 400)
    if not birth_agrees(country, number, born):
        raise JoinCodeError("ssn_invalid", 400)
    return {
        "sex": sex,
        "nationality": nationality,
        "ssn_country": country,
        "social_security_number": number,
    }


def _unique_numbers(pairs: list[tuple[str, str]]) -> None:
    seen = set()
    for country, number in pairs:
        key = (country, number)
        if key in seen or member_ssn_taken(country, number) or submission_ssn_taken(country, number):
            raise JoinCodeError("ssn_unaccepted", 400)
        seen.add(key)


def _prefixed(data, prefix: str) -> dict:
    return {
        "health_codes": data.get(f"{prefix}health_codes"),
        "health_none": data.get(f"{prefix}health_none"),
        "medical_summary": data.get(f"{prefix}medical_summary"),
        "health_consent": data.get(f"{prefix}health_consent"),
    }


def _store_person(submission, role: str, position: int, person: dict) -> OnboardingApplicant:
    row = OnboardingApplicant(
        submission=submission,
        role=role,
        position=position,
        ssn_country=person["ssn_country"],
        social_security_number=person["social_security_number"],
        ssn_key=ssn_hmac(person["ssn_country"], person["social_security_number"]),
        health_answers=json.dumps(
            {"none": person["health_none"], "codes": person["health_codes"]},
            separators=(",", ":"),
        ),
        medical_summary=person["medical_summary"],
    )
    try:
        row.save()
    except IntegrityError as exc:
        if "clubmgmt_applicant_one_ssn" in str(exc) or "clubmgmt_submission_one_ssn" in str(exc):
            raise JoinCodeError("ssn_unaccepted", 400) from exc
        raise
    return row
