"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import { EmptyState } from "@/components/club-admin/empty-state";
import { DisciplinaryRespondForm } from "@/components/disciplinary/disciplinary-respond-form";
import { MemberLayout } from "@/components/member/member-layout";
import { listMyDisciplinaryCases, type DisciplinaryCaseDetail } from "@/lib/disciplinary-api";

export default function MemberDisciplinaryPage() {
  const t = useTranslations("Disciplinary");
  const common = useTranslations("Common");
  const [rows, setRows] = useState<DisciplinaryCaseDetail[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listMyDisciplinaryCases()
      .then(setRows)
      .catch(() => setError(t("loadError")))
      .finally(() => setLoading(false));
  }, [t]);

  return (
    <MemberLayout title={t("myCasesTitle")} subtitle={t("myCasesSubtitle")}>
      {loading ? <p className="text-sm text-muted">{common("loading")}</p> : null}
      {error ? <p className="text-sm text-destructive">{error}</p> : null}
      {!loading && !error && rows.length === 0 ? (
        <EmptyState title={t("emptyTitle")} description={t("myCasesEmpty")} />
      ) : null}
      {!loading && rows.length > 0 ? (
        <div className="space-y-3">
          {rows.map((row) => (
            <DisciplinaryRespondForm
              key={row.id}
              detail={row}
              downloadPrefix={`/api/disciplinary/my-cases/${row.id}/documents`}
              onChanged={(next) => setRows((current) => current.map((item) => (item.id === next.id ? next : item)))}
            />
          ))}
        </div>
      ) : null}
    </MemberLayout>
  );
}
