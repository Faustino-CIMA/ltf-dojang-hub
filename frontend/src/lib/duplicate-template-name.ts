export function duplicateTemplateName(
  name: string,
  existingNames: string[],
  format: (copyNumber: number) => string,
): string {
  const taken = new Set(existingNames.map((item) => item.trim().toLowerCase()));
  const first = format(1);
  if (!taken.has(first.toLowerCase())) {
    return first;
  }
  let copyNumber = 2;
  let candidate = format(copyNumber);
  while (taken.has(candidate.toLowerCase())) {
    copyNumber += 1;
    candidate = format(copyNumber);
  }
  return candidate;
}
