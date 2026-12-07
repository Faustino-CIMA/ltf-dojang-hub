from __future__ import annotations

import ast
import io
import re
import tokenize
from pathlib import Path

from django.test import SimpleTestCase

BACKEND_ROOT = Path(__file__).resolve().parent.parent
SUPPRESSION_RE = re.compile(
    r"#\s*(?:type:\s*ignore\b|pyright:\s*(?:ignore\b|report\w+\s*=\s*false\b))",
    re.IGNORECASE,
)


def _is_production_python(path: Path, root: Path = BACKEND_ROOT) -> bool:
    rel = path.relative_to(root)
    parts = set(rel.parts)
    if "migrations" in parts or "__pycache__" in parts or ".venv" in parts:
        return False
    name = path.name
    if name == "tests.py" or name.startswith("test_") or name.endswith("_tests.py"):
        return False
    return True


def find_type_suppressions(root: Path = BACKEND_ROOT) -> list[str]:
    violations: list[str] = []
    for path in sorted(root.rglob("*.py")):
        if not _is_production_python(path, root):
            continue
        source = path.read_text(encoding="utf-8")
        rel = path.relative_to(root).as_posix()
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            if token.type == tokenize.COMMENT and SUPPRESSION_RE.search(token.string):
                violations.append(
                    f"{rel}:{token.start[0]}: {token.string.strip()} — "
                    "fix the underlying type/signature or import instead of silencing the type checker"
                )
    return violations


def find_deprecated_stripe_error_refs(root: Path = BACKEND_ROOT) -> list[str]:
    violations: list[str] = []
    for path in sorted(root.rglob("*.py")):
        if not _is_production_python(path, root):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        rel = path.relative_to(root).as_posix()
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Attribute)
                and node.attr == "error"
                and isinstance(node.value, ast.Name)
                and node.value.id == "stripe"
            ):
                violations.append(
                    f"{rel}:{node.lineno}: deprecated stripe.error.* reference — "
                    "use top-level stripe.StripeError / stripe.SignatureVerificationError (stripe>=14)"
                )
    return violations


class BackendTypeHygieneTests(SimpleTestCase):
    def test_no_type_checker_suppressions_in_production_code(self):
        violations = find_type_suppressions()
        self.assertEqual(
            violations,
            [],
            "Type-checker suppressions found in backend production code:\n" + "\n".join(violations),
        )

    def test_no_deprecated_stripe_error_module_references(self):
        violations = find_deprecated_stripe_error_refs()
        self.assertEqual(
            violations,
            [],
            "Deprecated stripe.error.* references found:\n" + "\n".join(violations),
        )
