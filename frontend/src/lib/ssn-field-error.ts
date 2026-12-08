const SSN_MESSAGE_KEYS = {
  ssn_taken: "ssnTaken",
  checksum: "ssnChecksum",
  shape: "ssnShape",
  country: "ssnCountryChoice",
  health_card: "ssnHealthCard",
  "The social security number check digit is not valid.": "ssnChecksum",
  "The social security number does not match that country's format.": "ssnShape",
  "Choose Luxembourg, Germany, France, or Belgium.": "ssnCountryChoice",
  "A German health insurance number is not accepted. Enter the pension insurance number.": "ssnHealthCard",
} as const;

export function ssnFieldLabel(message: string, translate: (key: string) => string): string {
  const key = SSN_MESSAGE_KEYS[message as keyof typeof SSN_MESSAGE_KEYS];
  return key ? translate(key) : message;
}
