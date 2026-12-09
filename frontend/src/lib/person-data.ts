const POSTAL_LENGTH: Record<string, number> = { LU: 4, DE: 5, FR: 5, BE: 4 };

export function nameCode(value: string, required = true): string | null {
  const text = value.trim().replace(/\s+/g, " ");
  if (!text) {
    return required ? "name_invalid" : null;
  }
  if (text.length > 80) {
    return "name_invalid";
  }
  if (text.includes("@") || /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(text)) {
    return "name_looks_like_email";
  }
  const lower = text.toLowerCase();
  if (lower.includes("://") || lower.includes("www.") || /\d/.test(text)) {
    return "name_invalid";
  }
  let hasLetter = false;
  let previousWasLetter = false;
  for (const char of text) {
    if (/\p{L}/u.test(char)) {
      hasLetter = true;
      previousWasLetter = true;
      continue;
    }
    if (char === " " || char === "-" || char === "'" || char === "’") {
      previousWasLetter = false;
      continue;
    }
    if (char === ".") {
      if (!previousWasLetter) {
        return "name_invalid";
      }
      previousWasLetter = false;
      continue;
    }
    return "name_invalid";
  }
  return hasLetter ? null : "name_invalid";
}

export function emailCode(value: string): string | null {
  const text = value.trim().toLowerCase();
  if (!text) {
    return null;
  }
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(text)) {
    return "email_invalid";
  }
  return null;
}

export function phoneCode(value: string): string | null {
  const text = value.trim();
  if (!text) {
    return null;
  }
  if ([...text].some((char) => !" +0123456789.()-".includes(char))) {
    return "phone_invalid";
  }
  if ((text.match(/\+/g) || []).length > 1 || (text.includes("+") && !text.startsWith("+"))) {
    return "phone_invalid";
  }
  const digits = [...text].filter((char) => char >= "0" && char <= "9").length;
  if (digits < 6 || digits > 20) {
    return "phone_invalid";
  }
  return null;
}

export function dobCode(iso: string | null | undefined): string | null {
  if (!iso) {
    return null;
  }
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  if (!match) {
    return "dob_invalid";
  }
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const parsed = new Date(year, month - 1, day);
  if (parsed.getFullYear() !== year || parsed.getMonth() !== month - 1 || parsed.getDate() !== day) {
    return "dob_invalid";
  }
  if (year < 1900) {
    return "dob_invalid";
  }
  const today = new Date();
  const todayIso = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`;
  if (iso > todayIso) {
    return "dob_invalid";
  }
  return null;
}

export function postalProblem(postal: string, country: string): string | null {
  const text = postal.trim();
  if (!text) {
    return null;
  }
  const length = POSTAL_LENGTH[country.trim().toUpperCase()];
  if (!length) {
    return null;
  }
  return new RegExp(`^\\d{${length}}$`).test(text) ? null : "postal_code_invalid";
}
