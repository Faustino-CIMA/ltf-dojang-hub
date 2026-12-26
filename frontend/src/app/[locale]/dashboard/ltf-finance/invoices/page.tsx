"use client";

import { useStaleWhileLoading } from "@/components/ui/use-stale-list";
import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useLocale, useTranslations } from "next-intl";
import { useRouter, useSearchParams } from "next/navigation";
import { X, Wallet, FileText } from "lucide-react";

import { useClubSelection } from "@/components/club-selection-provider";
import { EmptyState } from "@/components/club-admin/empty-state";
import { EntityTable } from "@/components/club-admin/entity-table";
import { SummaryCard } from "@/components/club-admin/summary-card";
import { LtfFinanceLayout } from "@/components/ltf-finance/ltf-finance-layout";
import { RowActionMenu } from "@/components/ui/row-action-menu";
import { FinanceListFilters } from "@/components/finance/finance-list-filters";
import { FilterPills } from "@/components/ui/filter-pills";
import { Input } from "@/components/ui/input";
import {
  ListActionsRow,
  ListPagination,
  ListToolbarPanel,
  PageNotice,
  PageSizeSelect,
  ActionNotices,
} from "@/components/ui/list-page-chrome";
import { useListPage } from "@/components/ui/use-list-page";
import { displayPageSize, readListPage } from "@/lib/list-page";
import { DocumentCategoryBadges } from "@/components/finance/document-category-badges";
import { InvoiceCreditBadges } from "@/components/finance/invoice-credit-badges";
import { StatusBadge } from "@/components/ui/status-badge";
import { formatDisplayDateTime } from "@/lib/date-display";
import { toOrderingParam, type TableSort } from "@/lib/table-sort";
import { downloadInvoicePdf } from "@/lib/invoice-pdf";
import {
  FinanceInvoice,
  getFinanceInvoiceTotals,
  getFinanceInvoicesPage,
} from "@/lib/ltf-finance-api";

const AUTO_REFRESH_INTERVAL_MS = 30000;

type InvoiceStatusFilter = "all" | "draft" | "issued" | "paid" | "void";
type InvoiceCreditFilter = "all" | "with_credit_note" | "refund_due";

