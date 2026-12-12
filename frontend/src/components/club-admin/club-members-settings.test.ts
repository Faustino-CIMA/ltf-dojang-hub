import { readFileSync } from "node:fs";
import path from "node:path";

import { legacyMemberSection, visibleMemberSection } from "./club-members-sections";

function source(relative: string) {
  return readFileSync(path.join(process.cwd(), relative), "utf8");
}

describe("Club settings tabs", () => {
  it("shows one Médico tab, short labels, and a Members tab", () => {
    const page = source("src/app/[locale]/dashboard/club/settings/page.tsx");
    const members = source("src/components/club-admin/club-members-settings.tsx");
    expect(page.match(/value: "medico"/g)).toHaveLength(1);
    expect(page).toContain('label: t("clubSettingsAdminsTab")');
    expect(page).toContain('label: t("clubSettingsPrintersTab")');
    expect(page).toContain('label: t("clubSettingsMedicoTab")');
    expect(page).toContain('value: "members"');
    expect(members).toContain("ClubOnboardingSettings");
    expect(members).toContain("PublicationConsentPanel");
    expect(members).toContain("MembershipFeePanel");
  });

  it("sends the old member tabs to Members", () => {
    expect(legacyMemberSection("onboarding")).toBe("onboarding");
    expect(legacyMemberSection("publication")).toBe("publication");
    expect(legacyMemberSection("fees")).toBe("fees");
    expect(legacyMemberSection("membership")).toBe("fees");
    expect(legacyMemberSection("medico")).toBeNull();
    expect(visibleMemberSection("publication", true)).toBe("publication");
    expect(visibleMemberSection("onboarding", false)).toBe("fees");
  });

  it("links examination reminders back to the Médico settings tab", () => {
    const page = source("src/app/[locale]/dashboard/club/medico-reminders/page.tsx");
    expect(page).toContain("/dashboard/club/settings?tab=medico");
    expect(page).toContain("medicoRemindersBack");
  });
});
