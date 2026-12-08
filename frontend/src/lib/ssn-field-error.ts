const GENERIC = "ssnInvalid";

const SSN_MESSAGE_KEYS = {
  ssn_invalid: GENERIC,
  ssn_unaccepted: "ssnUnaccepted",
  ssn_taken: "ssnTaken",
  checksum: GENERIC,
  shape: GENERIC,
  country: GENERIC,
  health_card: GENERIC,
  birth_mismatch: GENERIC,
  "The social security number check digit is not valid.": GENERIC,
  "The social security number does not match that country's format.": GENERIC,
  "Choose Luxembourg, Germany, France, or Belgium.": GENERIC,
  "A German health insurance number is not accepted. Enter the pension insurance number.": GENERIC,
  "The date in the social security number does not match the date of birth.": GENERIC,
} as const;

export function ssnFieldLabel(message: string, translate: (key: string) => string): string {
  const key = SSN_MESSAGE_KEYS[message as keyof typeof SSN_MESSAGE_KEYS];
  return key ? translate(key) : message;
}
