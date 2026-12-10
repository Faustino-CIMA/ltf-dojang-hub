"""Compile changelog fragments, and reject a direct edit of CHANGELOG.md.

Fragments live in ``changelog.d/``. Each file uses the section headings
already used in CHANGELOG.md. At release time::

    python scripts/changelog_fragments.py compile --dry-run
    python scripts/changelog_fragments.py compile

The compile command writes those entries under ``## [Unreleased]`` and
deletes the fragment files it compiled. Running it again changes nothing.
``--dry-run`` prints the plan and leaves the files in place.

The check command is for CI. It fails when the pull request diff includes
``CHANGELOG.md`` unless the ``changelog-release`` label is present.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

HEADINGS: tuple[str, ...] = (
    "Added",
    "Changed",
    "Fixed",
    "Security",
    "Technical",
    "Documentation",
    "User-facing",
)
RELEASE_LABEL = "changelog-release"
UNRELEASED = "## [Unreleased]"
SKIP_FRAGMENTS = {"readme.md"}


class FragmentError(Exception):
    """A fragment file is not in the changelog shape."""


def repo_root(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit
    here = Path(__file__).resolve().parent.parent
    if (here / "CHANGELOG.md").is_file():
        return here
    return Path.cwd()


def fragment_paths(root: Path) -> list[Path]:
    folder = root / "changelog.d"
    if not folder.is_dir():
        return []
    found = [
        path
        for path in folder.glob("*.md")
        if path.is_file() and path.name.lower() not in SKIP_FRAGMENTS
    ]
    return sorted(found, key=lambda path: path.name)


def _bullet_blocks(lines: list[str], source: str) -> list[str]:
    blocks: list[str] = []
    current: list[str] = []

    def finish() -> None:
        if current:
            blocks.append("\n".join(current).rstrip())
            current.clear()

    for line in lines:
        if line.startswith("- "):
            finish()
            current.append(line)
        elif current and (line.startswith(" ") or line.startswith("\t")):
            current.append(line)
        elif line.strip() == "":
            finish()
        else:
            raise FragmentError(f"{source} has a line that is not a bullet: {line}")
    finish()
    return blocks


def parse_fragment(text: str, source: str) -> dict[str, list[str]]:
    """Return heading to bullet blocks. A fragment must use a known heading."""
    sections: dict[str, list[str]] = {}
    heading: str | None = None
    bucket: list[str] = []

    def finish() -> None:
        nonlocal bucket
        if heading is None:
            if any(line.strip() for line in bucket):
                raise FragmentError(f"{source} has text before its first heading")
        else:
            sections.setdefault(heading, []).extend(_bullet_blocks(bucket, source))
        bucket = []

    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line.startswith("### "):
            finish()
            heading = line[4:].strip()
            if heading not in HEADINGS:
                known = ", ".join(HEADINGS)
                raise FragmentError(f"{source} uses an unknown heading {heading!r}. Use one of: {known}")
            continue
        bucket.append(line)
    finish()
    if not any(sections.values()):
        raise FragmentError(f"{source} has no changelog bullets")
    return sections


def _split_changelog(text: str) -> tuple[str, str, str]:
    marker = UNRELEASED + "\n"
    start = text.find(marker)
    if start < 0:
        raise FragmentError("CHANGELOG.md has no ## [Unreleased] section")
    body_start = start + len(marker)
    rest_at = text.find("\n## ", body_start)
    if rest_at < 0:
        return text[:start], text[body_start:], ""
    return text[:start], text[body_start : rest_at + 1], text[rest_at + 1 :]


def _parse_unreleased(body: str) -> tuple[str, list[str], dict[str, list[str]]]:
    """Preamble text, heading order, and heading to existing bullets."""
    preamble: list[str] = []
    order: list[str] = []
    sections: dict[str, list[str]] = {}
    heading: str | None = None
    bucket: list[str] = []

    def finish() -> None:
        nonlocal bucket
        if heading is None:
            preamble.extend(bucket)
        else:
            sections.setdefault(heading, []).extend(_bullet_blocks(bucket, "CHANGELOG.md ## [Unreleased]"))
        bucket = []

    for line in body.split("\n"):
        if line.startswith("### "):
            finish()
            heading = line[4:].strip()
            if heading not in order:
                order.append(heading)
            sections.setdefault(heading, [])
        else:
            bucket.append(line)
    finish()
    while preamble and preamble[-1] == "":
        preamble.pop()
    return "\n".join(preamble), order, sections


def _insert_heading(order: list[str], heading: str) -> None:
    if heading in order:
        return
    rank = {name: index for index, name in enumerate(HEADINGS)}
    place = 0
    for index, name in enumerate(order):
        if name in rank and rank[name] < rank[heading]:
            place = index + 1
    order.insert(place, heading)


def _render(prefix: str, preamble: str, order: list[str], sections: dict[str, list[str]], suffix: str) -> str:
    parts = [prefix, UNRELEASED, "\n"]
    if preamble:
        parts.append(preamble)
        parts.append("\n")
    for heading in order:
        bullets = sections.get(heading) or []
        if not bullets:
            continue
        parts.append("\n")
        parts.append(f"### {heading}\n")
        for bullet in bullets:
            parts.append(bullet.rstrip())
            parts.append("\n")
    if suffix:
        if not parts[-1].endswith("\n\n") and not (len(parts) >= 2 and parts[-1] == "\n" and parts[-2].endswith("\n")):
            parts.append("\n")
        parts.append(suffix)
    elif not parts[-1].endswith("\n"):
        parts.append("\n")
    return "".join(parts)


def compile_plan(root: Path) -> tuple[str, str, list[Path], list[str]]:
    """Return original text, new text, fragment paths, and human-readable notes.

    Raises FragmentError when a fragment or the changelog is not usable.
    The new text equals the original text when every bullet is already present.
    """
    changelog_path = root / "CHANGELOG.md"
    original = changelog_path.read_text(encoding="utf-8")
    paths = fragment_paths(root)
    if not paths:
        return original, original, [], ["no fragments"]

    incoming: dict[str, list[str]] = {}
    for path in paths:
        parsed = parse_fragment(path.read_text(encoding="utf-8"), path.as_posix())
        for heading, bullets in parsed.items():
            incoming.setdefault(heading, []).extend(bullets)

    prefix, body, suffix = _split_changelog(original)
    preamble, order, sections = _parse_unreleased(body)
    notes: list[str] = []
    added = 0
    for heading in HEADINGS:
        fresh = incoming.get(heading) or []
        if not fresh:
            continue
        existing = sections.setdefault(heading, [])
        _insert_heading(order, heading)
        for bullet in fresh:
            if bullet in existing:
                notes.append(f"already present under {heading}: {bullet.splitlines()[0]}")
                continue
            existing.append(bullet)
            added += 1
            notes.append(f"{heading}: {bullet.splitlines()[0]}")
    for heading, bullets in incoming.items():
        if heading not in HEADINGS and bullets:
            raise FragmentError(f"unknown heading {heading}")

    updated = original if added == 0 else _render(prefix, preamble, order, sections, suffix)
    if added == 0:
        notes.insert(0, "changelog already contains these bullets")
    else:
        notes.insert(0, f"bullets: {added}")
    return original, updated, paths, notes


def compile_changelog(root: Path, dry_run: bool) -> str:
    _original, updated, paths, notes = compile_plan(root)
    lines = list(notes)
    if dry_run:
        for path in paths:
            lines.append(f"would delete {path.relative_to(root).as_posix()}")
        lines.append("dry run")
        return "\n".join(lines) + "\n"

    changelog_path = root / "CHANGELOG.md"
    current = changelog_path.read_text(encoding="utf-8")
    if updated != current:
        changelog_path.write_text(updated, encoding="utf-8", newline="\n")
    for path in paths:
        path.unlink()
        lines.append(f"deleted {path.relative_to(root).as_posix()}")
    return "\n".join(lines) + "\n"


def direct_edit_allowed(changed_files: list[str], labels: list[str]) -> tuple[bool, str]:
    """A CHANGELOG.md edit is allowed only with the release label."""
    edited = any(path.replace("\\", "/") == "CHANGELOG.md" for path in changed_files)
    if not edited:
        return True, "CHANGELOG.md was not edited."
    cleaned = [label.strip() for label in labels if label.strip()]
    if RELEASE_LABEL in cleaned:
        return True, "CHANGELOG.md was edited and the changelog-release label is present."
    return (
        False,
        "This pull request edits CHANGELOG.md. Add one fragment under changelog.d/ instead. "
        "A release that compiles the fragments may edit CHANGELOG.md only with the changelog-release label.",
    )


def changed_files(base: str, head: str) -> list[str]:
    result = subprocess.run(
        ["git", "diff", "--name-only", base, head],
        check=True,
        capture_output=True,
        text=True,
    )
    return [line for line in result.stdout.splitlines() if line]


def check_pull_request(base: str, head: str, labels: list[str]) -> tuple[bool, str]:
    return direct_edit_allowed(changed_files(base, head), labels)


def _compile_main(args: argparse.Namespace) -> int:
    root = repo_root(Path(args.root) if args.root else None)
    try:
        sys.stdout.write(compile_changelog(root, dry_run=args.dry_run))
    except (OSError, FragmentError) as exc:
        sys.stderr.write(f"{exc}\n")
        return 1
    return 0


def _check_main() -> int:
    base = os.environ.get("CHANGELOG_BASE_SHA", "")
    head = os.environ.get("CHANGELOG_HEAD_SHA", "")
    if not base or not head:
        sys.stderr.write("CHANGELOG_BASE_SHA and CHANGELOG_HEAD_SHA are required.\n")
        return 1
    labels = os.environ.get("CHANGELOG_LABELS", "").split(",")
    try:
        allowed, message = check_pull_request(base, head, labels)
    except subprocess.CalledProcessError as exc:
        sys.stderr.write(exc.stderr or "git diff failed\n")
        return 1
    if allowed:
        sys.stdout.write(message + "\n")
        return 0
    sys.stderr.write(message + "\n")
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile changelog fragments or check a pull request.")
    sub = parser.add_subparsers(dest="command", required=True)

    compile_parser = sub.add_parser("compile", help="Fold changelog.d fragments into CHANGELOG.md.")
    compile_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the bullets and the files that would be deleted. Change nothing.",
    )
    compile_parser.add_argument("--root", help="Repository root. Defaults to the directory that contains this script.")
    compile_parser.set_defaults(func=_compile_main)

    check_parser = sub.add_parser("check", help="Fail if this pull request edits CHANGELOG.md without the release label.")
    check_parser.set_defaults(func=lambda _args: _check_main())

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
