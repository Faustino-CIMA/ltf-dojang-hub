"""Match Luxembourg import addresses against the cached CACLR register."""

from __future__ import annotations

import re
import unicodedata

_ABBREV = {
    "rte": "route",
    "av": "avenue",
    "ave": "avenue",
    "ch": "chemin",
    "bd": "boulevard",
    "bvd": "boulevard",
    "pl": "place",
    "r": "rue",
}


def fold_address(value: str) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.casefold().replace("'", " ").replace("’", " ")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    tokens = [_ABBREV.get(token, token) for token in text.split() if token]
    return " ".join(tokens)


def _distance(left: str, right: str) -> int:
    if left == right:
        return 0
    if not left:
        return len(right)
    if not right:
        return len(left)
    previous = list(range(len(right) + 1))
    for i, left_ch in enumerate(left, start=1):
        current = [i]
        for j, right_ch in enumerate(right, start=1):
            insert = current[j - 1] + 1
            delete = previous[j] + 1
            replace = previous[j - 1] + (left_ch != right_ch)
            current.append(min(insert, delete, replace))
        previous = current
    return previous[-1]


def load_register() -> list[tuple[str, str, str]]:
    from clubmgmt.models import LuxembourgRegisteredStreet

    return list(LuxembourgRegisteredStreet.objects.values_list("postal_code", "locality", "street"))


def match_luxembourg_address(row: dict, register: list[tuple[str, str, str]] | None = None) -> dict:
    """Return a correction, a warning, or nothing for one address row."""
    country = (row.get("country") or "LU").strip().upper() or "LU"
    if country != "LU":
        return {"status": "skip"}
    streets = register if register is not None else load_register()
    if not streets:
        return {"status": "skip"}

    postal = "".join(ch for ch in (row.get("postal_code") or "") if ch.isdigit())
    locality = (row.get("locality") or "").strip()
    street = (row.get("street") or "").strip()
    if not postal and not street and not locality:
        return {"status": "skip"}

    folded_street = fold_address(street)
    folded_locality = fold_address(locality)
    pool = [item for item in streets if not postal or item[0] == postal]
    if not pool:
        pool = streets

    scored = []
    for code, official_locality, official_street in pool:
        street_score = _distance(folded_street, fold_address(official_street)) if folded_street else 3
        locality_score = 0 if not folded_locality or folded_locality == fold_address(official_locality) else 1
        postal_score = 0 if not postal or postal == code else 2
        scored.append((street_score + locality_score + postal_score, street_score, code, official_locality, official_street))
    scored.sort(key=lambda item: (item[0], item[1], item[4].casefold()))

    exact = [
        item
        for item in scored
        if item[1] == 0 and (not folded_locality or fold_address(item[3]) == folded_locality) and (not postal or item[2] == postal)
    ]
    if len({(item[2], item[3], item[4]) for item in exact}) == 1:
        _score, _street_score, code, official_locality, official_street = exact[0]
        changed = (
            (street and street != official_street)
            or (locality and locality != official_locality)
            or (postal and postal != code)
            or (not locality and official_locality)
        )
        return {
            "status": "corrected" if changed else "exact",
            "postal_code": code,
            "locality": official_locality,
            "street": official_street,
        }

    close = [item for item in scored if item[1] <= 2 and item[0] <= 3]
    unique_close = []
    seen = set()
    for item in close:
        key = (item[2], item[3], item[4])
        if key not in seen:
            seen.add(key)
            unique_close.append(item)
    if len(unique_close) == 1 and unique_close[0][1] <= 2:
        _score, _street_score, code, official_locality, official_street = unique_close[0]
        return {
            "status": "corrected",
            "postal_code": code,
            "locality": official_locality,
            "street": official_street,
        }

    suggestions = [
        f"{item[4]}, L-{item[2]} {item[3]}"
        for item in (unique_close or scored)[:3]
        if item[4]
    ]
    return {"status": "ambiguous" if len(unique_close) > 1 else "unknown", "suggestions": suggestions}


def apply_luxembourg_address(row: dict, actions: dict | None, sheet: str, register: list[tuple[str, str, str]] | None = None) -> list[str]:
    actions = actions or {}
    line = row.get("_line")
    keep = str(actions.get(f"__caclr_keep:{sheet}:{line}") or "") == "1"
    picked = str(actions.get(f"__caclr_pick:{sheet}:{line}") or "").strip()
    entered = {
        "street": (row.get("street") or "").strip(),
        "locality": (row.get("locality") or "").strip(),
        "postal_code": (row.get("postal_code") or "").strip(),
    }
    if picked:
        match = re.fullmatch(r"(.+), L-(\d{4}) (.+)", picked)
        if match:
            row["street"] = match.group(1).strip()
            row["postal_code"] = match.group(2)
            row["locality"] = match.group(3).strip()
            row["_caclr"] = {"entered": entered, "suggestions": []}
            return ["caclr_corrected"]
    result = match_luxembourg_address(row, register)
    row["_caclr"] = {"entered": entered, "suggestions": result.get("suggestions") or []}
    if result["status"] in {"exact", "skip"}:
        return []
    if result["status"] == "corrected":
        if keep:
            return ["caclr_kept"]
        row["street"] = result["street"]
        row["locality"] = result["locality"]
        row["postal_code"] = result["postal_code"]
        return ["caclr_corrected"]
    return ["caclr_unmatched"]
