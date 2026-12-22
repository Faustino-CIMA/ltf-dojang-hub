### Changed

- **Club data:** Import starts by choosing the lists to bring in, and the template contains only those lists. A CSV can be aimed at licenses, grades, or another chosen list. Excel sheets with ordinary names are recognised, and an unknown sheet can be assigned before the columns are mapped.

### Fixed

- **Club data:** A row with a new social security number is still checked against the name and birth date. The import progress total counts each row once. Sex values such as Male or Femme are stored only as M or F, and any other value is refused. The preview says when rows are hidden and keeps errors visible. Apply to all duplicates covers every duplicate in the file, not only the rows on screen.
