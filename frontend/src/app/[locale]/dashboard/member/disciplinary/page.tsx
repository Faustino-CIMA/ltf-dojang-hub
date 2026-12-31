"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import { EmptyState } from "@/components/club-admin/empty-state";
import { DisciplinaryRespondForm } from "@/components/disciplinary/disciplinary-respond-form";
import { MemberLayout } from "@/components/member/member-layout";
import { listMyDisciplinaryCases, type DisciplinaryCaseDetail } from "@/lib/disciplinary-api";

export default function MemberDisciplinaryPage() {
  const t = useTranslations("Disciplinary");
  const [rows, setRows] = useState<DisciplinaryCaseDetail[]>([]);

  useEffect(() => {
    listMyDisciplinaryCases()
      .then(setRows)
      .catch(() => setRows([]));
  }, []);

  return (
    <MemberLayout title={t("myCasesTitle")} subtitle={t("myCasesSubtitle")}>
      {rows.length === 0 ? (
        <EmptyState title={t("emptyTitle")} description={t("myCasesEmpty")} />
      ) : (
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
      )}
    </MemberLayout>
  );
}
