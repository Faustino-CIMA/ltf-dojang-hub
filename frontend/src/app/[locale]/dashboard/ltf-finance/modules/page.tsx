"use client";

import { useTranslations } from "next-intl";

import { LtfFinanceLayout } from "@/components/ltf-finance/ltf-finance-layout";
import { ModuleMonitorScreen } from "@/components/ltf-finance/module-monitor-screen";

export default function ModuleMonitorPage() {
  const t = useTranslations("LtfFinance");
  return (
    <LtfFinanceLayout title={t("navModules")} subtitle={t("modulesSubtitle")}>
      <ModuleMonitorScreen />
    </LtfFinanceLayout>
  );
}
