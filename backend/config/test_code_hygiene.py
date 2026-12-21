from __future__ import annotations

import ast
import tempfile
from datetime import date, datetime, timezone as dt_timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from clubs.document_copy import document_language
from config.email_hygiene import find_email_helper_shortcuts
from members.age import age_on, is_adult, is_underage_member, member_is_adult

BACKEND_ROOT = Path(__file__).resolve().parent.parent


def _is_production_python(path: Path, root: Path = BACKEND_ROOT) -> bool:
    rel = path.relative_to(root)
    parts = set(rel.parts)
    if "migrations" in parts or "__pycache__" in parts or ".venv" in parts:
        return False
    name = path.name
    if name == "tests.py" or name.startswith("test_") or name.endswith("_tests.py"):
        return False
    return True


def find_naive_date_now_calls(root: Path = BACKEND_ROOT) -> list[str]:
    violations: list[str] = []
    for path in sorted(root.rglob("*.py")):
        if not _is_production_python(path, root):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        rel = path.relative_to(root).as_posix()
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                continue
            attr = node.func.attr
            owner = node.func.value
            owner_name = owner.id if isinstance(owner, ast.Name) else (
                owner.attr if isinstance(owner, ast.Attribute) else None
            )
            if attr == "today" and owner_name in {"date", "datetime"}:
                violations.append(
                    f"{rel}:{node.lineno}: {owner_name}.today() uses container/UTC date; "
                    "use django.utils.timezone.localdate() instead"
                )
            elif attr == "utcnow" and owner_name == "datetime":
                violations.append(
                    f"{rel}:{node.lineno}: datetime.utcnow() returns a naive timestamp; "
                    "use django.utils.timezone.now() instead"
                )
            elif attr == "now" and owner_name == "datetime" and not node.args and not node.keywords:
                violations.append(
                    f"{rel}:{node.lineno}: naive datetime.now(); "
                    "use django.utils.timezone.now() instead"
                )
    return violations


class MemberAgeHelperTests(SimpleTestCase):
    def test_birthday_boundary(self):
        dob = date(2008, 6, 15)
        self.assertEqual(age_on(dob, date(2026, 6, 14)), 17)
        self.assertFalse(is_adult(dob, date(2026, 6, 14)))
        self.assertTrue(is_underage_member(SimpleNamespace(date_of_birth=dob), date(2026, 6, 14)))

        self.assertEqual(age_on(dob, date(2026, 6, 15)), 18)
        self.assertTrue(is_adult(dob, date(2026, 6, 15)))
        self.assertFalse(is_underage_member(SimpleNamespace(date_of_birth=dob), date(2026, 6, 15)))

    def test_missing_date_of_birth(self):
        member = SimpleNamespace(date_of_birth=None)
        self.assertIsNone(age_on(None, date(2026, 6, 15)))
        self.assertFalse(is_adult(None, date(2026, 6, 15)))
        self.assertFalse(member_is_adult(member, date(2026, 6, 15)))
        self.assertFalse(is_underage_member(member, date(2026, 6, 15)))

    def test_defaults_to_europe_luxembourg_localdate(self):
        # 23:30 UTC on 2026-06-14 is already 01:30 CEST on 2026-06-15 in Europe/Luxembourg.
        utc_evening = datetime(2026, 6, 14, 23, 30, tzinfo=dt_timezone.utc)
        dob = date(2008, 6, 15)
        with patch("django.utils.timezone.now", return_value=utc_evening):
            self.assertEqual(age_on(dob), 18)
            self.assertTrue(is_adult(dob))
            self.assertFalse(is_underage_member(SimpleNamespace(date_of_birth=dob)))


class LocalDateHygieneTests(SimpleTestCase):
    def test_no_naive_today_or_now_in_production_code(self):
        violations = find_naive_date_now_calls()
        self.assertEqual(
            violations,
            [],
            "Naive date/datetime clock calls found in production code:\n" + "\n".join(violations),
        )


OLD_EMAIL_SHORTCUTS = """
LOCALES = ("en", "fr", "de", "lb")

def normalize_locale(value):
    code = str(value or "en").split("-")[0].lower()
    return code if code in LOCALES else "en"

def _language(club):
    code = str(getattr(club, "communication_language", "") or "en").split("-")[0].lower()
    return code

def _dispatch():
    from accounts.email_layout import brand_context
    from accounts.email_view import remember_email
    from clubs.document_copy import email_copy
    from django.template.loader import render_to_string
    brand_context(None, True, "en")
    remember_email(kind="invoice", language="en")
    email_copy("reset", "en")
    render_to_string("finance/invoice_email.html", {})
    render_to_string("finance/invoice_email.txt", {})

def join_url(token, locale):
    chosen = locale if locale in {"en": 1, "fr": 1, "de": 1, "lb": 1} else "en"
    return chosen
"""


class EmailHelperHygieneTests(SimpleTestCase):
    def test_region_tags_use_the_shared_language(self):
        self.assertEqual(document_language("fr-LU"), "fr")
        self.assertEqual(document_language("de_AT"), "de")
        self.assertEqual(document_language("zz"), "en")
        self.assertEqual(document_language(None), "en")

    def test_no_second_language_list_or_hand_built_system_email(self):
        violations = find_email_helper_shortcuts()
        self.assertEqual(
            violations,
            [],
            "Email helper shortcuts found:\n" + "\n".join(violations),
        )

    def test_the_old_invoice_mail_and_locale_split_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "old_mail.py"
            sample.write_text(OLD_EMAIL_SHORTCUTS, encoding="utf-8")
            violations = find_email_helper_shortcuts(Path(tmp))
        text = "\n".join(violations)
        self.assertIn("normalize_locale() — use clubs.document_copy.document_language", text)
        self.assertIn("copied en/fr/de/lb list — use clubs.document_copy.DOCUMENT_LANGUAGES", text)
        self.assertIn("splitting a language code — use clubs.document_copy.document_language", text)
        self.assertIn("reading communication_language — use clubs.document_copy.resolve_document_language", text)
        self.assertIn("brand_context() builds a system email by hand — call accounts.email_layout.render_system_email", text)
        self.assertIn("remember_email() builds a system email by hand — call accounts.email_layout.render_system_email", text)
        self.assertIn("rendering finance/invoice_email.html — call accounts.email_layout.render_system_email", text)
        self.assertIn("rendering finance/invoice_email.txt — call accounts.email_layout.render_system_email", text)
        self.assertIn('picking a language with `in TABLE else "en"` — use clubs.document_copy.document_language', text)
        self.assertIn("email_copy() builds one language by hand — call accounts.email_layout.render_system_email", text)
