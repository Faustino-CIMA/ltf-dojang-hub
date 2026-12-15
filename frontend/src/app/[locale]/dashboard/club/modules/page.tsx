"use client";

import { useTranslations } from "next-intl";

import { ClubAdminLayout } from "@/components/club-admin/club-admin-layout";
import { ClubModulesScreen } from "@/components/club-admin/club-modules-screen";

export default function ClubModulesPage() {
  const t = useTranslations("ClubAdmin");
  return (
    <ClubAdminLayout title={t("navModules")} subtitle={t("moduleOrderPageSubtitle")}>
      <ClubModulesScreen />
    </ClubAdminLayout>
  );
}