export default function LtfFinanceInvoicesPage() {
  const t = useTranslations("LtfFinance");
  const common = useTranslations("Common");
  const locale = useLocale();
  const router = useRouter();
  const searchParams = useSearchParams();
  const overdueIssue = searchParams.get("issue") === "overdue_7d";
  const [invoices, setInvoices] = useState<FinanceInvoice[]>([]);
  const [searchInput, setSearchInput] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [pageSize, setPageSize] = useState("50");
  const [statusFilter, setStatusFilter] = useState<InvoiceStatusFilter>("all");
  const [creditFilter, setCreditFilter] = useState<InvoiceCreditFilter>("all");
  const [totalInvoiceCount, setTotalInvoiceCount] = useState(0);
  const [outstandingAmount, setOutstandingAmount] = useState("0.00");
  const [outstandingCurrency, setOutstandingCurrency] = useState("EUR");
  const [invoiceFacetCounts, setInvoiceFacetCounts] = useState({
    all: 0,
    draft: 0,
    issued: 0,
    paid: 0,
    void: 0,
  });
  const [creditFacetCounts, setCreditFacetCounts] = useState({
    all: 0,
    with_credit_note: 0,
    refund_due: 0,
  });
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const keptList = useStaleWhileLoading("ltf-invoices", invoices, isLoading);
  const [tableSort, setTableSort] = useState<TableSort | null>(null);
  const ordering = toOrderingParam(tableSort);
  const isRefreshingRef = useRef(false);
  const requestAbortRef = useRef<AbortController | null>(null);
  const { selectedClubId } = useClubSelection();
  const [currentPage, setCurrentPage] = useListPage(
    [
      selectedClubId ?? "",
      searchQuery,
      pageSize,
      statusFilter,
      creditFilter,
      overdueIssue ? "issue" : "",
      tableSort?.key ?? "",
      tableSort?.direction ?? "",
    ].join("|"),
  );

  const loadInvoices = useCallback(
    async (options?: { silent?: boolean; includeStatic?: boolean }) => {
      const silent = options?.silent ?? false;
      const includeStatic = options?.includeStatic ?? true;
      if (isRefreshingRef.current) {
        return;
      }
      const controller = new AbortController();
      isRefreshingRef.current = true;
      requestAbortRef.current = controller;
      if (!silent) {
        setIsLoading(true);
        setErrorMessage(null);
      }
      try {
        const facetParams = {
          q: searchQuery || undefined,
          clubId: selectedClubId ?? undefined,
        };
        const invoicesPromise = readListPage(pageSize, currentPage, (page, size) =>
          getFinanceInvoicesPage(
            {
              page,
              pageSize: size,
              q: searchQuery || undefined,
              status: overdueIssue ? "issued" : statusFilter === "all" ? undefined : statusFilter,
              clubId: selectedClubId ?? undefined,
              issue: overdueIssue ? "overdue_7d" : undefined,
              credit: creditFilter === "all" ? undefined : creditFilter,
              ordering,
            },
            { signal: controller.signal },
          ),
        );
        if (includeStatic) {
          const [
            invoiceResponse,
            totalsResponse,
            allCountRes,
            draftCountRes,
            issuedCountRes,
            paidCountRes,
            voidCountRes,
            creditCountRes,
            refundDueCountRes,
          ] = await Promise.all([
            invoicesPromise,
            getFinanceInvoiceTotals(facetParams, { signal: controller.signal }),
            getFinanceInvoicesPage({ page: 1, pageSize: 1, ...facetParams }, { signal: controller.signal }),
            getFinanceInvoicesPage(
              { page: 1, pageSize: 1, ...facetParams, status: "draft" },
              { signal: controller.signal }
            ),
            getFinanceInvoicesPage(
              { page: 1, pageSize: 1, ...facetParams, status: "issued" },
              { signal: controller.signal }
            ),
            getFinanceInvoicesPage(
              { page: 1, pageSize: 1, ...facetParams, status: "paid" },
              { signal: controller.signal }
            ),
            getFinanceInvoicesPage(
              { page: 1, pageSize: 1, ...facetParams, status: "void" },
              { signal: controller.signal }
            ),
            getFinanceInvoicesPage(
              { page: 1, pageSize: 1, ...facetParams, credit: "with_credit_note" },
              { signal: controller.signal }
            ),
            getFinanceInvoicesPage(
              { page: 1, pageSize: 1, ...facetParams, credit: "refund_due" },
              { signal: controller.signal }
            ),
          ]);
          setInvoices(invoiceResponse.results);
          setTotalInvoiceCount(invoiceResponse.count);
          setOutstandingAmount(totalsResponse.outstanding_amount);
          setOutstandingCurrency(totalsResponse.currency);
          setInvoiceFacetCounts({
            all: allCountRes.count,
            draft: draftCountRes.count,
            issued: issuedCountRes.count,
            paid: paidCountRes.count,
            void: voidCountRes.count,
          });
          setCreditFacetCounts({
            all: allCountRes.count,
            with_credit_note: creditCountRes.count,
            refund_due: refundDueCountRes.count,
          });
        } else {
          const invoiceResponse = await invoicesPromise;
          setInvoices(invoiceResponse.results);
          setTotalInvoiceCount(invoiceResponse.count);
        }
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
        }
        isRefreshingRef.current = false;
        if (!silent) {
          setIsLoading(false);
        }
      }
    },
    [creditFilter, currentPage, ordering, overdueIssue, pageSize, searchQuery, selectedClubId, statusFilter, t]
  );

  useEffect(() => {
    void loadInvoices();
  }, [loadInvoices]);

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
      if (document.visibilityState === "visible") {
        void loadInvoices({ silent: true, includeStatic: false });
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
  }, [loadInvoices]);

  const resolvedPageSize = displayPageSize(pageSize, totalInvoiceCount);
  const totalPages = Math.max(1, Math.ceil(totalInvoiceCount / resolvedPageSize));

  useEffect(() => {
    if (currentPage > totalPages) {
      setCurrentPage(totalPages);
    }
  }, [currentPage, setCurrentPage, totalPages]);

  const getInvoiceStatusMeta = useCallback(
    (status: string) => {
      switch (status) {
        case "draft":
          return { label: common("statusDraft"), tone: "neutral" as const };
        case "issued":
          return { label: common("statusIssued"), tone: "warning" as const };
        case "paid":
          return { label: common("statusPaid"), tone: "success" as const };
        case "void":
          return { label: common("statusVoid"), tone: "danger" as const };
        default:
          return { label: status, tone: "neutral" as const };
      }
    },
    [common]
  );

  const handleInvoicePdf = useCallback(
    async (invoiceId: number) => {
      setActionError(null);
      try {
        await downloadInvoicePdf(invoiceId);
      } catch (error) {
        setActionError(error instanceof Error ? error.message : common("pdfDownloadFailed"));
      }
    },
    [common]
  );

  const columns = useMemo(
    () => [
      { key: "invoice_number", header: t("invoiceNumberLabel"), sortable: true },
      {
        key: "categories",
        header: common("documentCategoryLabel"),
        render: (row: FinanceInvoice) => <DocumentCategoryBadges categories={row.categories} />,
      },
      {
        key: "club",
        header: t("clubLabel"),
        sortable: true,
        render: (row: FinanceInvoice) => row.club_name || String(row.club),
      },
      {
        key: "status",
        header: t("statusLabel"),
        sortable: true,
        render: (row: FinanceInvoice) => {
          const meta = getInvoiceStatusMeta(row.status);
          return (
            <span className="inline-flex flex-wrap items-center gap-1">
              <StatusBadge label={meta.label} tone={meta.tone} />
              <InvoiceCreditBadges invoice={row} />
            </span>
          );
        },
      },
      {
        key: "quantity",
        header: common("qtyLabel"),
        sortable: true,
        render: (row: FinanceInvoice) =>
          typeof row.item_quantity === "number" ? row.item_quantity : "-",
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
        header: t("actionLabel"),
        render: (row: FinanceInvoice) => {
          const outstanding = Number(row.outstanding ?? row.total);
          const canRecord = row.status !== "paid" && row.status !== "void" && outstanding > 0;
          return (
            <RowActionMenu
              label={common("rowActionsLabel")}
              actions={[
                ...(row.status === "issued" || row.status === "paid"
                  ? [
                      {
                        key: "pdf",
                        icon: <FileText aria-hidden />,
                        label: common("invoicePdfLabel"),
                        onSelect: () => handleInvoicePdf(row.id),
                      },
                    ]
                  : []),
                ...(canRecord
                  ? [
                      {
                        key: "record",
                        icon: <Wallet aria-hidden />,
                        label: t("recordPaymentButton"),
                        onSelect: () =>
                          router.push(`/${locale}/dashboard/ltf-finance/payments/${row.id}/record`),
                      },
                    ]
                  : []),
              ]}
            />
          );
        },
      },
    ],
    [common, getInvoiceStatusMeta, handleInvoicePdf, locale, router, t]
  );

  return (
    <LtfFinanceLayout title={t("invoicesTitle")} subtitle={t("invoicesSubtitle")} hintSubtitle>
      <ActionNotices
        error={errorMessage || actionError}
        onDismiss={() => {
          setErrorMessage(null);
          setActionError(null);
        }}
      />
      {overdueIssue ? (
        <PageNotice tone="info">
          <span className="flex items-start justify-between gap-3">
            <span>{t("issuedInvoicesOverdueFilterMessage")}</span>
            <button
              type="button"
              className="inline-flex size-8 shrink-0 items-center justify-center rounded-[var(--radius-form)]"
              aria-label={common("modalClose")}
              onClick={() => router.replace(`/${locale}/dashboard/ltf-finance/invoices`)}
            >
              <X className="h-4 w-4" />
            </button>
          </span>
        </PageNotice>
      ) : null}

      <section className="grid gap-4 md:grid-cols-3">
        <SummaryCard
          title={t("outstandingAmountLabel")}
          value={`${outstandingAmount} ${outstandingCurrency}`}
        />
        <SummaryCard title={t("invoicesIssuedCountLabel")} value={String(invoiceFacetCounts.issued)} />
        <SummaryCard title={t("invoicesPaidCountLabel")} value={String(invoiceFacetCounts.paid)} />
      </section>

      <div className="flex flex-col gap-3">
        <ListToolbarPanel
          search={
            <Input
              className="w-full max-w-xs"
              placeholder={t("searchInvoicesPlaceholder")}
              aria-label={t("searchInvoicesPlaceholder")}
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
            />
          }
          pageSize={
            <PageSizeSelect
              value={pageSize}
              onChange={setPageSize}
              ariaLabel={common("rowsPerPageLabel")}
              allLabel={common("rowsPerPageAll")}
            />
          }
          filters={
            <FinanceListFilters
              statusActive={overdueIssue || statusFilter !== "all"}
              onResetStatus={() => {
                setStatusFilter("all");
                if (overdueIssue) {
                  router.replace(`/${locale}/dashboard/ltf-finance/invoices`);
                }
              }}
              creditActive={creditFilter !== "all"}
              onResetCredit={() => setCreditFilter("all")}
              credit={
                <FilterPills
                  ariaLabel={t("invoicesCreditFilterAriaLabel")}
                  layout="wrap"
                  value={creditFilter}
                  onChange={setCreditFilter}
                  options={[
                    { value: "all", title: t("filterAllTitle"), count: creditFacetCounts.all },
                    {
                      value: "with_credit_note",
                      title: t("invoicesWithCreditNoteFilter"),
                      count: creditFacetCounts.with_credit_note,
                    },
                    {
                      value: "refund_due",
                      title: t("invoicesRefundDueFilter"),
                      count: creditFacetCounts.refund_due,
                    },
                  ]}
                />
              }
              status={
            <FilterPills
              ariaLabel={t("invoicesStatusFilterAriaLabel")}
              layout="wrap"
              value={overdueIssue ? "issued" : statusFilter}
              onChange={setStatusFilter}
              disabled={overdueIssue}
              options={[
                { value: "all", title: t("filterAllTitle"), count: invoiceFacetCounts.all },
                { value: "draft", title: common("statusDraft"), count: invoiceFacetCounts.draft },
                { value: "issued", title: common("statusIssued"), count: invoiceFacetCounts.issued },
                { value: "paid", title: common("statusPaid"), count: invoiceFacetCounts.paid },
                { value: "void", title: common("statusVoid"), count: invoiceFacetCounts.void },
              ]}
            />
              }
            />
          }
        />
        <ListActionsRow
          pagination={
            <ListPagination
              currentPage={currentPage}
              totalPages={totalPages}
              onPrevious={() => setCurrentPage((prev) => Math.max(1, prev - 1))}
              onNext={() => setCurrentPage((prev) => Math.min(totalPages, prev + 1))}
              pageLabel={t("pageLabel", { current: currentPage, total: totalPages })}
              previousLabel={t("previousPage")}
              nextLabel={t("nextPage")}
            />
          }
        />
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
          onRowClick={(invoice) =>
            router.push(`/${locale}/dashboard/ltf-finance/invoices/${invoice.id}`)
          }
        />
      )}
    </LtfFinanceLayout>
  );
}
