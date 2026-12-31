export type StuckLicenseReasonCode =
  | "blocked_by_active"
  | "year_ended"
  | "could_not_activate"
  | "license_hold_active";

export type StuckLicenseReason = {
  license_id: number;
  member_name: string;
  license_type_name: string;
  year: number;
  code: StuckLicenseReasonCode | string;
  conflicting_license_name?: string;
  conflicting_license_year?: number | null;
};

type Translate = (key: string, values?: Record<string, string | number>) => string;

export function stuckLicenseReasonText(reason: StuckLicenseReason, t: Translate): string {
  if (reason.code === "blocked_by_active") {
    return t("stuckLicenseReasonBlockedByActive", {
      type: reason.conflicting_license_name ?? "",
      year: reason.conflicting_license_year ?? "",
    });
  }
  if (reason.code === "year_ended") {
    return t("stuckLicenseReasonYearEnded");
  }
  if (reason.code === "license_hold_active") {
    return t("stuckLicenseReasonHold");
  }
  return t("stuckLicenseReasonCouldNotActivate");
}

export function stuckLicenseReasonLine(reason: StuckLicenseReason, t: Translate): string {
  const text = stuckLicenseReasonText(reason, t);
  const member = reason.member_name.trim();
  return member ? `${member}: ${text}` : text;
}
