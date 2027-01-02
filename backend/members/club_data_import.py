"""Club-admin import check for members, licences, and grades.

This step reads a file, maps columns, and reports what a commit would do.
It does not write member rows. The commit and the undo come later.
"""

from __future__ import annotations

import csv
import io
import json
import re
import zipfile
from datetime import date, datetime, timedelta

from django.utils import timezone
from openpyxl import Workbook, load_workbook

from clubs.document_copy import DOCUMENT_LANGUAGES, document_language
from clubs.iso3166 import normalize_country_code
from licenses.models import License, LicenseType
from licenses.policy import (
    find_conflicting_licenses,
    license_status_blocks_overlap,
    proposed_licenses_conflict,
)
from members.club_data_export import (
    GRADE_KEYS,
    LICENSE_KEYS,
    _TITLES,
    safe_cell,
)
from members.club_data_member_ref import import_fields, license_key, resolve_member_ref
from members.grades import OFFICIAL_GRADE_SET
from members.models import GradePromotionHistory, Member
from members.ssn_mask import MASKED_SOCIAL_SECURITY_NUMBER, mask_social_security_number

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 5000
PREVIEW_LIMIT = 200
FILE_HOURS = 72
from members.club_data_import_household import (
    HOUSEHOLD_ERRORS,
    HOUSEHOLD_FIELDS,
    HOUSEHOLD_SHEETS,
    decide_household,
    extra_json_sheets,
    flag_invoice_clashes,
    index_families,
    index_people,
    modes_from,
    removal_rows,
)

CORE_SHEETS = ("members", "licences", "grades")
ALLOWED_SHEETS = CORE_SHEETS + HOUSEHOLD_SHEETS
ZIP_NAMES = {f"{key}.csv" for key in ALLOWED_SHEETS} | {"manifest.csv"}

IMPORT_MEMBER_KEYS = (
    "member_ref",
    "last_name",
    "first_name",
    "sex",
    "date_of_birth",
    "email",
    "ltf_licenseid",
    "wt_licenseid",
    "belt_rank",
    "nationality_1",
    "social_security_country",
    "social_security_number",
    "primary_license_role",
    "secondary_license_role",
    "is_active",
)

_SHEET_FIELDS = {
    "members": IMPORT_MEMBER_KEYS,
    "licences": LICENSE_KEYS,
    "grades": GRADE_KEYS,
    **HOUSEHOLD_FIELDS,
}

_EXTRA_TITLES = {
    "en": {
        "nationality_1": "Nationality",
        "social_security_country": "Social security country",
        "social_security_number": "Social security number",
    },
    "fr": {
        "nationality_1": "Nationalité",
        "social_security_country": "Pays du numéro",
        "social_security_number": "Numéro de sécurité sociale",
    },
    "de": {
        "nationality_1": "Staatsangehörigkeit",
        "social_security_country": "Land der Nummer",
        "social_security_number": "Sozialversicherungsnummer",
    },
    "lb": {
        "nationality_1": "Nationalitéit",
        "social_security_country": "Land vun der Nummer",
        "social_security_number": "Sozialversécherungsnummer",
    },
}

_ALIASES = {
    "dob": "date_of_birth",
    "birth date": "date_of_birth",
    "birthdate": "date_of_birth",
    "nom": "last_name",
    "lastname": "last_name",
    "surname": "last_name",
    "prenom": "first_name",
    "prénom": "first_name",
    "firstname": "first_name",
    "téléphone": "ignore",
    "telephone": "ignore",
    "notfall": "ignore",
    "usual_name": "ignore",
    "usual name": "ignore",
    "nom usuel": "ignore",
    "rufname": "ignore",
    "ruffnumm": "ignore",
}


class ImportFileError(Exception):
    def __init__(self, code: str, sheets: list[str] | None = None):
        self.code = code
        self.sheets = list(sheets or [])
        super().__init__(code)


def expire_uploads(club_id: int) -> None:
    from members.models import ClubDataImportUpload

    cutoff = timezone.now() - timedelta(hours=FILE_HOURS)
    old = ClubDataImportUpload.objects.filter(club_id=club_id, created_at__lt=cutoff)
    for row in old:
        row.stored.delete(save=False)
    old.delete()


def _titles(locale: str) -> dict[str, str]:
    words = dict(_TITLES[document_language(locale)])
    words.update(_EXTRA_TITLES[document_language(locale)])
    return words


def _sample_tables() -> dict[str, list[dict]]:
    member = {key: "" for key in IMPORT_MEMBER_KEYS}
    member.update(
        {
            "member_ref": "m-0001",
            "last_name": "EXAMPLE",
            "first_name": "Ada",
            "sex": "F",
            "date_of_birth": "1990-01-02",
            "email": "ada@example.test",
            "ltf_licenseid": "LTF-EX-0001",
            "belt_rank": "10th Kup",
        }
    )
    licence = {key: "" for key in LICENSE_KEYS}
    licence.update(
        {
            "member_ref": "m-0001",
            "license_type": "Athlete",
            "year": "2026",
            "start_date": "2026-01-01",
            "end_date": "2026-12-31",
            "status": "active",
        }
    )
    grade = {key: "" for key in GRADE_KEYS}
    grade.update(
        {
            "member_ref": "m-0001",
            "from_grade": "10th Kup",
            "to_grade": "9th Kup",
            "promotion_date": "2026-03-01",
        }
    )
    email = {"member_ref": "m-0001", "email": "ada@example.test", "use_for_invoice": "true"}
    phone = {"member_ref": "m-0001", "number": "+352621000000", "label": "mobile"}
    address = {
        "member_ref": "m-0001",
        "street": "Rue Factice",
        "house_number": "12",
        "line2": "",
        "postal_code": "1234",
        "locality": "Musterstadt",
        "country": "LU",
        "use_for_invoice": "true",
    }
    person = {
        "person_ref": "p-0001",
        "last_name": "EXAMPLE",
        "first_name": "Noor",
        "sex": "F",
        "member_ref": "",
    }
    contact = {
        "member_ref": "m-0001",
        "person_ref": "p-0001",
        "relation": "mother",
        "is_emergency": "true",
        "is_primary": "true",
    }
    person_email = {"person_ref": "p-0001", "email": "noor@example.test", "use_for_invoice": "false"}
    person_phone = {"person_ref": "p-0001", "number": "+352621000001", "label": "mobile"}
    person_address = {**address, "member_ref": "", "person_ref": "p-0001", "use_for_invoice": "false"}
    family = {
        "family_ref": "f-0001",
        "name": "EXAMPLE",
        "invoice_member_ref": "m-0001",
        "bill_to_person_ref": "p-0001",
        "delivery": "email",
    }
    link = {"family_ref": "f-0001", "member_ref": "m-0001", "sort_order": "1"}
    rebate = {"member_rank": "2", "percent_off": "10.00", "amount_off": "", "applies_to_later": "true"}
    return {
        "members": [member],
        "licences": [licence],
        "grades": [grade],
        "emails": [email],
        "phones": [phone],
        "addresses": [address],
        "people": [person],
        "contacts": [contact],
        "person_emails": [person_email],
        "person_phones": [person_phone],
        "person_addresses": [person_address],
        "families": [family],
        "family_members": [link],
        "rebate_rules": [rebate],
    }


