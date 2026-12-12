"use client";

import { ClipboardList, Newspaper, Percent } from "lucide-react";
import { useTranslations } from "next-intl";

import { ClubOnboardingSettings } from "@/components/clubmgmt/club-onboarding-settings";
import { MembershipFeePanel } from "@/components/clubmgmt/membership-fee-panel";
import { PublicationConsentPanel } from "@/components/clubmgmt/publication-consent-panel";
import { UnderlineTabs } from "@/components/ui/underline-tabs";

import { type MemberSettingsSection, visibleMemberSection } from "@/components/club-admin/club-members-sections";

export type { MemberSettingsSection } from "@/components/club-admin/club-members-sections";
export { legacyMemberSection, visibleMemberSection } from "@/components/club-admin/club-members-sections";

export function ClubMembersSettings({
  clubId,
  clubMgmtOn,
  section,
  onSectionChange,
  onError,
  onSuccess,
}: {
  clubId: number;
  clubMgmtOn: boolean;
  section: MemberSettingsSection;
  onSectionChange: (section: MemberSettingsSection) => void;
  onError: (message: string) => void;
  onSuccess: (message: string) => void;
}) {
  const t = useTranslations("ClubAdmin");
  const shown = visibleMemberSection(section, clubMgmtOn);

  return (
    <div className="space-y-3" id="club-members-settings">
      {clubMgmtOn ? (
        <UnderlineTabs
          idPrefix="club-members-settings"
          ariaLabel={t("clubSettingsMembersTabsAriaLabel")}
          value={shown}
          onChange={onSectionChange}
          options={[
            { value: "onboarding", label: t("clubSettingsOnboardingTab"), icon: ClipboardList },
            { value: "publication", label: t("clubSettingsPublicationTab"), icon: Newspaper },
            { value: "fees", label: t("clubSettingsFeesTab"), icon: Percent },
          ]}
        />
      ) : null}
      <div id={`club-members-${shown}`}>
        {shown === "onboarding" ? (
          <ClubOnboardingSettings clubId={clubId} onError={onError} onSuccess={onSuccess} />
        ) : null}
        {shown === "publication" ? <PublicationConsentPanel clubId={clubId} /> : null}
        {shown === "fees" ? (
          <MembershipFeePanel clubId={clubId} onSuccess={onSuccess} onError={onError} />
        ) : null}
      </div>
    </div>
  );
}
