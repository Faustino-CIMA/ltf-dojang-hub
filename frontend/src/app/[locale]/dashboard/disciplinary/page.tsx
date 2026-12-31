"use client";

import { useTranslations } from "next-intl";

import { DisciplinaryCasesDesk } from "@/components/disciplinary/disciplinary-cases-desk";
import { DisciplinaryDeskLayout } from "@/components/disciplinary/disciplinary-desk-layout";

export default function DisciplinaryDeskPage() {
  const t = useTranslations("Disciplinary");
  return (
    <DisciplinaryDeskLayout title={t("casesTitle")} subtitle={t("casesSubtitle")}>
      <DisciplinaryCasesDesk mode="operator" />
    </DisciplinaryDeskLayout>
  );
}