def build_template_xlsx(locale: str, *, household: bool = False, sheets: list[str] | None = None) -> bytes:
    from members.xlsx_layout import write_instructions, write_sheet

    book = Workbook()
    default = book.active
    book.remove(default)
    code = document_language(locale)
    write_instructions(book, code)
    tables = _sample_tables()
    words = _titles(code)
    chosen = _template_sheets(household, sheets)
    if not chosen:
        raise ImportFileError("empty_file")
    for key in chosen:
        fields = _SHEET_FIELDS[key]
        write_sheet(book, key, fields, [words[field] for field in fields], tables[key])
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def build_template_csv(locale: str, *, household: bool = False, sheets: list[str] | None = None) -> bytes:
    tables = _sample_tables()
    words = _titles(locale)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        manifest = io.StringIO()
        writer = csv.writer(manifest, lineterminator="\n")
        writer.writerow(["file", "key", "rows"])
        chosen = _template_sheets(household, sheets)
        if not chosen:
            raise ImportFileError("empty_file")
        for key in chosen:
            fields = _SHEET_FIELDS[key]
            body = io.StringIO()
            body.write("# keys: " + ",".join(fields) + "\n")
            table = csv.writer(body, lineterminator="\n")
            table.writerow([words[field] for field in fields])
            table.writerow(list(fields))
            table.writerow([safe_cell(tables[key][0].get(field, "")) for field in fields])
            archive.writestr(f"{key}.csv", body.getvalue().encode("utf-8"))
            writer.writerow([f"{key}.csv", key, 1])
        archive.writestr("manifest.csv", manifest.getvalue().encode("utf-8"))
    return buffer.getvalue()


def _template_sheets(household: bool, selected: list[str] | None = None) -> tuple[str, ...]:
    allowed = ALLOWED_SHEETS if household else CORE_SHEETS
    if not selected:
        return allowed
    wanted = []
    for key in selected:
        name = str(key or "").strip()
        if name in allowed and name not in wanted:
            wanted.append(name)
    return tuple(wanted)


def _text_cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value).strip()
    if text[:1] in {"=", "+", "-", "@"}:
        return text
    if text.startswith("'") and text[1:2] in {"=", "+", "-", "@"}:
        return text[1:]
    return text


def _decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ImportFileError("bad_encoding") from exc


def _delimiter(header: str) -> str:
    counts = {",": header.count(","), ";": header.count(";"), "\t": header.count("\t")}
    choice = max(counts, key=counts.get)
    return choice if counts[choice] else ","


def _csv_rows(raw: bytes) -> tuple[list[str], list[str] | None, list[list[str]]]:
    text = _decode(raw)
    lines = text.splitlines()
    keys_line = ""
    body_lines = []
    for line in lines:
        if line.startswith("# keys:"):
            keys_line = line.split(":", 1)[1].strip()
            continue
        if line.startswith("#"):
            continue
        body_lines.append(line)
    if not body_lines:
        raise ImportFileError("empty_file")
    delimiter = _delimiter(body_lines[0])
    parsed = list(csv.reader(io.StringIO("\n".join(body_lines)), delimiter=delimiter))
    headers = [_text_cell(cell) for cell in parsed[0]]
    rest = parsed[1:]
    key_row = None
    if keys_line:
        key_row = [part.strip() for part in keys_line.split(",")]
    if rest and _looks_like_keys(rest[0]):
        if key_row is None:
            key_row = [_text_cell(cell) for cell in rest[0]]
        rest = rest[1:]
    data = [[_text_cell(cell) for cell in row] for row in rest if any(_text_cell(cell) for cell in row)]
    return headers, key_row, data


def _looks_like_keys(row) -> bool:
    known = set()
    for fields in _SHEET_FIELDS.values():
        known.update(fields)
    cells = [_text_cell(cell) for cell in row]
    filled = [cell for cell in cells if cell]
    return bool(filled) and all(cell in known or cell == "ignore" for cell in filled)


def _sheet_from_csv(name: str, raw: bytes) -> dict:
    headers, key_row, data = _csv_rows(raw)
    return {"key": name, "headers": headers, "key_row": key_row, "rows": data}


_SHEET_ALIASES = {
    "member": "members",
    "members": "members",
    "licence": "licences",
    "licences": "licences",
    "license": "licences",
    "licenses": "licences",
    "grade": "grades",
    "grades": "grades",
    "grade history": "grades",
    "email": "emails",
    "emails": "emails",
    "phone": "phones",
    "phones": "phones",
    "address": "addresses",
    "addresses": "addresses",
    "people": "people",
    "person": "people",
    "contact": "contacts",
    "contacts": "contacts",
    "person email": "person_emails",
    "person emails": "person_emails",
    "person phone": "person_phones",
    "person phones": "person_phones",
    "person address": "person_addresses",
    "person addresses": "person_addresses",
    "family": "families",
    "families": "families",
    "family member": "family_members",
    "family members": "family_members",
    "rebate": "rebate_rules",
    "rebate rule": "rebate_rules",
    "rebate rules": "rebate_rules",
}


def canonical_sheet_name(name: str) -> str | None:
    text = re.sub(r"[\s_\-]+", " ", str(name or "").strip().casefold())
    if text in ALLOWED_SHEETS:
        return text
    underscored = text.replace(" ", "_")
    if underscored in ALLOWED_SHEETS:
        return underscored
    return _SHEET_ALIASES.get(text)


