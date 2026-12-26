"use client";

import { useCallback, useEffect, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useRouter } from "next/navigation";

import { EmptyState } from "@/components/club-admin/empty-state";
import { EntityTable } from "@/components/club-admin/entity-table";
import { LtfFinanceLayout } from "@/components/ltf-finance/ltf-finance-layout";
import { ActionNotices } from "@/components/ui/list-page-chrome";
import { StatusBadge } from "@/components/ui/status-badge";
import {
  getLicenseCancellations,
  type LicenseCancellationRequest,
} from "@/lib/license-cancellation-api";

export default function LicenseCancellationsPage() {
  const t = useTranslations("LtfFinance");
  const common = useTranslations("Common");
  const locale = useLocale();
  const router = useRouter();
  const [rows, setRows] = useState<LicenseCancellationRequest[]>([]);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const load = useCallback(async () => {
    setIsLoading(true);
    setErrorMessage(null);
    try {
      setRows(await getLicenseCancellations("pending"));
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("cancellationLoadError"));
    } finally {
      setIsLoading(false);
    }
  }, [t]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <LtfFinanceLayout title={t("cancellationQueueTitle")} subtitle={t("cancellationQueueSubtitle")}>
      <ActionNotices error={errorMessage} onDismiss={() => setErrorMessage(null)} />
      {isLoading ? (
        <EmptyState title={t("loadingTitle")} description={t("loadingSubtitle")} loading />
      ) : rows.length === 0 ? (
        <EmptyState title={t("cancellationQueueEmptyTitle")} description={t("cancellationQueueEmptySubtitle")} />
      ) : (
        <EntityTable
          columns={[
            { key: "invoice_number", header: t("invoiceNumberLabel") },
            { key: "club_name", header: t("clubLabel") },
            {
              key: "requester_desk",
              header: t("cancellationRequesterLabel"),
              render: (row: LicenseCancellationRequest) =>
                row.requester_desk === "club_admin"
                  ? t("cancellationRequesterClub")
                  : t("cancellationRequesterLtf"),
            },
            {
              key: "total",
              header: t("totalLabel"),
              render: (row: LicenseCancellationRequest) => `${row.total} ${row.currency}`,
            },
            {
              key: "status",
              header: t("statusLabel"),
              render: () => (
                <StatusBadge label={common("cancellationRequestedBadge")} tone="warning" />
              ),
            },
          ]}
          rows={rows}
          onRowClick={(row) =>
            router.push(`/${locale}/dashboard/ltf-finance/license-cancellations/${row.id}`)
          }
        />
      )}
    </LtfFinanceLayout>
  );
}
