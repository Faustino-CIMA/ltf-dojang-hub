"use client";

import { useCallback, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { Boxes, KeyRound, Languages } from "lucide-react";

import { OpsLayout } from "@/components/ops/ops-layout";
import { OpsDesksDesk } from "@/components/ops/ops-desks-desk";
import { OpsModulesDesk } from "@/components/ops/ops-modules-desk";
import { OpsTranslationsDesk } from "@/components/ops/ops-translations-desk";
import { UnderlineTabs } from "@/components/ui/underline-tabs";

const SETTINGS_TABS = ["modules", "desks", "translations"] as const;
type SettingsTab = (typeof SETTINGS_TABS)[number];

function parseSettingsTab(value: string | null): SettingsTab {
  if (value && (SETTINGS_TABS as readonly string[]).includes(value)) {
    return value as SettingsTab;
  }
  return "modules";
}

export default function OpsSettingsPage() {
  const t = useTranslations("Ops");
  const common = useTranslations("Common");
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const [activeTab, setActiveTabState] = useState<SettingsTab>(parseSettingsTab(searchParams.get("tab")));

  const setActiveTab = useCallback(
    (tab: SettingsTab) => {
      setActiveTabState(tab);
      const next = new URLSearchParams(searchParams.toString());
      if (tab === "modules") {
        next.delete("tab");
      } else {
        next.set("tab", tab);
      }
      const query = next.toString();
      router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
    },
    [pathname, router, searchParams],
  );

  return (
    <OpsLayout title={common("navSettingsHub")}>
      <div className="space-y-3">
        <UnderlineTabs
          idPrefix="ops-settings"
          ariaLabel={t("opsSettingsTabsAriaLabel")}
          value={activeTab}
          onChange={setActiveTab}
          options={[
            { value: "modules", label: t("navModules"), icon: Boxes },
            { value: "desks", label: t("navDesks"), icon: KeyRound },
            { value: "translations", label: t("navTranslations"), icon: Languages },
          ]}
        />
        {activeTab === "modules" ? <OpsModulesDesk /> : null}
        {activeTab === "desks" ? <OpsDesksDesk /> : null}
        {activeTab === "translations" ? <OpsTranslationsDesk /> : null}
      </div>
    </OpsLayout>
  );
}
