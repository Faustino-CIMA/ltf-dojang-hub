export const FINANCE_SETTINGS_TABS = ["licenses", "club-fees", "module-fees", "payments"] as const;
export type FinanceSettingsTab = (typeof FINANCE_SETTINGS_TABS)[number];

export const LICENSE_SETTINGS_SECTIONS = ["license-types", "license-prices", "license-numbering"] as const;
export type LicenseSettingsSection = (typeof LICENSE_SETTINGS_SECTIONS)[number];

const LEGACY_LICENSE_TABS: Record<string, LicenseSettingsSection> = {
  "license-types": "license-types",
  "license-prices": "license-prices",
  "license-numbering": "license-numbering",
};

export function legacyLicenseSection(tab: string | null): LicenseSettingsSection | null {
  if (!tab) {
    return null;
  }
  return LEGACY_LICENSE_TABS[tab] ?? null;
}

export function parseFinanceSettingsTab(tab: string | null): FinanceSettingsTab {
  if (!tab || tab === "licenses" || legacyLicenseSection(tab)) {
    return "licenses";
  }
  if (tab === "club-fees" || tab === "module-fees" || tab === "payments") {
    return tab;
  }
  return "licenses";
}

export function visibleLicenseSection(section: string | null, tab: string | null): LicenseSettingsSection {
  const legacy = legacyLicenseSection(tab);
  if (legacy) {
    return legacy;
  }
  if (section === "license-types" || section === "license-prices" || section === "license-numbering") {
    return section;
  }
  return "license-types";
}

export function financeSettingsQuery(
  tab: FinanceSettingsTab,
  section: LicenseSettingsSection,
  current: URLSearchParams,
) {
  const next = new URLSearchParams(current.toString());
  if (tab === "licenses") {
    next.delete("tab");
    if (section === "license-types") {
      next.delete("section");
    } else {
      next.set("section", section);
    }
  } else {
    next.set("tab", tab);
    next.delete("section");
  }
  return next.toString();
}
