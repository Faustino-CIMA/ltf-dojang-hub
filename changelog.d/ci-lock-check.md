### Changed
- **CI:** The lock check starts from the committed lock, so a new release of a dependency that the lock already pins does not fail the build.
