import {
  financeSettingsQuery,
  legacyLicenseSection,
  parseFinanceSettingsTab,
  visibleLicenseSection,
} from "./ltf-finance-settings-tabs";

describe("LTF finance settings tabs", () => {
  it("sends the old license tabs to Licenses", () => {
    expect(legacyLicenseSection("license-types")).toBe("license-types");
    expect(legacyLicenseSection("license-prices")).toBe("license-prices");
    expect(legacyLicenseSection("license-numbering")).toBe("license-numbering");
    expect(legacyLicenseSection("club-fees")).toBeNull();
    expect(parseFinanceSettingsTab("license-prices")).toBe("licenses");
    expect(parseFinanceSettingsTab("billing")).toBe("licenses");
    expect(parseFinanceSettingsTab(null)).toBe("licenses");
    expect(visibleLicenseSection(null, "license-prices")).toBe("license-prices");
    expect(visibleLicenseSection("license-numbering", null)).toBe("license-numbering");
    expect(visibleLicenseSection(null, null)).toBe("license-types");
  });

  it("keeps issue, create, edit, and window while rewriting a legacy tab", () => {
    const current = new URLSearchParams("tab=license-prices&issue=missing_price&edit=4&window=4&create=1");
    expect(financeSettingsQuery("licenses", "license-prices", current)).toBe(
      "issue=missing_price&edit=4&window=4&create=1&section=license-prices",
    );
    expect(financeSettingsQuery("licenses", "license-types", new URLSearchParams("tab=license-types&issue=missing_price"))).toBe(
      "issue=missing_price",
    );
    expect(financeSettingsQuery("club-fees", "license-prices", new URLSearchParams("section=license-prices&issue=missing_price"))).toBe(
      "issue=missing_price&tab=club-fees",
    );
  });
});
