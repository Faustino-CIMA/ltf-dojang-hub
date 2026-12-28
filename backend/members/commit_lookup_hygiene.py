"""Keep the commit-time member lookup in one helper."""

from __future__ import annotations

from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent.parent
LOOKUP_OWNER = "members/club_data_member_ref.py"
LOOKUP_CHECK = "members/commit_lookup_hygiene.py"
LOOKUP_CALLERS = (
    "members/club_data_import_commit.py",
    "members/club_data_import_household.py",
)
HELPER = "find_commit_member"


def _is_production_python(path: Path, root: Path) -> bool:
    rel = path.relative_to(root)
    parts = set(rel.parts)
    if "migrations" in parts or "__pycache__" in parts or ".venv" in parts:
        return False
    name = path.name
    if name == "tests.py" or name.startswith("test_") or name.endswith("_tests.py"):
        return False
    return True


def _copied_commit_lookup(text: str) -> bool:
    """True for the old duplicated commit lookup body."""
    return (
        'row.get("member_ref")' in text
        and 'row.get("ltf_licenseid")' in text
        and 'row.get("wt_licenseid")' in text
        and "refs.get(" in text
        and "ltf_licenseid__iexact" in text
        and "wt_licenseid__iexact" in text
    )


def find_copied_commit_member_lookups(root: Path = BACKEND_ROOT) -> list[str]:
    violations: list[str] = []
    for path in sorted(root.rglob("*.py")):
        if not _is_production_python(path, root):
            continue
        rel = path.relative_to(root).as_posix()
        if rel in {LOOKUP_OWNER, LOOKUP_CHECK}:
            continue
        text = path.read_text(encoding="utf-8")
        if _copied_commit_lookup(text):
            violations.append(
                f"{rel}: copied commit member lookup — "
                f"use members.club_data_member_ref.{HELPER}"
            )
    for rel in LOOKUP_CALLERS:
        path = root / rel
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        if HELPER not in text:
            violations.append(
                f"{rel}: commit member lookup must call "
                f"members.club_data_member_ref.{HELPER}"
            )
    return violations
