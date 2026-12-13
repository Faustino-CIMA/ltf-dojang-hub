export type LicensePriceRow = {
  id: number;
  amount: string;
  currency: string;
  effective_from: string;
  created_at: string;
};

export type LicensePriceState = "active" | "scheduled" | "past";

export type ClassifiedLicensePrice = LicensePriceRow & {
  state: LicensePriceState;
};

export type LicensePriceSummary = {
  active: LicensePriceRow | null;
  scheduled: LicensePriceRow | null;
  status: "active" | "scheduled" | "no_active_price";
  rows: ClassifiedLicensePrice[];
};

function byNewest(left: LicensePriceRow, right: LicensePriceRow) {
  const byDate = right.effective_from.localeCompare(left.effective_from);
  if (byDate !== 0) {
    return byDate;
  }
  return right.created_at.localeCompare(left.created_at);
}

function bySoonest(left: LicensePriceRow, right: LicensePriceRow) {
  const byDate = left.effective_from.localeCompare(right.effective_from);
  if (byDate !== 0) {
    return byDate;
  }
  return right.created_at.localeCompare(left.created_at);
}

export function classifyLicensePrices(rows: LicensePriceRow[], today: string): LicensePriceSummary {
  const sorted = [...rows].sort(byNewest);
  const active = sorted.find((row) => row.effective_from <= today) ?? null;
  const scheduled =
    sorted.filter((row) => row.effective_from > today).sort(bySoonest)[0] ?? null;
  return {
    active,
    scheduled,
    status: active ? "active" : scheduled ? "scheduled" : "no_active_price",
    rows: sorted.map((row) => ({
      ...row,
      state: active && row.id === active.id ? "active" : row.effective_from > today ? "scheduled" : "past",
    })),
  };
}

export function licensePriceAmountIsValid(value: string) {
  const cleaned = value.trim().replace(",", ".");
  if (!/^\d+(\.\d{1,2})?$/.test(cleaned)) {
    return false;
  }
  const amount = Number(cleaned);
  return Number.isFinite(amount) && amount >= 0;
}

export function normalizeLicensePriceAmount(value: string) {
  const cleaned = value.trim().replace(",", ".");
  return Number(cleaned).toFixed(2);
}

export function formatLicenseMoney(amount: string, currency: string) {
  const value = Number(amount);
  if (!Number.isFinite(value)) {
    return `${amount} ${currency}`;
  }
  return `${value.toFixed(2)} ${currency}`;
}
