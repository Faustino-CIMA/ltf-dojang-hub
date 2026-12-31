"use client";

import { useTranslations } from "next-intl";

import { DisciplinaryCasesDesk } from "@/components/disciplinary/disciplinary-cases-desk";
import { LtfAdminLayout } from "@/components/ltf-admin/ltf-admin-layout";

export default function LtfDisciplinaryCasesPage() {
  const t = useTranslations("Disciplinary");
  return (
    <LtfAdminLayout title={t("casesTitle")} subtitle={t("casesSubtitle")} hintSubtitle>
      <DisciplinaryCasesDesk mode="operator" />
    </LtfAdminLayout>
  );
}