def _matrix_sheet(key: str, matrix: list[list[str]]) -> dict | None:
    if not matrix:
        return None
    headers = matrix[0]
    rest = matrix[1:]
    key_row = None
    if rest and _looks_like_keys(rest[0]):
        key_row = rest[0]
        rest = rest[1:]
    data = [row for row in rest if any(cell for cell in row)]
    return {"key": key, "headers": headers, "key_row": key_row, "rows": data}


def parse_upload(
    payload: bytes,
    file_format: str,
    *,
    max_rows: int = MAX_ROWS,
    csv_sheet: str = "members",
    sheet_map: dict | None = None,
    include: list[str] | None = None,
) -> dict:
    if len(payload) > MAX_BYTES:
        raise ImportFileError("too_large")
    warnings = []
    sheets = []
    unmatched = []
    assigned = {str(key): str(value) for key, value in (sheet_map or {}).items()}
    wanted = [key for key in (include or []) if key in ALLOWED_SHEETS]
    if file_format == "xlsx":
        if payload[:2] != b"PK":
            raise ImportFileError("bad_workbook")
        book = load_workbook(io.BytesIO(payload), data_only=False, read_only=True)
        from members.xlsx_layout import instruction_sheet_names

        used = set()
        for name in book.sheetnames:
            if name in instruction_sheet_names():
                continue
            chosen = assigned.get(name)
            if chosen == "skip":
                warnings.append({"code": "sheet_skipped", "sheet": name})
                continue
            chosen = chosen or canonical_sheet_name(name)
            matrix = []
            for row in book[name].iter_rows(values_only=True):
                matrix.append([_text_cell(cell) for cell in row])
                if len(matrix) > max_rows + 5:
                    raise ImportFileError("too_many_rows")
            parsed_sheet = _matrix_sheet(chosen or name, matrix)
            if chosen not in ALLOWED_SHEETS:
                headers = []
                if parsed_sheet is not None:
                    headers = [header for header in parsed_sheet["headers"] if header]
                unmatched.append({"name": name, "headers": headers})
                continue
            if parsed_sheet is None:
                continue
            if wanted and chosen not in wanted:
                warnings.append({"code": "sheet_skipped", "sheet": name})
                continue
            if chosen in used:
                warnings.append({"code": "sheet_skipped", "sheet": name})
                continue
            used.add(chosen)
            parsed_sheet["key"] = chosen
            parsed_sheet["source"] = name
            sheets.append(parsed_sheet)
        book.close()
    elif file_format == "csv":
        target = csv_sheet if csv_sheet in ALLOWED_SHEETS else "members"
        if wanted and target not in wanted:
            target = wanted[0]
        sheets.append(_sheet_from_csv(target, payload))
    elif file_format == "zip":
        try:
            archive = zipfile.ZipFile(io.BytesIO(payload))
        except zipfile.BadZipFile as exc:
            raise ImportFileError("bad_zip") from exc
        names = [info.filename for info in archive.infolist() if not info.is_dir()]
        if any("/" in name or name.startswith("\\") or name.endswith(".zip") for name in names):
            raise ImportFileError("bad_zip")
        if any(name not in ZIP_NAMES for name in names):
            unknown = [name for name in names if name not in ZIP_NAMES]
            for name in unknown:
                warnings.append({"code": "sheet_skipped", "sheet": name})
        uncompressed = sum(info.file_size for info in archive.infolist())
        if uncompressed > MAX_BYTES:
            raise ImportFileError("too_large")
        for key in ALLOWED_SHEETS:
            filename = f"{key}.csv"
            if filename not in names:
                continue
            sheets.append(_sheet_from_csv(key, archive.read(filename)))
    elif file_format == "json":
        try:
            body = json.loads(_decode(payload))
        except json.JSONDecodeError as exc:
            raise ImportFileError("bad_json") from exc
        sheets = _sheets_from_json(body)
    else:
        raise ImportFileError("bad_type")
    if wanted:
        kept = []
        for sheet in sheets:
            if sheet["key"] in wanted:
                kept.append(sheet)
            else:
                warnings.append({"code": "sheet_skipped", "sheet": sheet["key"]})
        sheets = kept
    total = sum(len(sheet["rows"]) for sheet in sheets)
    if total > max_rows:
        raise ImportFileError("too_many_rows")
    if not sheets and not unmatched:
        skipped = [item["sheet"] for item in warnings if item.get("code") == "sheet_skipped" and item.get("sheet")]
        raise ImportFileError("empty_file", skipped)
    return {
        "sheets": sheets,
        "unmatched": unmatched,
        "warnings": warnings,
        "numbers_included": _numbers_included(sheets) if sheets else False,
    }


def _sheets_from_json(body: dict) -> list[dict]:
    members = body.get("members") if isinstance(body, dict) else None
    if not isinstance(members, list):
        raise ImportFileError("bad_json")
    member_rows = []
    licence_rows = []
    grade_rows = []
    for person in members:
        if not isinstance(person, dict):
            continue
        member_rows.append({key: _text_cell(person.get(key, "")) for key in IMPORT_MEMBER_KEYS})
        ref = _text_cell(person.get("member_ref", ""))
        for child in person.get("licences") or []:
            if isinstance(child, dict):
                row = {key: _text_cell(child.get(key, "")) for key in LICENSE_KEYS}
                row["member_ref"] = ref
                licence_rows.append(row)
        for child in person.get("grades") or []:
            if isinstance(child, dict):
                row = {key: _text_cell(child.get(key, "")) for key in GRADE_KEYS}
                row["member_ref"] = ref
                grade_rows.append(row)
    sheets = []
    for key, rows, fields in (
        ("members", member_rows, IMPORT_MEMBER_KEYS),
        ("licences", licence_rows, LICENSE_KEYS),
        ("grades", grade_rows, GRADE_KEYS),
    ):
        if not rows:
            continue
        sheets.append(
            {
                "key": key,
                "headers": list(fields),
                "key_row": list(fields),
                "rows": [[row.get(field, "") for field in fields] for row in rows],
            }
        )
    sheets.extend(extra_json_sheets(body))
    return sheets


def _numbers_included(sheets: list[dict]) -> bool:
    for sheet in sheets:
        if sheet["key"] != "members":
            continue
        headers = sheet["headers"]
        index = None
        if sheet.get("key_row"):
            for position, key in enumerate(sheet["key_row"]):
                if key == "social_security_number":
                    index = position
        if index is None:
            for position, header in enumerate(headers):
                if suggest_field("members", header) == "social_security_number":
                    index = position
        if index is None:
            continue
        for row in sheet["rows"]:
            if index < len(row) and row[index].strip():
                return True
    return False


