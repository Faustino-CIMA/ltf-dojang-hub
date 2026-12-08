/**
 * About-step check for a typed social security number.
 * Shape and check digits stay in card-read.ts. The date rules match
 * members.ssn_countries.birth_agrees. The server remains the authority.
 */

import {
  validBelgianNumber,
  validFrenchNumber,
  validGermanPensionNumber,
  validLuxembourgNumber,
} from "@/lib/card-read";

export type JoinSsnError = "" | "ssn_invalid" | "health_card" | "birth_mismatch";

const DE_HEALTH = /^[A-Z]\d{8,10}$/;

function compactNumber(value: string) {
  return value.trim().toUpperCase().replace(/[\s.\-]/g, "");
}

function realDay(year: number, month: number, day: number) {
  if (!Number.isInteger(year) || !Number.isInteger(month) || !Number.isInteger(day)) {
    return false;
  }
  const value = new Date(Date.UTC(year, month - 1, day));
  return value.getUTCFullYear() === year && value.getUTCMonth() === month - 1 && value.getUTCDate() === day;
}

function belgianCheck(firstNine: string, born2000OrLater: boolean) {
  const base = Number((born2000OrLater ? "2" : "") + firstNine);
  return String(97 - (base % 97)).padStart(2, "0");
}

/** True when the number's date agrees, or when that date is absent. */
export function birthAgrees(country: string, number: string, recordBirth: string) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(recordBirth.trim());
  if (!match) {
    return true;
  }
  const birthYear = Number(match[1]);
  const birthMonth = Number(match[2]);
  const birthDay = Number(match[3]);
  const code = country.toUpperCase();
  if (code === "LU" && number.length >= 8 && /^\d{8}$/.test(number.slice(0, 8))) {
    const year = Number(number.slice(0, 4));
    const month = Number(number.slice(4, 6));
    const day = Number(number.slice(6, 8));
    return realDay(year, month, day) && year === birthYear && month === birthMonth && day === birthDay;
  }
  if (code === "DE" && number.length >= 8 && /^\d{6}$/.test(number.slice(2, 8))) {
    const day = Number(number.slice(2, 4));
    const month = Number(number.slice(4, 6));
    const year = Number(number.slice(6, 8));
    if (!realDay(1900 + year, month, day) && !realDay(2000 + year, month, day)) {
      return true;
    }
    return day === birthDay && month === birthMonth && year === birthYear % 100;
  }
  if (code === "FR" && number.length >= 5 && /^\d{4}$/.test(number.slice(1, 5))) {
    const year = Number(number.slice(1, 3));
    const month = Number(number.slice(3, 5));
    return year === birthYear % 100 && month === birthMonth;
  }
  if (code === "BE" && number.length >= 6 && /^\d{6}$/.test(number.slice(0, 6))) {
    const year = Number(number.slice(0, 2));
    const month = Number(number.slice(2, 4));
    const day = Number(number.slice(4, 6));
    const centuryMatches =
      number.length !== 11 || number.slice(9) === belgianCheck(number.slice(0, 9), birthYear >= 2000);
    return year === birthYear % 100 && month === birthMonth && day === birthDay && centuryMatches;
  }
  return true;
}

export function joinSsnError(country: string, value: string, birthDate: string): JoinSsnError {
  const compact = compactNumber(value);
  if (!compact) {
    return "ssn_invalid";
  }
  const code = country.toUpperCase();
  if (code === "DE" && DE_HEALTH.test(compact)) {
    return "health_card";
  }
  const valid =
    code === "LU"
      ? validLuxembourgNumber(compact)
      : code === "DE"
        ? validGermanPensionNumber(compact)
        : code === "FR"
          ? validFrenchNumber(compact)
          : code === "BE"
            ? validBelgianNumber(compact)
            : false;
  if (!valid) {
    return "ssn_invalid";
  }
  if (!birthAgrees(code, compact, birthDate)) {
    return "birth_mismatch";
  }
  return "";
}

/** Digits only. French and German numbers can contain a letter. */
export function ssnInputMode(country: string): "numeric" | undefined {
  return country === "LU" || country === "BE" ? "numeric" : undefined;
}
