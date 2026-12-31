"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import { EmptyState } from "@/components/club-admin/empty-state";
import { DisciplinaryCasesDesk } from "@/components/disciplinary/disciplinary-cases-desk";
import { ClubAdminLayout } from "@/components/club-admin/club-admin-layout";
import { getClubDisciplinaryAccess } from "@/lib/disciplinary-api";

export default function ClubDisciplinaryCasesPage() {
  const t = useTranslations("Disciplinary");
  const common = useTranslations("Common");
  const [allowed, setAllowed] = useState<boolean | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getClubDisciplinaryAccess()
      .then((access) => setAllowed(Boolean(access.can_read_cases)))
      .catch(() => {
        setAllowed(false);
        setError(t("loadError"));
      });
  }, [t]);

  return (
    <ClubAdminLayout title={t("casesTitle")} subtitle={t("clubCasesSubtitle")} hintSubtitle>
      {allowed === null ? <p className="text-sm text-muted">{common("loading")}</p> : null}
      {error ? <p className="text-sm text-destructive">{error}</p> : null}
      {allowed === false && !error ? (
        <EmptyState title={t("clubAccessDeniedTitle")} description={t("clubAccessDenied")} />
      ) : null}
      {allowed ? <DisciplinaryCasesDesk mode="committee" /> : null}
    </ClubAdminLayout>
  );
}
