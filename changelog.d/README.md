# Changelog fragments

A pull request adds one file here instead of editing `CHANGELOG.md`.

Name it after the branch or the topic, for example `changelog.d/invoice-cancel.md`. Use the same section headings as `CHANGELOG.md`:

- Added
- Changed
- Fixed
- Security
- Technical
- Documentation
- User-facing

```
### Changed
- **Members:** What changed, in the same style as the changelog.
```

`README.md` in this folder is not a fragment.

At release, from the repository root:

```
python scripts/changelog_fragments.py compile --dry-run
python scripts/changelog_fragments.py compile
```

The first line prints the bullets and the files that would be removed. The second writes those entries under `## [Unreleased]` and deletes the fragment files. Running it again changes nothing.

A pull request that edits `CHANGELOG.md` fails the `Changelog fragments` check. The maintainer adds the `changelog-release` label only on the release pull request that commits the compiled changelog.
