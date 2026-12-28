### Security
- **Club data:** Import matches a social security number through `ssn_key` and does not decrypt stored numbers to do that. A date of birth that does not match the date in the number is `dob_mismatch`, and the row is not saved.
