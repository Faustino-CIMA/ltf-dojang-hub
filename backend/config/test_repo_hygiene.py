from __future__ import annotations

from pathlib import Path

from django.test import SimpleTestCase

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def find_repo_hygiene_issues(repo_root: Path = REPO_ROOT) -> list[str]:
    issues: list[str] = []
    for filename in ("package.json", "package-lock.json"):
        if (repo_root / filename).exists():
            issues.append(
                f"{filename}: stray root JS manifest/lockfile causes Next.js Turbopack to detect "
                "multiple lockfiles and infer the wrong workspace root; keep JS manifests inside frontend/."
            )
    for backup in sorted(repo_root.glob("*.md.old")):
        issues.append(
            f"{backup.name}: obsolete markdown backup file in repository root; rely on git history and delete it."
        )
    return issues


class RepoHygieneTests(SimpleTestCase):
    def test_no_stray_root_lockfiles_or_markdown_backups(self):
        issues = find_repo_hygiene_issues()
        self.assertEqual(
            issues,
            [],
            "Repository hygiene issues found:\n" + "\n".join(issues),
        )
