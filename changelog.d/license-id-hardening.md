### Fixed

- **Members:** A new LTF license number keeps counting upward. Deleting a member, or clearing that number, does not hand the same number out again, and an imported gap is still left empty.
- **Members:** A WT license ID is stored without surrounding spaces and in capitals. The same ID with different spacing or capitals is refused, and a `LUX-` WT ID is not rewritten to `LTF-`.