def _title_index() -> dict[str, str]:
    found = {}
    for locale in DOCUMENT_LANGUAGES:
        for key, label in _titles(locale).items():
            found.setdefault(label.casefold(), key)
    return found


_TITLE_INDEX = None


def suggest_field(sheet: str, header: str) -> str:
    global _TITLE_INDEX
    text = (header or "").strip()
    if not text:
        return "ignore"
    if text in import_fields(sheet, _SHEET_FIELDS.get(sheet, ())):
        return text
    if _TITLE_INDEX is None:
        _TITLE_INDEX = _title_index()
    titled = _TITLE_INDEX.get(text.casefold())
    if titled in import_fields(sheet, _SHEET_FIELDS.get(sheet, ())):
        return titled
    alias = _ALIASES.get(text.casefold())
    if alias == "ignore":
        return "ignore"
    if sheet == "members" and text.casefold() in {"grade", "ceinture", "gürtel", "gurt"}:
        return "belt_rank"
    if sheet == "grades" and text.casefold() in {"grade", "ceinture", "gürtel"}:
        return "to_grade"
    if alias in import_fields(sheet, _SHEET_FIELDS.get(sheet, ())):
        return alias
    return "ignore"


def header_shape(headers: list[str]) -> list[str]:
    return sorted(header for header in headers if header)


def saved_mapping_for(club_id: int, sheet: str, headers: list[str]):
    from members.models import ClubDataSavedMapping

    shape = header_shape(headers)
    for row in ClubDataSavedMapping.objects.filter(club_id=club_id, sheet_key=sheet).order_by("-id"):
        if sorted(row.headers or []) == shape:
            return row
    return None


def describe_upload(parsed: dict, club_id: int) -> dict:
    sheets = []
    for sheet in parsed["sheets"]:
        suggested = {}
        if sheet.get("key_row"):
            for header, key in zip(sheet["headers"], sheet["key_row"]):
                if header and key in import_fields(sheet["key"], _SHEET_FIELDS[sheet["key"]]):
                    suggested[header] = key
        for header in sheet["headers"]:
            suggested.setdefault(header, suggest_field(sheet["key"], header))
        saved = saved_mapping_for(club_id, sheet["key"], sheet["headers"])
        if saved is not None:
            suggested = {**suggested, **(saved.mapping or {})}
        headers = [header for header in sheet["headers"] if header]
        samples = {}
        for index, header in enumerate(sheet["headers"]):
            if not header:
                continue
            samples[header] = [
                mask_social_security_number(row[index])
                if suggested.get(header) == "social_security_number" and index < len(row)
                else (row[index] if index < len(row) else "")
                for row in sheet["rows"][:3]
            ]
        sheets.append(
            {
                "key": sheet["key"],
                "headers": headers,
                "fields": list(import_fields(sheet["key"], _SHEET_FIELDS[sheet["key"]])),
                "required": list(_REQUIRED_FIELDS.get(sheet["key"], ())),
                "samples": samples,
                "suggested": suggested,
                "saved": None
                if saved is None
                else {"id": saved.id, "name": saved.name, "mapping": saved.mapping},
            }
        )
    return {
        "warnings": parsed["warnings"],
        "numbers_included": parsed["numbers_included"],
        "sheets": sheets,
        "unmatched": parsed.get("unmatched") or [],
        "mapping_skipped": False,
    }


_REQUIRED_FIELDS = {
    "members": ("last_name", "first_name"),
    "licences": ("member_ref", "year"),
    "grades": ("member_ref", "to_grade", "promotion_date"),
    "emails": ("member_ref", "email"),
    "phones": ("member_ref", "number"),
    "addresses": ("member_ref", "street"),
    "people": ("person_ref", "last_name", "first_name"),
    "contacts": ("member_ref", "person_ref"),
    "person_emails": ("person_ref", "email"),
    "person_phones": ("person_ref", "number"),
    "person_addresses": ("person_ref", "street"),
    "families": ("family_ref", "name"),
    "family_members": ("family_ref", "member_ref"),
    "rebate_rules": ("family_ref",),
}


_SEX_WORDS = {
    "m": "M",
    "male": "M",
    "homme": "M",
    "männlich": "M",
    "mannlich": "M",
    "f": "F",
    "female": "F",
    "femme": "F",
    "weiblich": "F",
}


def normalize_import_sex(value: str) -> tuple[str, str | None]:
    text = str(value or "").strip()
    if not text:
        return "", None
    mapped = _SEX_WORDS.get(text.casefold())
    if mapped in {"M", "F"}:
        return mapped, None
    return "", "bad_sex"


_DATE_FORMATS = {"YYYY-MM-DD", "DD/MM/YYYY", "MM/DD/YYYY", "DD-MM-YYYY", "DD.MM.YYYY"}


def _parse_date(text: str, date_format: str | None = None) -> tuple[str, str | None]:
    raw = (text or "").strip()
    if not raw:
        return "", None
    chosen = date_format if date_format in _DATE_FORMATS else None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw) and chosen in {None, "YYYY-MM-DD"}:
        try:
            date.fromisoformat(raw)
        except ValueError:
            return "", "bad_date"
        return raw, None
    match = re.fullmatch(r"(\d{1,2})([./-])(\d{1,2})\2(\d{4})", raw)
    if not match:
        return "", "bad_date"
    first, separator, second, year = int(match.group(1)), match.group(2), int(match.group(3)), int(match.group(4))
    month_first = chosen == "MM/DD/YYYY"
    if chosen == "DD/MM/YYYY" and separator != "/":
        return "", "bad_date"
    if chosen == "DD-MM-YYYY" and separator != "-":
        return "", "bad_date"
    if chosen == "DD.MM.YYYY" and separator != ".":
        return "", "bad_date"
    day, month = (second, first) if month_first else (first, second)
    ambiguous = chosen is None and first <= 12 and second <= 12 and first != second
    try:
        parsed = date(year, month, day)
    except ValueError:
        return "", "bad_date"
    return parsed.isoformat(), "ambiguous_date" if ambiguous else None


def normalize_grade(value: str) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    if text in OFFICIAL_GRADE_SET:
        return text
    folded = re.sub(r"[\s_\-]+", " ", text).strip()
    match = re.fullmatch(r"(\d+)(?:st|nd|rd|th|\.)?\s*(kup|poom|dan)", folded, re.IGNORECASE)
    if not match:
        return text
    number = int(match.group(1))
    kind = match.group(2).casefold()
    suffix = {1: "st", 2: "nd", 3: "rd"}.get(number, "th")
    label = f"{number}{suffix} {kind.title()}"
    return label if label in OFFICIAL_GRADE_SET else text


