"use client";

import { useCallback, useEffect, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useRouter, useSearchParams } from "next/navigation";

import { EmptyState } from "@/components/club-admin/empty-state";
import { EntityTable } from "@/components/club-admin/entity-table";
import { FinanceListFilters } from "@/components/finance/finance-list-filters";
import { LtfFinanceLayout } from "@/components/ltf-finance/ltf-finance-layout";
import { FilterPills } from "@/components/ui/filter-pills";
import { ActionNotices } from "@/components/ui/list-page-chrome";
import { StatusBadge } from "@/components/ui/status-badge";
import { formatDisplayDate } from "@/lib/date-display";
import {
  getLicenseCancellationCounts,
  getLicenseCancellations,
  type LicenseCancellationCounts,
  type LicenseCancellationRequest,
} from "@/lib/license-cancellation-api";

type CancellationTab = "pending" | "approved" | "declined" | "all";

function tabFromParam(raw: string | null): CancellationTab {
  if (raw === "approved" || raw === "declined" || raw === "all") {
    return raw;
  }
  return "pending";
}

export default function LicenseCancellationsPage() {
  const t = useTranslations("LtfFinance");
  const common = useTranslations("Common");
  const locale = useLocale();
  const router = useRouter();
  const searchParams = useSearchParams();
  const tab = tabFromParam(searchParams.get("status"));
  const [rows, setRows] = useState<LicenseCancellationRequest[]>([]);
  const [counts, setCounts] = useState<LicenseCancellationCounts>({
    pending: 0,
    approved: 0,
    declined: 0,
    all: 0,
  });
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const load = useCallback(async () => {
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const [list, facet] = await Promise.all([
        getLicenseCancellations(tab),
        getLicenseCancellationCounts(),
      ]);
      setRows(list);
      setCounts(facet);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("cancellationLoadError"));
    } finally {
      setIsLoading(false);
    }
  }, [t, tab]);

  useEffect(() => {
    void load();
  }, [load]);

  const setTab = (next: CancellationTab) => {
    const suffix = next === "pending" ? "" : `?status=${next}`;
    router.replace(`/${locale}/dashboard/ltf-finance/license-cancellations${suffix}`);
  };

  const statusLabel = (status: string) => {
    if (status === "approved") {
      return t("cancellationStatusApproved");
    }
    if (status === "declined") {
      return t("cancellationStatusDeclined");
    }
    return common("cancellationRequestedBadge");
  };

  const emptyTitle =
    tab === "approved"
      ? t("cancellationApprovedEmptyTitle")
      : tab === "declined"
        ? t("cancellationDeclinedEmptyTitle")
        : tab === "all"
          ? t("cancellationAllEmptyTitle")
          : t("cancellationQueueEmptyTitle");
  const emptySubtitle =
    tab === "pending" ? t("cancellationQueueEmptySubtitle") : t("cancellationHistoryEmptySubtitle");

  return (
    <LtfFinanceLayout title={t("cancellationQueueTitle")} subtitle={t("cancellationQueueSubtitle")}>
      <ActionNotices error={errorMessage} onDismiss={() => setErrorMessage(null)} />
      <FinanceListFilters
        statusActive={tab !== "pending"}
        onResetStatus={() => setTab("pending")}
        status={
          <FilterPills
            ariaLabel={t("cancellationStatusFilterAriaLabel")}
            layout="wrap"
            value={tab}
            onChange={setTab}
            options={[
              { value: "pending", title: t("cancellationTabOpen"), count: counts.pending },
              { value: "approved", title: t("cancellationTabApproved"), count: counts.approved },
              { value: "declined", title: t("cancellationTabDeclined"), count: counts.declined },
              { value: "all", title: t("filterAllTitle"), count: counts.all },
            ]}
          />
        }
      />
      {isLoading ? (
        <EmptyState title={t("loadingTitle")} description={t("loadingSubtitle")} loading />
      ) : rows.length === 0 ? (
        <EmptyState title={emptyTitle} description={emptySubtitle} />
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
              render: (row: LicenseCancellationRequest) => (
                <StatusBadge
                  label={statusLabel(row.status)}
                  tone={row.status === "pending" ? "warning" : row.status === "approved" ? "success" : "neutral"}
                />
              ),
            },
            ...(tab === "pending"
              ? []
              : [
                  {
                    key: "resolved_at",
                    header: t("cancellationResolvedOnLabel"),
                    render: (row: LicenseCancellationRequest) =>
                      row.resolved_at ? formatDisplayDate(row.resolved_at) : "—",
                  },
                  {
                    key: "resolved_by_name",
                    header: t("cancellationResolvedByLabel"),
                    render: (row: LicenseCancellationRequest) => row.resolved_by_name || "—",
                  },
                  {
                    key: "history",
                    header: t("cancellationHistoryLabel"),
                    render: (row: LicenseCancellationRequest) =>
                      row.status === "approved"
                        ? row.credit_number || "—"
                        : row.status === "declined"
                          ? row.decline_reason || "—"
                          : "—",
                  },
                ]),
          ]}
          rows={rows}
          onRowClick={(row) =>
            router.push(
              `/${locale}/dashboard/ltf-finance/license-cancellations/${row.id}?status=${tab}`,
            )
          }
        />
      )}
    </LtfFinanceLayout>
  );
}
