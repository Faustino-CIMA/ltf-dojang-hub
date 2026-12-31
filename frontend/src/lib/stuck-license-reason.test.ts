import de from "../messages/de.json";
import en from "../messages/en.json";
import fr from "../messages/fr.json";
import lb from "../messages/lb.json";
import { stuckLicenseReasonLine, stuckLicenseReasonText } from "./stuck-license-reason";

const KEYS = [
  "overviewActionPaidOrdersPendingLicenses",
  "paidOrdersPendingLicensesFilterMessage",
  "stuckLicenseReasonLabel",
  "stuckLicenseReasonBlockedByActive",
  "stuckLicenseReasonYearEnded",
  "stuckLicenseReasonCouldNotActivate",
  "stuckLicenseReasonHold",
] as const;

const translate = (key: string, values?: Record<string, string | number>) => {
  if (key === "stuckLicenseReasonBlockedByActive") {
    return `Blocked by active ${values?.type} ${values?.year} license`;
  }
  if (key === "stuckLicenseReasonYearEnded") {
    return "License year has ended";
  }
  return "Could not be activated";
};

describe("stuck license reasons", () => {
  it("names the active license that blocked activation", () => {
    expect(
      stuckLicenseReasonText(
        {
          license_id: 9,
          member_name: "Keller Lea",
          license_type_name: "Annual",
          year: 2026,
          code: "blocked_by_active",
          conflicting_license_name: "Semi",
          conflicting_license_year: 2026,
        },
        translate,
      ),
    ).toBe("Blocked by active Semi 2026 license");
  });

  it("puts the member name in front of the reason", () => {
    expect(
      stuckLicenseReasonLine(
        {
          license_id: 9,
          member_name: "Keller Lea",
          license_type_name: "Annual",
          year: 2025,
          code: "year_ended",
        },
        translate,
      ),
    ).toBe("Keller Lea: License year has ended");
  });

  it.each([
    ["en", en],
    ["de", de],
    ["fr", fr],
    ["lb", lb],
  ])("has the stuck-license copy in %s", (_locale, messages) => {
    const finance = messages.LtfFinance as Record<string, string>;
    for (const key of KEYS) {
      expect(finance[key]?.trim()).toBeTruthy();
    }
    expect(finance.stuckLicenseReasonBlockedByActive).toContain("{type}");
    expect(finance.stuckLicenseReasonBlockedByActive).toContain("{year}");
  });
});