def _mapped_rows(sheet: dict, mapping: dict[str, str]) -> list[dict]:
    fields = []
    for header in sheet["headers"]:
        target = (mapping or {}).get(header) or "ignore"
        if target not in import_fields(sheet["key"], _SHEET_FIELDS[sheet["key"]]):
            target = "ignore"
        fields.append(target)
    rows = []
    for line, raw in enumerate(sheet["rows"], start=3 if sheet.get("key_row") else 2):
        item = {key: "" for key in import_fields(sheet["key"], _SHEET_FIELDS[sheet["key"]])}
        for target, value in zip(fields, raw):
            if target != "ignore" and value and not item[target]:
                item[target] = value
        item["_line"] = line
        rows.append(item)
    return rows


def _member_indexes(club_id: int):
    by_license = {}
    by_wt = {}
    by_name = {}
    by_number = {}
    people = Member.objects.filter(club_id=club_id).only(
        "id", "first_name", "last_name", "date_of_birth", "ltf_licenseid", "wt_licenseid", "email"
    )
    for person in people:
        license_id = license_key(person.ltf_licenseid)
        if license_id:
            by_license[license_id] = person
        wt_id = license_key(person.wt_licenseid)
        if wt_id:
            by_wt[wt_id] = person
        if person.date_of_birth and person.last_name and person.first_name:
            key = (
                person.last_name.casefold(),
                person.first_name.casefold(),
                person.date_of_birth.isoformat(),
            )
            by_name.setdefault(key, person)
    from clubmgmt.models import MemberRecord

    records = (
        MemberRecord.objects.exclude(ssn_key="")
        .select_related("member")
        .only("member_id", "ssn_key", "member__id", "member__club_id")
    )
    numbers_all = {}
    for record in records:
        key = record.ssn_key
        if not key:
            continue
        numbers_all[key] = (record.member_id, record.member.club_id)
        if record.member.club_id == club_id:
            by_number[key] = record.member_id
    other = {
        license_key(person.ltf_licenseid): person.club_id
        for person in Member.objects.exclude(club_id=club_id).exclude(ltf_licenseid="").only(
            "ltf_licenseid", "club_id"
        )
        if license_key(person.ltf_licenseid)
    }
    other_wt = {
        license_key(person.wt_licenseid): person.club_id
        for person in Member.objects.exclude(club_id=club_id).exclude(wt_licenseid="").only(
            "wt_licenseid", "club_id"
        )
        if license_key(person.wt_licenseid)
    }
    latest = {}
    history = GradePromotionHistory.objects.filter(club_id=club_id).order_by("member_id", "-promotion_date", "-id")
    for row in history:
        latest.setdefault(row.member_id, row.promotion_date)
    return by_license, by_wt, by_name, by_number, other, other_wt, latest, numbers_all


def check_upload(parsed: dict, club_id: int, mapping: dict, actions: dict | None = None) -> dict:
    report, _decisions = review_upload(parsed, club_id, mapping, actions)
    return report


