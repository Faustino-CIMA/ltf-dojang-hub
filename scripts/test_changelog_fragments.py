"""Tests for changelog fragment compile and the direct-edit check."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import changelog_fragments as fragments  # noqa: E402


SAMPLE = """# Changelog

All notable changes to this project are documented in this file.

## [Unreleased]
- **Members:** An existing note stays where it is.

## [0.13.1] - 2026-11-03

### Changed
- **Displayed version:** The version is 0.13.1.

"""


class CompileTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "changelog.d").mkdir()
        (self.root / "CHANGELOG.md").write_text(SAMPLE, encoding="utf-8")
        (self.root / "changelog.d" / "README.md").write_text("not a fragment\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _write(self, name: str, text: str) -> Path:
        path = self.root / "changelog.d" / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_a_fragment_lands_under_unreleased_and_the_old_version_stays(self) -> None:
        self._write(
            "invoice-cancel.md",
            "### Fixed\n- **Finance:** An unpaid invoice can be cancelled.\n",
        )
        report = fragments.compile_changelog(self.root, dry_run=False)
        text = (self.root / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("- **Members:** An existing note stays where it is.\n\n### Fixed\n", text)
        self.assertIn("- **Finance:** An unpaid invoice can be cancelled.\n", text)
        self.assertIn("## [0.13.1] - 2026-11-03\n\n### Changed\n- **Displayed version:** The version is 0.13.1.\n", text)
        self.assertFalse((self.root / "changelog.d" / "invoice-cancel.md").exists())
        self.assertTrue((self.root / "changelog.d" / "README.md").exists())
        self.assertIn("deleted changelog.d/invoice-cancel.md", report)

    def test_running_compile_again_changes_nothing(self) -> None:
        self._write("topic.md", "### Added\n- **Shop:** A new sticker.\n")
        fragments.compile_changelog(self.root, dry_run=False)
        first = (self.root / "CHANGELOG.md").read_text(encoding="utf-8")
        self._write("topic.md", "### Added\n- **Shop:** A new sticker.\n")
        again = fragments.compile_changelog(self.root, dry_run=False)
        self.assertEqual((self.root / "CHANGELOG.md").read_text(encoding="utf-8"), first)
        self.assertIn("changelog already contains these bullets", again)
        self.assertFalse((self.root / "changelog.d" / "topic.md").exists())
        third = fragments.compile_changelog(self.root, dry_run=False)
        self.assertEqual((self.root / "CHANGELOG.md").read_text(encoding="utf-8"), first)
        self.assertIn("no fragments", third)

    def test_dry_run_leaves_the_changelog_and_the_fragment(self) -> None:
        path = self._write("topic.md", "### Changed\n- **Members:** A label.\n")
        before = (self.root / "CHANGELOG.md").read_text(encoding="utf-8")
        report = fragments.compile_changelog(self.root, dry_run=True)
        self.assertEqual((self.root / "CHANGELOG.md").read_text(encoding="utf-8"), before)
        self.assertTrue(path.exists())
        self.assertIn("would delete changelog.d/topic.md", report)
        self.assertIn("dry run", report)
        self.assertIn("Changed: - **Members:** A label.", report)

    def test_two_fragments_in_the_same_section_follow_filename_order(self) -> None:
        self._write("b-second.md", "### Changed\n- **Members:** Second.\n")
        self._write("a-first.md", "### Changed\n- **Members:** First.\n")
        fragments.compile_changelog(self.root, dry_run=False)
        text = (self.root / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertLess(text.index("First."), text.index("Second."))

    def test_a_new_heading_is_placed_in_changelog_order(self) -> None:
        self._write("fixed.md", "### Fixed\n- **Finance:** A fix.\n")
        fragments.compile_changelog(self.root, dry_run=False)
        self._write("added.md", "### Added\n- **Shop:** A sticker.\n")
        fragments.compile_changelog(self.root, dry_run=False)
        text = (self.root / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertLess(text.index("### Added"), text.index("### Fixed"))

    def test_an_unknown_heading_is_refused_and_nothing_is_deleted(self) -> None:
        path = self._write("topic.md", "### Invented\n- **Members:** No.\n")
        before = (self.root / "CHANGELOG.md").read_text(encoding="utf-8")
        with self.assertRaises(fragments.FragmentError):
            fragments.compile_changelog(self.root, dry_run=False)
        self.assertEqual((self.root / "CHANGELOG.md").read_text(encoding="utf-8"), before)
        self.assertTrue(path.exists())

    def test_a_wrapped_bullet_stays_one_entry(self) -> None:
        self._write(
            "topic.md",
            "### Documentation\n- **Documentation:** A spec.\n  The second line stays with it.\n",
        )
        fragments.compile_changelog(self.root, dry_run=False)
        text = (self.root / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("- **Documentation:** A spec.\n  The second line stays with it.\n", text)


class CheckTests(unittest.TestCase):
    def test_a_fragment_only_change_is_allowed(self) -> None:
        allowed, message = fragments.direct_edit_allowed(["changelog.d/topic.md"], [])
        self.assertTrue(allowed)
        self.assertIn("not edited", message)

    def test_editing_the_changelog_without_the_label_is_refused(self) -> None:
        allowed, message = fragments.direct_edit_allowed(["CHANGELOG.md"], [])
        self.assertFalse(allowed)
        self.assertIn("changelog-release", message)

    def test_the_release_label_allows_the_changelog_edit(self) -> None:
        allowed, _message = fragments.direct_edit_allowed(
            ["CHANGELOG.md", "changelog.d/old.md"],
            ["changelog-release"],
        )
        self.assertTrue(allowed)

    def test_another_label_does_not_allow_the_edit(self) -> None:
        allowed, _message = fragments.direct_edit_allowed(["CHANGELOG.md"], ["faustino-ok"])
        self.assertFalse(allowed)

    def test_the_command_line_dry_run_matches_the_function(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "changelog.d").mkdir()
            (root / "CHANGELOG.md").write_text(SAMPLE, encoding="utf-8")
            (root / "changelog.d" / "topic.md").write_text(
                "### Security\n- **Security:** A note.\n",
                encoding="utf-8",
            )
            script = Path(__file__).resolve().parent / "changelog_fragments.py"
            result = subprocess.run(
                [sys.executable, str(script), "compile", "--dry-run", "--root", str(root)],
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("dry run", result.stdout)
        self.assertIn("Security: - **Security:** A note.", result.stdout)


if __name__ == "__main__":
    unittest.main()
