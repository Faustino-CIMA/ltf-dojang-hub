export type MemberSettingsSection = "onboarding" | "publication" | "fees";

const LEGACY_MEMBER_TABS: Record<string, MemberSettingsSection> = {
  onboarding: "onboarding",
  publication: "publication",
  fees: "fees",
  membership: "fees",
};

export function legacyMemberSection(tab: string | null): MemberSettingsSection | null {
  if (!tab) return null;
  return LEGACY_MEMBER_TABS[tab] ?? null;
}

export function visibleMemberSection(section: string | null, clubMgmtOn: boolean): MemberSettingsSection {
  if (!clubMgmtOn) return "fees";
  if (section === "onboarding" || section === "publication" || section === "fees") return section;
  return "onboarding";
}