def review_upload(parsed: dict, club_id: int, mapping: dict, actions: dict | None = None) -> tuple[dict, list]:
    actions = actions or {}
    date_format = str(actions.get("__date_format") or "") or None
    parsed, skipped = _without_household(parsed, club_id)
    by_license, by_wt, by_name, by_number, other_clubs, other_wt, latest, numbers_all = _member_indexes(club_id)
    prepared = []
    for sheet in parsed["sheets"]:
        sheet_mapping = (mapping or {}).get(sheet["key"]) or {}
        if not sheet_mapping:
            sheet_mapping = {}
            if sheet.get("key_row"):
                for header, key in zip(sheet["headers"], sheet["key_row"]):
                    if header:
                        sheet_mapping[header] = key
            else:
                for header in sheet["headers"]:
                    sheet_mapping[header] = suggest_field(sheet["key"], header)
        for row in _mapped_rows(sheet, sheet_mapping):
            prepared.append((sheet["key"], row))

    signatures: dict[str, list[int]] = {}
    decisions = []
    household_rows = [(sheet, row) for sheet, row in prepared if sheet in HOUSEHOLD_SHEETS]
    core_rows = [(sheet, row) for sheet, row in prepared if sheet not in HOUSEHOLD_SHEETS]
    same_file_refs = set()
    for sheet, row in core_rows:
        if sheet != "members":
            continue
        for key in (row.get("member_ref", ""), row.get("ltf_licenseid", ""), row.get("wt_licenseid", "")):
            if license_key(key):
                same_file_refs.add(license_key(key))
    for sheet, row in core_rows:
        decision = _decide_row(
            sheet,
            row,
            by_license=by_license,
            by_wt=by_wt,
            by_name=by_name,
            by_number=by_number,
            other_clubs=other_clubs,
            other_wt=other_wt,
            latest=latest,
            numbers_all=numbers_all,
            date_format=date_format,
            same_file_refs=same_file_refs,
        )
        choice = actions.get(f"{sheet}:{row['_line']}")
        if choice not in {"create", "update", "skip"} and "possible_duplicate" in decision["codes"]:
            choice = actions.get("__bulk_duplicates")
        if choice in {"create", "update", "skip"}:
            decision["action"] = choice
        decision["row"] = row
        decisions.append(decision)
        if decision["action"] != "skip" and decision["signature"]:
            signatures.setdefault(decision["signature"], []).append(len(decisions) - 1)

    members = {}
    for decision in decisions:
        if decision["sheet"] != "members" or not decision.get("member_id"):
            continue
        for key in (
            decision["row"].get("member_ref", ""),
            decision["row"].get("ltf_licenseid", ""),
            decision["row"].get("wt_licenseid", ""),
        ):
            if license_key(key):
                members[license_key(key)] = decision["member_id"]
    for license_id, person in by_license.items():
        members.setdefault(license_id, person.id)
    for license_id, person in by_wt.items():
        members.setdefault(license_id, person.id)
    from members.club_data_caclr import load_register

    caclr_register = load_register()
    people_rows = {row["person_ref"].strip(): row for _sheet, row in household_rows if _sheet == "people" and row.get("person_ref", "").strip()}
    family_names = {row["family_ref"].strip(): row["name"].strip() for _sheet, row in household_rows if _sheet == "families"}
    people = index_people([row for sheet, row in household_rows if sheet == "people"])
    families = index_families([row for sheet, row in household_rows if sheet == "families"])
    for sheet, row in household_rows:
        decision = decide_household(
            sheet,
            row,
            club_id=club_id,
            members=members,
            by_license=by_license,
            by_wt=by_wt,
            other_clubs=other_clubs,
            other_wt=other_wt,
            same_file_refs=same_file_refs,
            actions=actions,
            caclr_register=caclr_register,
            people=people,
            families=families,
            family_names=family_names,
            people_rows=people_rows,
        )
        choice = actions.get(f"{sheet}:{row['_line']}")
        if choice not in {"create", "update", "skip"} and "possible_duplicate" in decision["codes"]:
            choice = actions.get("__bulk_duplicates")
        if choice in {"create", "update", "skip"}:
            decision["action"] = choice
        decision["row"] = row
        decisions.append(decision)
        if decision["action"] != "skip" and decision["signature"]:
            signatures.setdefault(decision["signature"], []).append(len(decisions) - 1)
    flag_invoice_clashes(decisions)
    decisions.extend(removal_rows(club_id, decisions, modes_from(actions)))

    for indexes in signatures.values():
        if len(indexes) < 2:
            continue
        for index in indexes:
            decisions[index]["codes"].append("duplicate_in_file")
            decisions[index]["action"] = "skip"
    _flag_licence_overlaps(decisions, date_format)

    rows = []
    counts = {"ok": 0, "warning": 0, "error": 0, "create": 0, "update": 0, "skip": 0, "remove": 0}
    _stamp_member_names(decisions, by_license, by_wt)
    preview_order = []
    error_rows = []
    skip_errors = str(actions.get("__skip_errors") or "") == "1"
    _stamp_update_diffs(decisions)
    for decision in decisions:
        status = _status(decision["codes"])
        if skip_errors and status == "error":
            decision["action"] = "skip"
        counts[status] += 1
        if status != "error":
            counts[decision["action"]] = counts.get(decision["action"], 0) + 1
        preview_order.append((0 if status == "error" else 1 if "possible_duplicate" in decision["codes"] else 2, decision, status))
        if status == "error":
            error_rows.append(
                {
                    "sheet": decision["sheet"],
                    "line": decision["line"],
                    "codes": decision["codes"],
                    "preview": decision["preview"],
                }
            )
    preview_order.sort(key=lambda item: item[0])
    for _rank, decision, status in preview_order:
        if len(rows) >= PREVIEW_LIMIT:
            break
        rows.append(
            {
                "sheet": decision["sheet"],
                "line": decision["line"],
                "status": status,
                "action": decision["action"],
                "codes": [code for code in decision["codes"] if code != "ambiguous_date" or True],
                "field_errors": decision.get("field_errors") or [],
                "stored_date": decision["stored_date"],
                "preview": decision["preview"],
            }
        )
    report = {
        "counts": counts,
        "rows": rows,
        "truncated": len(decisions) > PREVIEW_LIMIT,
        "error_rows": error_rows,
        "skip_errors": skip_errors,
        "saved": False,
        "numbers_included": parsed["numbers_included"],
        "grades_included": any(sheet["key"] == "grades" for sheet in parsed["sheets"]),
        "contacts_included": any(sheet["key"] in HOUSEHOLD_SHEETS for sheet in parsed["sheets"]),
        "warnings": list(parsed.get("warnings") or []) + skipped,
    }
    return report, decisions


def _without_household(parsed: dict, club_id: int) -> tuple[dict, list]:
    from modules.entitlements import is_club_assigned
    from modules.registry import CLUB_MANAGEMENT_MODULE_ID

    if is_club_assigned(CLUB_MANAGEMENT_MODULE_ID, club_id):
        return parsed, []
    kept = []
    skipped = []
    for sheet in parsed["sheets"]:
        if sheet["key"] in HOUSEHOLD_SHEETS:
            skipped.append({"code": "sheet_skipped", "sheet": sheet["key"]})
        else:
            kept.append(sheet)
    copied = dict(parsed)
    copied["sheets"] = kept
    return copied, skipped


def _ref_in_file(row: dict, same_file_refs) -> bool:
    refs = same_file_refs or set()
    return any(license_key(row.get(field, "")) in refs for field in ("member_ref", "ltf_licenseid", "wt_licenseid") if license_key(row.get(field, "")))


def _stamp_member_names(decisions: list, by_license: dict, by_wt: dict) -> None:
    """Names for a member reference come from this club, or from this file.

    A member who belongs to another club is not named here.
    """
    names: dict[str, tuple[str, str]] = {}
    for license_id, person in by_license.items():
        names[license_key(license_id)] = (person.last_name or "", person.first_name or "")
    for license_id, person in by_wt.items():
        names.setdefault(license_key(license_id), (person.last_name or "", person.first_name or ""))
    for decision in decisions:
        if decision.get("sheet") != "members" or "other_club" in decision.get("codes", []):
            continue
        row = decision.get("row") or {}
        pair = (str(row.get("last_name", "")).strip(), str(row.get("first_name", "")).strip())
        for key in (row.get("member_ref", ""), row.get("ltf_licenseid", ""), row.get("wt_licenseid", "")):
            cleaned = license_key(key)
            if cleaned:
                names.setdefault(cleaned, pair)
    for decision in decisions:
        preview = decision.setdefault("preview", {})
        row = decision.get("row") or {}
        if decision.get("sheet") == "members":
            preview["member_last_name"] = preview.get("last_name", "")
            preview["member_first_name"] = preview.get("first_name", "")
            preview["member_known"] = "yes" if preview["member_last_name"] or preview["member_first_name"] else "no"
            continue
        ref = license_key(
            row.get("member_ref")
            or row.get("ltf_licenseid")
            or row.get("wt_licenseid")
            or row.get("invoice_member_ref")
            or ""
        )
        found = names.get(ref) if ref else None
        if ref and found and (found[0] or found[1]):
            preview["member_last_name"], preview["member_first_name"] = found
            preview["member_known"] = "yes"
        elif ref:
            preview["member_last_name"] = ""
            preview["member_first_name"] = ""
            preview["member_known"] = "no"
        else:
            preview["member_last_name"] = ""
            preview["member_first_name"] = ""
            preview["member_known"] = ""


