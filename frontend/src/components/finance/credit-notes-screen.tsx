"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";

import { EmptyState } from "@/components/club-admin/empty-state";
import { EntityTable } from "@/components/club-admin/entity-table";
import { FinanceListFilters } from "@/components/finance/finance-list-filters";
import { Button } from "@/components/ui/button";
import { FilterPills } from "@/components/ui/filter-pills";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  ActionNotices,
  ListActionsRow,
  ListPagination,
  ListToolbarPanel,
  PageSizeSelect,
} from "@/components/ui/list-page-chrome";
import { StatusBadge } from "@/components/ui/status-badge";
import { useClubSelection } from "@/components/club-selection-provider";
import { useListPage } from "@/components/ui/use-list-page";
import { displayPageSize, readListPage } from "@/lib/list-page";
import { formatDisplayDate } from "@/lib/date-display";
import { downloadCreditNotePdf } from "@/lib/invoice-pdf";
import {
  downloadCreditNotesCsv,
  getCreditNotesPage,
  type CreditNoteListRow,
  type CreditNoteRefundStatus,
} from "@/lib/credit-notes-api";

type RefundFilter = "all" | CreditNoteRefundStatus;

export function CreditNotesScreen({
  desk,
  invoiceHref,
  requestHref,
}: {
  desk: "finance" | "club";
  invoiceHref: (invoiceId: number) => string;
  requestHref?: (requestId: number) => string;
}) {
  const t = useTranslations("LtfFinance");
  const common = useTranslations("Common");
  const searchParams = useSearchParams();
  const { selectedClubId } = useClubSelection();
  const focusedId = Number(searchParams.get("id") || "");
  const [rows, setRows] = useState<CreditNoteListRow[]>([]);
  const [searchInput, setSearchInput] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [pageSize, setPageSize] = useState("50");
  const [refundFilter, setRefundFilter] = useState<RefundFilter>("all");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [totalCount, setTotalCount] = useState(0);
  const [counts, setCounts] = useState({
    all: 0,
    no_refund_due: 0,
    refund_due: 0,
    partly_refunded: 0,
    refunded: 0,
  });
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [currentPage, setCurrentPage] = useListPage(
    [searchQuery, pageSize, refundFilter, dateFrom, dateTo, focusedId || "", selectedClubId ?? ""].join("|"),
  );

  const load = useCallback(async () => {
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const filters = {
        q: searchQuery || undefined,
        refundStatus: refundFilter === "all" ? undefined : refundFilter,
        dateFrom: dateFrom || undefined,
        dateTo: dateTo || undefined,
        id: Number.isFinite(focusedId) && focusedId > 0 ? focusedId : undefined,
        clubId: desk === "finance" ? selectedClubId ?? undefined : undefined,
      };
      const [page, allCount, noneCount, dueCount, partlyCount, refundedCount] = await Promise.all([
        readListPage(pageSize, currentPage, (pageNumber, size) =>
          getCreditNotesPage(desk, { page: pageNumber, pageSize: size, ...filters }),
        ),
        getCreditNotesPage(desk, { page: 1, pageSize: 1, ...filters, refundStatus: undefined }),
        getCreditNotesPage(desk, { page: 1, pageSize: 1, ...filters, refundStatus: "no_refund_due" }),
        getCreditNotesPage(desk, { page: 1, pageSize: 1, ...filters, refundStatus: "refund_due" }),
        getCreditNotesPage(desk, { page: 1, pageSize: 1, ...filters, refundStatus: "partly_refunded" }),
        getCreditNotesPage(desk, { page: 1, pageSize: 1, ...filters, refundStatus: "refunded" }),
      ]);
      setRows(page.results);
      setTotalCount(page.count);
      setCounts({
        all: allCount.count,
        no_refund_due: noneCount.count,
        refund_due: dueCount.count,
        partly_refunded: partlyCount.count,
        refunded: refundedCount.count,
      });
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("creditNotesLoadError"));
    } finally {
      setIsLoading(false);
    }
  }, [currentPage, dateFrom, dateTo, desk, focusedId, pageSize, refundFilter, searchQuery, selectedClubId, t]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      setSearchQuery(searchInput.trim());
    }, 250);
    return () => {
      window.clearTimeout(timeoutId);
    };
  }, [searchInput]);

  const resolvedPageSize = displayPageSize(pageSize, totalCount);
  const totalPages = Math.max(1, Math.ceil(totalCount / resolvedPageSize));

  const refundLabel = (status: CreditNoteRefundStatus) => {
    if (status === "refund_due") {
      return t("creditNoteRefundDue");
    }
    if (status === "partly_refunded") {
      return t("creditNotePartlyRefunded");
    }
    if (status === "refunded") {
      return t("creditNoteRefunded");
    }
    return t("creditNoteNoRefundDue");
  };

  return (
    <div className="space-y-3">
      <ActionNotices error={errorMessage} onDismiss={() => setErrorMessage(null)} />
      <ListToolbarPanel
        search={
          <Input
            className="w-full max-w-xs"
            placeholder={t("searchCreditNotesPlaceholder")}
            aria-label={t("searchCreditNotesPlaceholder")}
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
        trailing={
          <Button
            type="button"
            variant="outline"
            onClick={() =>
              void downloadCreditNotesCsv(desk, {
                q: searchQuery || undefined,
                refundStatus: refundFilter === "all" ? undefined : refundFilter,
                dateFrom: dateFrom || undefined,
                dateTo: dateTo || undefined,
                id: Number.isFinite(focusedId) && focusedId > 0 ? focusedId : undefined,
                clubId: desk === "finance" ? selectedClubId ?? undefined : undefined,
              }).catch(() => setErrorMessage(t("creditNotesCsvError")))
            }
          >
            {t("creditNotesExportCsv")}
          </Button>
        }
        filtersPlacement="below"
        filters={
          <div className="space-y-3">
            <FinanceListFilters
              statusActive={refundFilter !== "all"}
              onResetStatus={() => setRefundFilter("all")}
              status={
                <FilterPills
                  ariaLabel={t("creditNotesRefundFilterAriaLabel")}
                  layout="wrap"
                  value={refundFilter}
                  onChange={setRefundFilter}
                  options={[
                    { value: "all", title: t("filterAllTitle"), count: counts.all },
                    { value: "no_refund_due", title: t("creditNoteNoRefundDue"), count: counts.no_refund_due },
                    { value: "refund_due", title: t("creditNoteRefundDue"), count: counts.refund_due },
                    { value: "partly_refunded", title: t("creditNotePartlyRefunded"), count: counts.partly_refunded },
                    { value: "refunded", title: t("creditNoteRefunded"), count: counts.refunded },
                  ]}
                />
              }
            />
            <div className="flex flex-wrap gap-3">
              <div className="space-y-2">
                <Label htmlFor="credit-notes-from">{t("creditNotesDateFrom")}</Label>
                <Input
                  id="credit-notes-from"
                  type="date"
                  value={dateFrom}
                  onChange={(event) => setDateFrom(event.target.value)}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="credit-notes-to">{t("creditNotesDateTo")}</Label>
                <Input
                  id="credit-notes-to"
                  type="date"
                  value={dateTo}
                  onChange={(event) => setDateTo(event.target.value)}
                />
              </div>
            </div>
          </div>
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
      {isLoading ? (
        <EmptyState title={t("loadingTitle")} description={t("loadingSubtitle")} loading />
      ) : rows.length === 0 ? (
        <EmptyState title={t("creditNotesListEmptyTitle")} description={t("creditNotesListEmptySubtitle")} />
      ) : (
        <EntityTable
          columns={[
            { key: "credit_number", header: t("creditNoteNumberLabel") },
            {
              key: "created_at",
              header: t("issuedAtLabel"),
              render: (row: CreditNoteListRow) => formatDisplayDate(row.created_at),
            },
            { key: "club_name", header: t("clubLabel") },
            {
              key: "invoice_number",
              header: t("invoiceNumberLabel"),
              render: (row: CreditNoteListRow) => (
                <Link className="text-link underline-offset-2 hover:underline" href={invoiceHref(row.invoice_id)}>
                  {row.invoice_number}
                </Link>
              ),
            },
            { key: "members_summary", header: t("creditNotesMembersLabel") },
            {
              key: "amount",
              header: t("totalLabel"),
              render: (row: CreditNoteListRow) => `${row.amount} ${row.currency}`,
            },
            {
              key: "refund_status",
              header: t("creditNotesRefundStatusLabel"),
              render: (row: CreditNoteListRow) => (
                <StatusBadge
                  label={refundLabel(row.refund_status)}
                  tone={
                    row.refund_status === "refunded"
                      ? "success"
                      : row.refund_status === "refund_due" || row.refund_status === "partly_refunded"
                        ? "warning"
                        : "neutral"
                  }
                />
              ),
            },
            {
              key: "pdf",
              header: t("downloadCreditNote"),
              render: (row: CreditNoteListRow) =>
                row.has_pdf ? (
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => {
                      void downloadCreditNotePdf(row.invoice_id, row.id).catch((error: unknown) => {
                        const detail = error instanceof Error ? error.message : "";
                        setErrorMessage(
                          detail === "credit_note_pdf_missing" ? t("creditNotePdfMissing") : t("creditNotePdfError"),
                        );
                      });
                    }}
                  >
                    {t("downloadCreditNote")}
                  </Button>
                ) : null,
            },
            ...(requestHref
              ? [
                  {
                    key: "request",
                    header: t("cancellationDetailTitle"),
                    render: (row: CreditNoteListRow) =>
                      row.cancellation_request_id ? (
                        <Link
                          className="text-link underline-offset-2 hover:underline"
                          href={requestHref(row.cancellation_request_id)}
                        >
                          {t("creditNotesOpenRequest")}
                        </Link>
                      ) : (
                        "—"
                      ),
                  },
                ]
              : []),
          ]}
          rows={rows}
        />
      )}
    </div>
  );
}
