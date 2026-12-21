from __future__ import annotations

import ast
from pathlib import Path

from clubs.document_copy import DOCUMENT_LANGUAGES

BACKEND_ROOT = Path(__file__).resolve().parent.parent

LANGUAGE_OWNER = "clubs/document_copy.py"
EMAIL_RENDER_OWNER = "accounts/email_layout.py"
FIELD_OWNERS = frozenset(
    {
        LANGUAGE_OWNER,
        "clubs/models.py",
        "clubs/serializers.py",
        "members/models.py",
        "members/serializers.py",
        "members/views.py",
    }
)
LANGUAGE_CODES = frozenset(DOCUMENT_LANGUAGES)
HAND_BUILT_EMAIL = frozenset({"brand_context", "remember_email"})
OWNED_TEMPLATES = frozenset(
    {
        "email/base.html",
        "finance/invoice_email.html",
        "finance/invoice_email.txt",
    }
)


def _is_production_python(path: Path, root: Path) -> bool:
    rel = path.relative_to(root)
    parts = set(rel.parts)
    if "migrations" in parts or "__pycache__" in parts or ".venv" in parts:
        return False
    name = path.name
    if name == "tests.py" or name.startswith("test_") or name.endswith("_tests.py"):
        return False
    return True


def _called_name(node: ast.Call) -> str | None:
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return None


def _language_code_collection(node: ast.AST) -> bool:
    if not isinstance(node, (ast.Set, ast.Tuple, ast.List)):
        return False
    if len(node.elts) != 4:
        return False
    values: list[str] = []
    for elt in node.elts:
        if not isinstance(elt, ast.Constant) or not isinstance(elt.value, str):
            return False
        values.append(elt.value)
    return set(values) == LANGUAGE_CODES


def _fallback_language_pick(node: ast.AST) -> bool:
    """True for `locale if locale in TABLE else "en"`, a second language picker."""
    if not isinstance(node, ast.IfExp):
        return False
    if not (isinstance(node.orelse, ast.Constant) and node.orelse.value == "en"):
        return False
    test = node.test
    if not isinstance(test, ast.Compare) or len(test.ops) != 1 or not isinstance(test.ops[0], ast.In):
        return False
    if len(test.comparators) != 1:
        return False
    left = test.left
    body = node.body
    if isinstance(left, ast.Name) and isinstance(body, ast.Name):
        return left.id == body.id
    return False


def _language_prefix_split(node: ast.AST) -> bool:
    if not isinstance(node, ast.Subscript):
        return False
    index = node.slice
    if isinstance(index, ast.Constant):
        picked = index.value
    else:
        return False
    if picked != 0:
        return False
    call = node.value
    if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute):
        return False
    if call.func.attr != "split" or not call.args:
        return False
    separator = call.args[0]
    return isinstance(separator, ast.Constant) and separator.value == "-"


def _reads_communication_language(node: ast.AST) -> bool:
    if isinstance(node, ast.Attribute) and node.attr == "communication_language":
        return True
    if not isinstance(node, ast.Call):
        return False
    if _called_name(node) != "getattr" or len(node.args) < 2:
        return False
    field = node.args[1]
    return isinstance(field, ast.Constant) and field.value == "communication_language"


def _template_name(node: ast.Call) -> str | None:
    if _called_name(node) != "render_to_string" or not node.args:
        return None
    arg = node.args[0]
    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
        return arg.value
    return None


def find_email_helper_shortcuts(root: Path = BACKEND_ROOT) -> list[str]:
    violations: list[str] = []
    for path in sorted(root.rglob("*.py")):
        if not _is_production_python(path, root):
            continue
        rel = path.relative_to(root).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == "normalize_locale":
                violations.append(
                    f"{rel}:{node.lineno}: normalize_locale() — "
                    "use clubs.document_copy.document_language"
                )
            if rel != LANGUAGE_OWNER and _language_code_collection(node):
                violations.append(
                    f"{rel}:{node.lineno}: copied en/fr/de/lb list — "
                    "use clubs.document_copy.DOCUMENT_LANGUAGES"
                )
            if rel != LANGUAGE_OWNER and _language_prefix_split(node):
                violations.append(
                    f"{rel}:{node.lineno}: splitting a language code — "
                    "use clubs.document_copy.document_language"
                )
            if rel != LANGUAGE_OWNER and _fallback_language_pick(node):
                violations.append(
                    f"{rel}:{node.lineno}: picking a language with `in TABLE else \"en\"` — "
                    "use clubs.document_copy.document_language"
                )
            if rel not in FIELD_OWNERS and _reads_communication_language(node):
                violations.append(
                    f"{rel}:{node.lineno}: reading communication_language — "
                    "use clubs.document_copy.resolve_document_language"
                )
            if not isinstance(node, ast.Call):
                continue
            name = _called_name(node)
            if rel != LANGUAGE_OWNER and name == "email_copy":
                violations.append(
                    f"{rel}:{node.lineno}: email_copy() builds one language by hand — "
                    "call accounts.email_layout.render_system_email"
                )
            if rel != EMAIL_RENDER_OWNER and name in HAND_BUILT_EMAIL:
                violations.append(
                    f"{rel}:{node.lineno}: {name}() builds a system email by hand — "
                    "call accounts.email_layout.render_system_email"
                )
            template = _template_name(node)
            if rel != EMAIL_RENDER_OWNER and template in OWNED_TEMPLATES:
                violations.append(
                    f"{rel}:{node.lineno}: rendering {template} — "
                    "call accounts.email_layout.render_system_email"
                )
    return violations