def _stamp_update_diffs(decisions: list) -> None:
    member_ids = [item.get("member_id") for item in decisions if item.get("action") == "update" and item.get("member_id")]
    if not member_ids:
        return
    people = {
        person.id: person
        for person in Member.objects.filter(pk__in=member_ids).only(
            "id", "first_name", "last_name", "email", "belt_rank", "date_of_birth", "sex"
        )
    }
    for decision in decisions:
        person = people.get(decision.get("member_id"))
        if person is None or decision.get("action") != "update":
            continue
        preview = decision.setdefault("preview", {})
        preview["current_first_name"] = person.first_name or ""
        preview["current_last_name"] = person.last_name or ""
        preview["current_email"] = person.email or ""
        preview["current_belt_rank"] = person.belt_rank or ""
        preview["current_date_of_birth"] = person.date_of_birth.isoformat() if person.date_of_birth else ""
        preview["current_sex"] = person.sex or ""


def _status(codes: list[str]) -> str:
    from members.person_data import PERSON_DATA_ERRORS

    errors = {
        "missing_last_name",
        "unknown_grade",
        "bad_date",
        "unknown_nationality",
        "other_club",
        "ssn_taken",
        "ssn_invalid",
        "dob_mismatch",
        "conflicting_member_ref",
        "unknown_member",
        "promotion_too_early",
        "duplicate_in_file",
        "overlapping_license",
        "license_hold_active",
        "bad_status",
        "bad_sex",
        *HOUSEHOLD_ERRORS,
        *PERSON_DATA_ERRORS,
    }
    warnings = {
        "ambiguous_date",
        "nationality_named",
        "empty_email",
        "possible_duplicate",
        "unknown_label",
        "would_remove",
        "caclr_corrected",
        "caclr_kept",
        "caclr_unmatched",
    }
    if any(code in errors for code in codes):
        return "error"
    if any(code in warnings for code in codes):
        return "warning"
    return "ok"


def _field_problem(codes: list[str], field_errors: list[dict], field: str, code: str | None) -> None:
    if not code:
        return
    codes.append(code)
    field_errors.append({"field": field, "code": code})


def _decide_row(sheet, row, *, by_license, by_wt, by_name, by_number, other_clubs, other_wt, latest, numbers_all, date_format=None, same_file_refs=None) -> dict:
    from members.person_data import dob_code, email_code, name_code

    codes = []
    field_errors: list[dict] = []
    stored_date = ""
    preview = {}
    signature = ""
    action = "create"
    member_id = None
    if sheet == "members":
        last_name = row["last_name"].strip()
        first_name = row["first_name"].strip()
        if not last_name:
            codes.append("missing_last_name")
        else:
            _field_problem(codes, field_errors, "last_name", name_code(last_name))
        if first_name:
            _field_problem(codes, field_errors, "first_name", name_code(first_name))
        email = row["email"].strip()
        if not email:
            codes.append("empty_email")
        else:
            email_problem = email_code(email)
            _field_problem(codes, field_errors, "email", email_problem)
            if email_problem is None:
                row["email"] = email.strip().lower()
        stored_date, date_code = _parse_date(row["date_of_birth"], date_format)
        if date_code:
            codes.append(date_code)
        elif stored_date:
            _field_problem(codes, field_errors, "date_of_birth", dob_code(date.fromisoformat(stored_date)))
        sex, sex_code = normalize_import_sex(row["sex"])
        if sex_code:
            codes.append(sex_code)
        elif sex:
            row["sex"] = sex
        grade = normalize_grade(row["belt_rank"])
        if grade:
            row["belt_rank"] = grade
        if grade and grade not in OFFICIAL_GRADE_SET:
            codes.append("unknown_grade")
        nationality = row["nationality_1"].strip()
        if nationality:
            code = normalize_country_code(nationality)
            if len(code) == 2 and code.isalpha() and code.isupper():
                if nationality.upper() != code:
                    codes.append("nationality_named")
            else:
                codes.append("unknown_nationality")
        license_id = license_key(row["ltf_licenseid"])
        wt_id = license_key(row.get("wt_licenseid", ""))
        number = row["social_security_number"].strip()
        country = (row["social_security_country"] or "LU").strip().upper() or "LU"
        compact = ""
        number_key = ""
        if number:
            from members.ssn_countries import SsnError, birth_agrees, validate_ssn
            from members.ssn_identity import ssn_hmac

            try:
                compact = validate_ssn(country, number)
            except SsnError:
                codes.append("ssn_invalid")
            if compact:
                number_key = ssn_hmac(country, compact)
                if stored_date and "bad_date" not in codes:
                    if not birth_agrees(country, compact, date.fromisoformat(stored_date)):
                        codes.append("dob_mismatch")
        matched = None
        if license_id and license_id in other_clubs:
            codes.append("other_club")
        elif wt_id and wt_id in other_wt:
            codes.append("other_club")
        elif license_id and license_id in by_license:
            matched = by_license[license_id].id
            codes.append("possible_duplicate")
            action = "update"
            signature = f"ltf:{license_id}"
            member_id = matched
        elif number_key and number_key in by_number:
            matched = by_number[number_key]
            codes.append("possible_duplicate")
            action = "update"
            signature = f"num:{matched}"
            member_id = matched
        if number_key and "other_club" not in codes:
            owner = numbers_all.get(number_key)
            if owner and owner[0] != member_id:
                codes.append("ssn_taken")
                action = "skip"
                member_id = None
        if number_key and "ssn_taken" not in codes:
            from disciplinary.identity import ssn_key_under_open_sanction

            if ssn_key_under_open_sanction(number_key):
                codes.append("license_hold_active")
        if matched is None and last_name and first_name and stored_date:
            key = (last_name.casefold(), first_name.casefold(), stored_date)
            if key in by_name:
                matched = by_name[key].id
                codes.append("possible_duplicate")
                action = "update"
                member_id = matched
            if not signature:
                signature = f"name:{key[0]}|{key[1]}|{stored_date}"
        elif license_id and not signature:
            signature = f"ltf:{license_id}"
        preview = {
            "last_name": last_name,
            "first_name": first_name,
            "date_of_birth": stored_date,
            "ltf_licenseid": row["ltf_licenseid"].strip(),
            "social_security_number": mask_social_security_number(number),
        }
        if matched and "possible_duplicate" in codes and license_id:
            pass
    elif sheet == "licences":
        member, problem = resolve_member_ref(
            row, by_ltf=by_license, by_wt=by_wt, other_ltf=other_clubs, other_wt=other_wt
        )
        if problem:
            codes.append(problem)
        elif member is None and not _ref_in_file(row, same_file_refs):
            codes.append("unknown_member")
        elif member is not None:
            member_id = member.id
            from disciplinary.holds import member_has_open_hold

            if member_has_open_hold(member):
                codes.append("license_hold_active")
        status = row["status"].strip().lower()
        if status and status not in {item.value for item in License.Status}:
            codes.append("bad_status")
        for field in ("start_date", "end_date"):
            stored, date_code = _parse_date(row[field], date_format)
            if date_code == "bad_date":
                codes.append("bad_date")
            elif date_code:
                codes.append(date_code)
                stored_date = stored
        preview = {
            "member_ref": row["member_ref"].strip(),
            "license_type": row["license_type"].strip(),
            "year": row["year"].strip(),
        }
        signature = f"licence:{row['member_ref'].strip()}|{row['year'].strip()}|{row['license_type'].strip()}"
        action = "create"
    else:
        to_grade = normalize_grade(row["to_grade"])
        from_grade = normalize_grade(row["from_grade"])
        if to_grade:
            row["to_grade"] = to_grade
        if from_grade:
            row["from_grade"] = from_grade
        if to_grade and to_grade not in OFFICIAL_GRADE_SET:
            codes.append("unknown_grade")
        if from_grade and from_grade not in OFFICIAL_GRADE_SET:
            codes.append("unknown_grade")
        stored_date, date_code = _parse_date(row["promotion_date"], date_format)
        if date_code == "bad_date" or not stored_date:
            codes.append("bad_date")
        elif date_code:
            codes.append(date_code)
        member, problem = resolve_member_ref(
            row, by_ltf=by_license, by_wt=by_wt, other_ltf=other_clubs, other_wt=other_wt
        )
        if problem:
            codes.append(problem)
        elif member is None and not _ref_in_file(row, same_file_refs):
            codes.append("unknown_member")
        elif member is not None:
            member_id = member.id
        if member and stored_date:
            latest_date = latest.get(member.id)
            if latest_date and date.fromisoformat(stored_date) < latest_date:
                codes.append("promotion_too_early")
        preview = {
            "member_ref": row["member_ref"].strip(),
            "from_grade": from_grade,
            "to_grade": to_grade,
            "promotion_date": stored_date,
        }
        signature = f"grade:{row['member_ref'].strip()}|{stored_date}|{to_grade}"
        action = "create"
    if "other_club" in codes or "missing_last_name" in codes or "unknown_member" in codes or "conflicting_member_ref" in codes:
        action = "skip"
    preview = _mask_preview(preview)
    return {
        "sheet": sheet,
        "line": row["_line"],
        "codes": codes,
        "field_errors": field_errors,
        "action": action,
        "signature": signature,
        "stored_date": stored_date,
        "preview": preview,
        "member_id": member_id,
    }


