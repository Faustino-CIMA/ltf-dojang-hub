"use client";

import { useStaleWhileLoading } from "@/components/ui/use-stale-list";
import { useCallback, useEffect, useRef, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { X, Banknote, Wallet, FileText, Ban } from "lucide-react";

import { ClubAdminLayout } from "@/components/club-admin/club-admin-layout";
import { ClubFinanceTabs, type ClubLedgerFilterValue } from "@/components/club-admin/club-finance-tabs";
import { EmptyState } from "@/components/club-admin/empty-state";
import { EntityTable } from "@/components/club-admin/entity-table";
import { useClubFinanceAccess } from "@/components/club-admin/use-club-finance-access";
import { useClubSelection } from "@/components/club-selection-provider";
import { Button } from "@/components/ui/button";
import { RowActionMenu } from "@/components/ui/row-action-menu";
import { Input } from "@/components/ui/input";
import { Modal } from "@/components/ui/modal";
import { ActionNotices, PageSizeSelect } from "@/components/ui/list-page-chrome";
import { useListPage } from "@/components/ui/use-list-page";
import { CancelInvoiceForm, canCancelInvoice } from "@/components/finance/cancel-invoice-form";
import { FinanceListFilters } from "@/components/finance/finance-list-filters";
import { FilterPills } from "@/components/ui/filter-pills";
import { DocumentCategoryBadges } from "@/components/finance/document-category-badges";
import { StatusBadge } from "@/components/ui/status-badge";
import { displayPageSize, readListPage } from "@/lib/list-page";
import {
  FinanceInvoice,
  cancelClubInvoice,
  createClubCheckoutSession,
  getClubInvoicesPage,
} from "@/lib/club-finance-api";
import { formatDisplayDateTime } from "@/lib/date-display";
import { toOrderingParam, type TableSort } from "@/lib/table-sort";
import { downloadInvoicePdf } from "@/lib/invoice-pdf";
import { channelOn } from "@/lib/payment-channels";
import { rememberCheckoutReturn } from "@/lib/checkout-return";
import { isClubLedger } from "@/lib/ltf-finance-api";

const AUTO_REFRESH_INTERVAL_MS = 30000;

type InvoiceStatusFilter = "all" | "draft" | "issued" | "paid" | "void";

export default function ClubAdminInvoicesPage() {
  const t = useTranslations("ClubAdmin");
  const common = useTranslations("Common");
  const finance = useTranslations("LtfFinance");
  const locale = useLocale();
  const pathname = usePathname();
  const router = useRouter();
  const searchParams = useSearchParams();
  const overdueIssue = searchParams.get("issue") === "overdue_7d";
  const { selectedClubId } = useClubSelection();
  const { canRecordPayments } = useClubFinanceAccess();
  const [invoices, setInvoices] = useState<FinanceInvoice[]>([]);
  const [searchInput, setSearchInput] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [invoiceStatusFilter, setInvoiceStatusFilter] = useState<InvoiceStatusFilter>("all");
  const [ledgerFilter, setLedgerFilter] = useState<ClubLedgerFilterValue>("all");
  const [pageSize, setPageSize] = useState("50");
  const [totalCount, setTotalCount] = useState(0);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [cancelTarget, setCancelTarget] = useState<FinanceInvoice | null>(null);
  const [activeOrderId, setActiveOrderId] = useState<number | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const keptList = useStaleWhileLoading("club-invoices", invoices, isLoading);
  const [tableSort, setTableSort] = useState<TableSort | null>(null);
  const ordering = toOrderingParam(tableSort);
  const [invoiceFacetCounts, setInvoiceFacetCounts] = useState({
    all: 0,
    draft: 0,
    issued: 0,
    paid: 0,
    void: 0,
  });
  const isRefreshingRef = useRef(false);
  const requestAbortRef = useRef<AbortController | null>(null);
  const hasLoadedRef = useRef(false);

  const statusFilterParam = overdueIssue
    ? "issued"
    : invoiceStatusFilter === "all"
      ? undefined
      : invoiceStatusFilter;

  const invoicesListPageSize = displayPageSize(pageSize, totalCount);
  const [currentPage, setCurrentPage] = useListPage(
    [
      searchQuery,
      pageSize,
      selectedClubId ?? "",
      invoiceStatusFilter,
      ledgerFilter,
      overdueIssue ? "issue" : "",
      tableSort?.key ?? "",
      tableSort?.direction ?? "",
    ].join("|"),
  );

  const loadData = useCallback(
    async (options?: { silent?: boolean }) => {
      const silent = options?.silent ?? false;
      const keepVisible = hasLoadedRef.current;
      requestAbortRef.current?.abort();
      const controller = new AbortController();
      isRefreshingRef.current = true;
      requestAbortRef.current = controller;
      if (!keepVisible && !silent) {
        setIsLoading(true);
      }
      if (!silent) {
        setErrorMessage(null);
      }
      const q = searchQuery || undefined;
      const clubId = selectedClubId ?? undefined;
      const ledger = ledgerFilter === "all" ? undefined : ledgerFilter;
      try {
        const [invoiceResponse, allCountRes, draftCountRes, issuedCountRes, paidCountRes, voidCountRes] =
          await Promise.all([
            readListPage(pageSize, currentPage, (page, size) =>
              getClubInvoicesPage(
                {
                  page,
                  pageSize: size,
                  clubId,
                  q,
                  status: statusFilterParam,
                  issue: overdueIssue ? "overdue_7d" : undefined,
                  ledger,
                  ordering,
                },
                { signal: controller.signal },
              ),
            ),
            getClubInvoicesPage({ page: 1, pageSize: 1, clubId, q, ledger }, { signal: controller.signal }),
            getClubInvoicesPage(
              { page: 1, pageSize: 1, clubId, q, status: "draft", ledger },
              { signal: controller.signal }
            ),
            getClubInvoicesPage(
              { page: 1, pageSize: 1, clubId, q, status: "issued", ledger },
              { signal: controller.signal }
            ),
            getClubInvoicesPage(
              { page: 1, pageSize: 1, clubId, q, status: "paid", ledger },
              { signal: controller.signal }
            ),
            getClubInvoicesPage(
              { page: 1, pageSize: 1, clubId, q, status: "void", ledger },
              { signal: controller.signal }
            ),
          ]);
        setInvoices(invoiceResponse.results);
        setTotalCount(invoiceResponse.count);
        setInvoiceFacetCounts({
          all: allCountRes.count,
          draft: draftCountRes.count,
          issued: issuedCountRes.count,
          paid: paidCountRes.count,
          void: voidCountRes.count,
        });
        hasLoadedRef.current = true;
      } catch (error) {
        if (error instanceof DOMException && error.name === "AbortError") {
          return;
        }
        if (!silent) {
          setErrorMessage(error instanceof Error ? error.message : t("invoicesLoadError"));
        }
      } finally {
        if (requestAbortRef.current === controller) {
          requestAbortRef.current = null;
          isRefreshingRef.current = false;
          if (!keepVisible && !silent) {
            setIsLoading(false);
          }
        }
      }
    },
    [currentPage, ledgerFilter, ordering, overdueIssue, pageSize, searchQuery, selectedClubId, statusFilterParam, t]
  );

  useEffect(() => {
    void loadData();
  }, [loadData]);

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      setSearchQuery(searchInput.trim());
    }, 250);
    return () => {
      window.clearTimeout(timeoutId);
    };
  }, [searchInput]);

  useEffect(() => {
    return () => {
      requestAbortRef.current?.abort();
    };
  }, []);

  useEffect(() => {
    if (typeof window === "undefined") {
      return;
    }
    const refreshInBackground = () => {
      if (document.visibilityState === "visible" && !isRefreshingRef.current) {
        void loadData({ silent: true });
      }
    };
    const intervalId = window.setInterval(refreshInBackground, AUTO_REFRESH_INTERVAL_MS);
    window.addEventListener("focus", refreshInBackground);
    document.addEventListener("visibilitychange", refreshInBackground);
    return () => {
      window.clearInterval(intervalId);
      window.removeEventListener("focus", refreshInBackground);
      document.removeEventListener("visibilitychange", refreshInBackground);
    };
  }, [loadData]);

  const handlePayNow = async (invoice: FinanceInvoice) => {
    if (!invoice.order) {
      setActionError(common("paymentMissingOrder"));
      return;
    }
    setActionError(null);
    setActiveOrderId(invoice.order);
    try {
      const response = await createClubCheckoutSession(invoice.order);
      if (response.url) {
        rememberCheckoutReturn(pathname ?? "", locale);
        window.location.href = response.url;
      }
    } catch (error) {
      const normalizedError = error instanceof Error ? error.message : String(error);
      setActionError(normalizedError || common("paymentFailed"));
    } finally {
      setActiveOrderId(null);
    }
  };

  const handleInvoicePdf = async (invoiceId: number) => {
    setActionError(null);
    try {
      await downloadInvoicePdf(invoiceId);
    } catch (error) {
      setActionError(error instanceof Error ? error.message : common("pdfDownloadFailed"));
    }
  };

  const getInvoiceStatusMeta = (status: string) => {
    switch (status) {
      case "draft":
        return { label: common("statusDraft"), tone: "neutral" as const };
      case "issued":
        return { label: t("invoiceStatusDue"), tone: "warning" as const };
      case "paid":
        return { label: common("statusPaid"), tone: "success" as const };
      case "void":
        return { label: common("statusVoid"), tone: "danger" as const };
      default:
        return { label: status, tone: "neutral" as const };
    }
  };

  const getInvoiceQuantity = useCallback((invoice: FinanceInvoice) => {
    return typeof invoice.item_quantity === "number" ? invoice.item_quantity : "-";
  }, []);

  const totalPages = Math.max(1, Math.ceil(totalCount / invoicesListPageSize));

  const columns = [
    { key: "invoice_number", header: t("invoiceNumberLabel"), sortable: true },
    {
      key: "categories",
      header: common("documentCategoryLabel"),
      render: (row: FinanceInvoice) => <DocumentCategoryBadges categories={row.categories} />,
    },
    {
      key: "status",
      header: t("statusLabel"),
      sortable: true,
      render: (row: FinanceInvoice) => {
        const meta = getInvoiceStatusMeta(row.status);
        return <StatusBadge label={meta.label} tone={meta.tone} />;
      },
    },
    {
      key: "quantity",
      header: t("qtyLabel"),
      sortable: true,
      render: (row: FinanceInvoice) => getInvoiceQuantity(row),
    },
    {
      key: "total",
      header: t("totalLabel"),
      sortable: true,
      render: (row: FinanceInvoice) => `${row.total} ${row.currency}`,
    },
    {
      key: "outstanding",
      header: t("outstandingLabel"),
      sortable: true,
      render: (row: FinanceInvoice) => `${row.outstanding ?? row.total} ${row.currency}`,
    },
    {
      key: "issued_at",
      header: t("issuedAtLabel"),
      sortable: true,
      render: (row: FinanceInvoice) => formatDisplayDateTime(row.issued_at),
    },
    {
      key: "actions",
      header: common("paymentActionsLabel"),
      render: (row: FinanceInvoice) => {
        const outstanding = Number(row.outstanding ?? row.total);
        const isOpen = ["draft", "issued"].includes(row.status) && outstanding > 0;
        const clubInternal = isClubLedger(row);
        const canPayFederation = isOpen && !clubInternal && channelOn(row.payment_channels, "card");
        const canRecord = canRecordPayments && isOpen && clubInternal;
        const canCancel = canCancelInvoice(row, canRecordPayments && clubInternal);
        const paying = activeOrderId === row.order;
        return (
          <RowActionMenu
            label={common("rowActionsLabel")}
            guide={canPayFederation ? "invoice.row-menu" : undefined}
            actions={[
              ...(canPayFederation
                ? [
                    {
                      key: "pay",
                        icon: <Banknote aria-hidden />,
                      label: paying ? common("paymentProcessing") : common("payNow"),
                      disabled: paying,
                      guide: "invoice.pay-now",
                      onSelect: () => void handlePayNow(row),
                    },
                  ]
                : []),
              ...(canRecord
                ? [
                    {
                      key: "record",
                        icon: <Wallet aria-hidden />,
                      label: t("recordPaymentButton"),
                      onSelect: () => router.push(`/${locale}/dashboard/club/payments/${row.id}/record`),
                    },
                  ]
                : []),
              ...(canCancel
                ? [
                    {
                      key: "cancel",
                      icon: <Ban aria-hidden />,
                      label: finance("cancelInvoice"),
                      onSelect: () => setCancelTarget(row),
                    },
                  ]
                : []),
              ...(row.status === "issued" || row.status === "paid"
                ? [
                    {
                      key: "pdf",
                      icon: <FileText aria-hidden />,
                      label: common("invoicePdfLabel"),
                      onSelect: () => void handleInvoicePdf(row.id),
                    },
                  ]
                : []),
            ]}
          />
        );
      },
    },
  ];

  return (
    <ClubAdminLayout title={t("invoicesTitle")} subtitle={t("invoicesSubtitle")} hintSubtitle>
      <div className="space-y-3">
        <ClubFinanceTabs />
        <ActionNotices
          error={errorMessage || actionError}
          onDismiss={() => {
            setErrorMessage(null);
            setActionError(null);
          }}
        />
        {overdueIssue ? (
          <div className="flex items-start justify-between gap-3 rounded-[var(--radius-form)] border px-3 py-2 text-sm banner-info">
            <p className="min-w-0 flex-1">{t("issuedInvoicesOverdueFilterMessage")}</p>
            <button
              type="button"
              className="inline-flex h-[var(--control-height)] min-h-[var(--control-height)] w-[var(--control-height)] shrink-0 items-center justify-center rounded-[var(--radius-form)]"
              aria-label={common("modalClose")}
              onClick={() => router.replace(`/${locale}/dashboard/club/invoices`)}
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        ) : null}

        <div className="flex flex-col gap-3">
          <div className="flex flex-col gap-3 rounded-[var(--radius-card)] border border-[var(--border)] bg-[var(--surface)] p-3">
            <div className="flex min-w-[12rem] flex-1 flex-wrap items-end gap-3">
              <div className="min-w-[10rem] flex-1">
                <Input
                  className="w-full max-w-xs"
                  placeholder={t("searchInvoicesPlaceholder")}
                  aria-label={t("searchInvoicesPlaceholder")}
                  value={searchInput}
                  onChange={(event) => setSearchInput(event.target.value)}
                />
              </div>
              <PageSizeSelect
                value={pageSize}
                onChange={setPageSize}
                ariaLabel={common("rowsPerPageLabel")}
                allLabel={common("rowsPerPageAll")}
              />
            </div>

            <div className="min-w-0 border-t border-[var(--border)] pt-3">
              <FinanceListFilters
                statusActive={overdueIssue || invoiceStatusFilter !== "all"}
                onResetStatus={() => {
                  setInvoiceStatusFilter("all");
                  if (overdueIssue) {
                    router.replace(`/${locale}/dashboard/club/invoices`);
                  }
                }}
                ledger={ledgerFilter}
                onLedgerChange={setLedgerFilter}
                status={
              <FilterPills
                ariaLabel={t("invoicesStatusFilterAriaLabel")}
                layout="wrap"
                value={overdueIssue ? "issued" : invoiceStatusFilter}
                onChange={setInvoiceStatusFilter}
                disabled={overdueIssue}
                options={[
                  { value: "all", title: t("filterAllTitle"), count: invoiceFacetCounts.all },
                  { value: "draft", title: common("statusDraft"), count: invoiceFacetCounts.draft },
                  { value: "issued", title: t("invoiceStatusDue"), count: invoiceFacetCounts.issued },
                  { value: "paid", title: common("statusPaid"), count: invoiceFacetCounts.paid },
                  { value: "void", title: common("statusVoid"), count: invoiceFacetCounts.void },
                ]}
              />
                }
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-end gap-3">
            <div className="flex flex-wrap items-center gap-2 text-sm text-[var(--muted)]">
              <span>{t("pageLabel", { current: currentPage, total: totalPages })}</span>
              <Button
                variant="outline"
                disabled={currentPage === 1}
                onClick={() => setCurrentPage((prev) => Math.max(1, prev - 1))}
              >
                {t("previousPage")}
              </Button>
              <Button
                variant="outline"
                disabled={currentPage === totalPages}
                onClick={() => setCurrentPage((prev) => Math.min(totalPages, prev + 1))}
              >
                {t("nextPage")}
              </Button>
            </div>
          </div>
        </div>

        {keptList.showSkeleton ? (
          <EmptyState title={t("loadingTitle")} description={t("loadingSubtitle")} loading />
        ) : keptList.rows.length === 0 ? (
          <EmptyState title={t("noInvoicesTitle")} description={t("noInvoicesSubtitle")} />
        ) : (
          <EntityTable
            columns={columns}
            rows={keptList.rows}
            sort={tableSort}
            onSortChange={setTableSort}
            onRowClick={(row) => router.push(`/${locale}/dashboard/club/invoices/${row.id}`)}
          />
        )}
        <Modal title={finance("cancelInvoice")} isOpen={cancelTarget !== null} onClose={() => setCancelTarget(null)}>
          {cancelTarget ? (
            <CancelInvoiceForm
              reasonFieldId={`cancel-invoice-${cancelTarget.id}`}
              onSubmit={(input) => cancelClubInvoice(cancelTarget.id, input)}
              onDone={(updated) => {
                setInvoices((current) => current.map((row) => (row.id === updated.id ? updated : row)));
                void loadData({ silent: true });
              }}
            />
          ) : null}
        </Modal>
      </div>
    </ClubAdminLayout>
  );
}
