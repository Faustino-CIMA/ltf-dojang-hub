### Fixed

- **Members:** A new LTF license number keeps counting upward. Deleting a member, or clearing that number, does not hand the same number out again, and an imported gap is still left empty.
- **Members:** A WT license ID is stored without surrounding spaces and in capitals. The same ID with different spacing or capitals is refused, and a `LUX-` WT ID is not rewritten to `LTF-`.
- **Members:** An LTF license number cannot be typed in. It is assigned when a license is ordered, or copied in from an import. The member form shows it as text.
