import { readFileSync } from "node:fs";
import path from "node:path";

function source(relative: string) {
  return readFileSync(path.join(process.cwd(), relative), "utf8");
}

describe("Médico-sportif placement", () => {
  it("keeps the club list on settings and off the members page", () => {
    const members = source("src/app/[locale]/dashboard/club/members/page.tsx");
    const settings = source("src/app/[locale]/dashboard/club/settings/page.tsx");
    expect(members).not.toContain("MedicoListPanel");
    expect(settings).toContain('value: "medico"');
    expect(settings).toContain("MedicoListPanel");
    expect(settings).toContain("/dashboard/club/medico-reminders");
  });

  it("puts manual entry inside the record tab, not above the tabs", () => {
    const club = source("src/app/[locale]/dashboard/club/members/[id]/page.tsx");
    const ltf = source("src/app/[locale]/dashboard/ltf/members/[id]/page.tsx");
    expect(club).not.toContain("CompetingMark");
    expect(ltf).not.toContain("CompetingMark");
    expect(club.indexOf("<MedicoSportifPanel")).toBeGreaterThan(club.indexOf('activeTab === "club-record"'));
    expect(ltf.indexOf("<MedicoSportifPanel")).toBeGreaterThan(ltf.indexOf('activeTab === "overview"'));
    expect(club.indexOf("<UnderlineTabs")).toBeLessThan(club.indexOf("<MedicoSportifPanel"));
  });

  it("uses the shared table and badge on reminders", () => {
    const page = source("src/app/[locale]/dashboard/club/medico-reminders/page.tsx");
    expect(page).toContain("EntityTable");
    expect(page).toContain("MedicoBadge");
    expect(page).not.toContain("type=\"checkbox\"");
    expect(page).not.toMatch(/Apte|expired|Digit/);
  });

  it("shows the médico badge from the stored result and the competing badge from the flag", () => {
    const pages = [
      "src/app/[locale]/dashboard/club/members/[id]/page.tsx",
      "src/app/[locale]/dashboard/club/members/page.tsx",
      "src/app/[locale]/dashboard/ltf/members/[id]/page.tsx",
      "src/app/[locale]/dashboard/ltf/members/page.tsx",
      "src/app/[locale]/dashboard/member/page.tsx",
      "src/components/members/medico-sportif-panel.tsx",
    ];
    for (const page of pages) {
      const text = source(page);
      expect(text).not.toContain("is_competing &&");
      expect(text).toContain("competing_badge");
      expect(text).toContain("CompetingBadge");
    }
  });
});