def _licence_period(row: dict, date_format: str | None) -> tuple[int, date, date] | None:
    year_text = str(row.get("year") or "").strip()
    if not year_text.isdigit():
        return None
    year = int(year_text)
    start_text, start_code = _parse_date(row.get("start_date") or "", date_format)
    end_text, end_code = _parse_date(row.get("end_date") or "", date_format)
    if start_code == "bad_date" or end_code == "bad_date":
        return None
    start = date.fromisoformat(start_text) if start_text else date(year, 1, 1)
    end = date.fromisoformat(end_text) if end_text else date(year, 12, 31)
    return year, start, end


def _licence_member_key(decision: dict) -> str:
    member_id = decision.get("member_id")
    if member_id:
        return f"id:{member_id}"
    row = decision.get("row") or {}
    for field in ("member_ref", "ltf_licenseid", "wt_licenseid"):
        key = license_key(row.get(field, ""))
        if key:
            return f"ref:{key}"
    return ""


def _mark_licence_overlap(decision: dict) -> None:
    if "overlapping_license" not in decision["codes"]:
        decision["codes"].append("overlapping_license")


def _flag_licence_overlaps(decisions: list, date_format: str | None) -> None:
    """Refuse a pending or active import row that overlaps the exclusivity rule."""
    types = {item.name.casefold(): item for item in LicenseType.objects.all()}
    skip_codes = {
        "bad_status",
        "bad_date",
        "unknown_member",
        "other_club",
        "conflicting_member_ref",
        "duplicate_in_file",
    }
    prepared = []
    for decision in decisions:
        if decision.get("sheet") != "licences" or decision.get("action") == "skip":
            continue
        if any(code in skip_codes for code in decision.get("codes") or []):
            continue
        row = decision.get("row") or {}
        kind = types.get(str(row.get("license_type") or "").strip().casefold())
        period = _licence_period(row, date_format)
        status = str(row.get("status") or "").strip().lower()
        if kind is None or period is None or not license_status_blocks_overlap(status):
            continue
        year, start, end = period
        prepared.append((decision, kind, year, start, end))

    for decision, kind, year, start, end in prepared:
        member_id = decision.get("member_id")
        if not member_id:
            continue
        exclude = [decision["license_id"]] if decision.get("license_id") else None
        if find_conflicting_licenses(
            member_ids=[member_id],
            license_type=kind,
            target_year=year,
            period_start=start,
            period_end=end,
            exclude_license_ids=exclude,
        ).exists():
            _mark_licence_overlap(decision)

    by_member: dict[str, list] = {}
    for item in prepared:
        key = _licence_member_key(item[0])
        if key:
            by_member.setdefault(key, []).append(item)
    for group in by_member.values():
        for left_index, left in enumerate(group):
            for right in group[left_index + 1 :]:
                if proposed_licenses_conflict(
                    left_type=left[1],
                    left_year=left[2],
                    left_start=left[3],
                    left_end=left[4],
                    right_type=right[1],
                    right_year=right[2],
                    right_start=right[3],
                    right_end=right[4],
                ):
                    _mark_licence_overlap(left[0])
                    _mark_licence_overlap(right[0])


def _mask_preview(preview: dict) -> dict:
    cleaned = {}
    for key, value in preview.items():
        if key == "social_security_number":
            cleaned[key] = mask_social_security_number(value) if value else ""
            if cleaned[key]:
                cleaned[key] = MASKED_SOCIAL_SECURITY_NUMBER
        else:
            cleaned[key] = value
    return cleaned
