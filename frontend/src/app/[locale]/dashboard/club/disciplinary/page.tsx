"use client";

import { useTranslations } from "next-intl";

import { DisciplinaryCasesDesk } from "@/components/disciplinary/disciplinary-cases-desk";
import { ClubAdminLayout } from "@/components/club-admin/club-admin-layout";

export default function ClubDisciplinaryCasesPage() {
  const t = useTranslations("Disciplinary");
  return (
    <ClubAdminLayout title={t("casesTitle")} subtitle={t("clubCasesSubtitle")} hintSubtitle>
      <DisciplinaryCasesDesk mode="committee" />
    </ClubAdminLayout>
  );
}
