"use client";

import { useEffect, useState } from "react";
import { Banknote, CalendarClock, FileText, Gift, ShieldAlert, Undo2, Wallet, XCircle } from "lucide-react";
import Link from "next/link";
import { useLocale, useTranslations } from "next-intl";

import { EntityTable } from "@/components/club-admin/entity-table";
import { EmptyState } from "@/components/club-admin/empty-state";
import { SummaryCard } from "@/components/club-admin/summary-card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ActionNotices, AppTextarea, FormPanel } from "@/components/ui/list-page-chrome";
import { RowActionMenu } from "@/components/ui/row-action-menu";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { SidePanel } from "@/components/ui/side-panel";
import { StatusBadge } from "@/components/ui/status-badge";
import { getClubs, type Club } from "@/lib/club-admin-api";
import { formatDisplayDate } from "@/lib/date-display";
import { downloadInvoicePdf } from "@/lib/invoice-pdf";
import {
  cancelOrRefundModuleInvoice,
  getModuleMonitor,
  grantModule,
  markModuleInvoicePaid,
  type ModuleMonitorPayload,
  type ModuleMonitorRow,
  type ModuleMonitorStatus,
} from "@/lib/ltf-finance-api";

const GRANT_MODULES = ["club_management", "competition", "event_calendar"] as const;

type StatusFilter = "all" | ModuleMonitorStatus;

type Tool =
  | { kind: "paid"; invoiceId: number; number: string }
  | { kind: "cancel"; invoiceId: number; number: string }
  | { kind: "refund"; invoiceId: number; number: string }
  | { kind: "grant"; clubId: string; moduleId: string };

const STATUS_TONE: Record<ModuleMonitorStatus, "success" | "warning" | "neutral" | "info"> = {
  active: "success",
  renewal_window: "warning",
  grace: "warning",
  readonly: "neutral",
  unpaid: "info",
  switched_off: "warning",
};

function moduleName(t: (key: string) => string, moduleId: string) {
  if (moduleId === "club_management") return t("modulesNameClubManagement");
  if (moduleId === "competition") return t("modulesNameCompetition");
  if (moduleId === "event_calendar") return t("modulesNameCalendar");
  return moduleId;
}

export function ModuleMonitorScreen() {
  const t = useTranslations("LtfFinance");
  const common = useTranslations("Common");
  const locale = useLocale();
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState<StatusFilter>("all");
  const [payload, setPayload] = useState<ModuleMonitorPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [clubs, setClubs] = useState<Array<Pick<Club, "id" | "name">>>([]);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [tool, setTool] = useState<Tool | null>(null);
  const [reason, setReason] = useState("");
  const [months, setMonths] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let cancelled = false;
    getModuleMonitor({ status: status === "all" ? "" : status, q: query.trim() })
      .then((data) => {
        if (!cancelled) setPayload(data);
      })
      .catch(() => {
        if (!cancelled) setErrorMessage(t("modulesLoadError"));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [query, status, t]);

  useEffect(() => {
    let cancelled = false;
    getClubs()
      .then((rows) => {
        if (!cancelled) setClubs(rows.map((club) => ({ id: club.id, name: club.name })));
      })
      .catch(() => {
        if (!cancelled) setClubs([]);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  function openTool(next: Tool) {
    setTool(next);
    setReason("");
    setMonths("");
    setErrorMessage(null);
  }

  async function reload() {
    const data = await getModuleMonitor({ status: status === "all" ? "" : status, q: query.trim() });
    setPayload(data);
  }

  async function confirm() {
    if (!tool || !reason.trim() || busy) return;
    setBusy(true);
    setErrorMessage(null);
    try {
      if (tool.kind === "paid") {
        await markModuleInvoicePaid(tool.invoiceId, reason.trim());
      } else if (tool.kind === "cancel" || tool.kind === "refund") {
        await cancelOrRefundModuleInvoice(tool.invoiceId, reason.trim());
      } else {
        const clubId = Number(tool.clubId);
        const span = months.trim() ? Number(months) : null;
        if (!clubId || !tool.moduleId) return;
        await grantModule({
          clubId,
          moduleId: tool.moduleId,
          months: span && span > 0 ? span : null,
          reason: reason.trim(),
        });
      }
      setSuccessMessage(t("modulesSaved"));
      setTool(null);
      await reload();
    } catch {
      setErrorMessage(t("modulesActionError"));
    } finally {
      setBusy(false);
    }
  }

  const counts = payload?.counts;
  const rows = (payload?.rows ?? []).map((row) => ({ ...row, id: row.purchase_id }));
  const ready = reason.trim().length > 0 && (tool?.kind !== "grant" || Boolean(tool.clubId && tool.moduleId));
  const clubOptions = clubs.length
    ? clubs
    : rows.map((row) => ({ id: row.club_id, name: row.club_name })).filter(
        (club, index, list) => list.findIndex((item) => item.id === club.id) === index,
      );

  return (
    <>
      <ActionNotices
        error={errorMessage}
        success={successMessage}
        onDismiss={() => {
          setErrorMessage(null);
          setSuccessMessage(null);
        }}
      />
      <div className="space-y-3">
        <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
          <SummaryCard title={t("modulesCountActive")} value={String(counts?.active ?? 0)} icon={Wallet} tone="success" />
          <SummaryCard title={t("modulesCountRenewing")} value={String(counts?.renewing ?? 0)} icon={CalendarClock} tone="warning" />
          <SummaryCard title={t("modulesCountGrace")} value={String(counts?.grace ?? 0)} icon={CalendarClock} tone="warning" />
          <SummaryCard title={t("modulesCountReadonly")} value={String(counts?.readonly ?? 0)} icon={ShieldAlert} />
          <SummaryCard title={t("modulesCountSwitchedOff")} value={String(counts?.switched_off ?? 0)} icon={ShieldAlert} tone="warning" />
          <SummaryCard title={t("modulesCountUnpaid")} value={String(counts?.unpaid ?? 0)} icon={Banknote} tone="accent" />
        </section>

        <FormPanel>
          <div className="flex flex-wrap items-end gap-3">
            <div className="min-w-[12rem] flex-1 space-y-2">
              <Label htmlFor="module-monitor-search">{t("modulesSearchLabel")}</Label>
              <Input
                id="module-monitor-search"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
              />
            </div>
            <div className="min-w-[12rem] space-y-2">
              <Label htmlFor="module-monitor-status">{t("modulesStatusFilterLabel")}</Label>
              <Select value={status} onValueChange={(value) => setStatus(value as StatusFilter)}>
                <SelectTrigger id="module-monitor-status" aria-label={t("modulesStatusFilterLabel")}>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">{t("modulesStatusAll")}</SelectItem>
                  <SelectItem value="active">{t("modulesStatusActive")}</SelectItem>
                  <SelectItem value="renewal_window">{t("modulesStatusRenewal")}</SelectItem>
                  <SelectItem value="grace">{t("modulesStatusGrace")}</SelectItem>
                  <SelectItem value="readonly">{t("modulesStatusReadonly")}</SelectItem>
                  <SelectItem value="switched_off">{t("modulesStatusSwitchedOff")}</SelectItem>
                  <SelectItem value="unpaid">{t("modulesStatusUnpaid")}</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <Button
              type="button"
              variant="outline"
              onClick={() =>
                openTool({
                  kind: "grant",
                  clubId: clubOptions[0] ? String(clubOptions[0].id) : "",
                  moduleId: GRANT_MODULES[0],
                })
              }
            >
              {t("modulesFreeGrant")}
            </Button>
            <Button variant="outline" asChild>
              <Link href={`/${locale}/dashboard/ltf-finance/club-billing`}>{t("navManualInvoice")}</Link>
            </Button>
          </div>
        </FormPanel>

        {loading && !payload ? (
          <EmptyState title={t("navModules")} loading />
        ) : rows.length === 0 ? (
          <EmptyState
            title={t("modulesEmptyTitle")}
            description={counts && Object.values(counts).some((value) => value > 0) ? t("modulesEmptyFiltered") : t("modulesEmptyBody")}
          />
        ) : (
          <EntityTable
            rows={rows}
            columns={[
              { key: "club", header: t("modulesClubColumn"), render: (row: ModuleMonitorRow & { id: number }) => row.club_name },
              { key: "name", header: t("modulesNameColumn"), render: (row) => row.name },
              {
                key: "status",
                header: t("modulesStatusColumn"),
                render: (row) => (
                  <div className="space-y-1">
                    <StatusBadge label={statusLabel(t, row.status)} tone={STATUS_TONE[row.status]} />
                    {row.status === "switched_off" && row.switched_off_reason ? (
                      <p className="text-xs text-muted">{row.switched_off_reason}</p>
                    ) : null}
                  </div>
                ),
              },
              {
                key: "ends",
                header: t("modulesEndsColumn"),
                render: (row) => (row.ends_at ? formatDisplayDate(row.ends_at) : "—"),
              },
              {
                key: "days",
                header: t("modulesDaysColumn"),
                render: (row) => (row.days_left === null ? "—" : t("modulesDaysValue", { count: row.days_left })),
              },
              {
                key: "price",
                header: t("modulesPriceColumn"),
                render: (row) => (row.next_amount ? `${row.next_amount} ${row.currency}` : "—"),
              },
              {
                key: "invoice",
                header: t("modulesInvoiceColumn"),
                render: (row) => invoiceLabel(t, row),
              },
              {
                key: "actions",
                header: <span className="sr-only">{common("rowActionsLabel")}</span>,
                render: (row) => (
                  <RowActionMenu
                    label={common("rowActionsLabel")}
                    actions={rowActions(t, common, row, openTool)}
                  />
                ),
              },
            ]}
          />
        )}
      </div>

      <SidePanel
        open={tool !== null}
        title={tool ? panelTitle(t, tool) : ""}
        description={tool ? panelBody(t, tool) : undefined}
        closeLabel={common("modalClose")}
        onClose={() => setTool(null)}
        footer={
          <Button type="button" variant={ready ? "primary" : "outline"} disabled={busy} onClick={() => void confirm()}>
            {t("modulesConfirm")}
          </Button>
        }
      >
        <div className="space-y-3">
        {tool?.kind === "grant" ? (
          <div className="space-y-3">
            <div className="space-y-2">
              <Label htmlFor="module-grant-club">{t("modulesClubLabel")}</Label>
              <Select
                value={tool.clubId}
                onValueChange={(value) => setTool({ ...tool, clubId: value })}
              >
                <SelectTrigger id="module-grant-club" aria-label={t("modulesClubLabel")}>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {clubOptions.map((club) => (
                    <SelectItem key={club.id} value={String(club.id)}>
                      {club.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-2">
              <Label htmlFor="module-grant-module">{t("modulesModuleLabel")}</Label>
              <Select value={tool.moduleId} onValueChange={(value) => setTool({ ...tool, moduleId: value })}>
                <SelectTrigger id="module-grant-module" aria-label={t("modulesModuleLabel")}>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {GRANT_MODULES.map((moduleId) => (
                    <SelectItem key={moduleId} value={moduleId}>
                      {moduleName(t, moduleId)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-2">
              <Label htmlFor="module-grant-months">{t("modulesMonthsLabel")}</Label>
              <Input
                id="module-grant-months"
                inputMode="numeric"
                value={months}
                onChange={(event) => setMonths(event.target.value)}
              />
            </div>
          </div>
        ) : null}
        <div className="space-y-2">
          <Label htmlFor="module-tool-reason" required>
            {t("modulesReasonLabel")}
          </Label>
          <AppTextarea
            id="module-tool-reason"
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            required
          />
        </div>
        </div>
      </SidePanel>
    </>
  );
}

function statusLabel(t: (key: string, values?: Record<string, string | number>) => string, status: ModuleMonitorStatus) {
  if (status === "active") return t("modulesStatusActive");
  if (status === "renewal_window") return t("modulesStatusRenewal");
  if (status === "grace") return t("modulesStatusGrace");
  if (status === "readonly") return t("modulesStatusReadonly");
  if (status === "switched_off") return t("modulesStatusSwitchedOff");
  return t("modulesStatusUnpaid");
}

function invoiceLabel(t: (key: string, values?: Record<string, string | number>) => string, row: ModuleMonitorRow) {
  if (row.invoice_number) {
    const age = row.invoice_age_days === null ? "" : ` · ${t("modulesInvoiceAge", { count: row.invoice_age_days })}`;
    return `${row.invoice_number}${age}`;
  }
  if (row.refund_invoice_number) return row.refund_invoice_number;
  return "—";
}

function rowActions(
  t: (key: string) => string,
  common: (key: string) => string,
  row: ModuleMonitorRow,
  openTool: (tool: Tool) => void,
) {
  const actions = [];
  if (row.invoice_id && (row.invoice_status === "issued" || row.invoice_status === "paid")) {
    actions.push({
      key: "pdf",
      icon: <FileText aria-hidden />,
      label: common("invoicePdfLabel"),
      onSelect: () => void downloadInvoicePdf(row.invoice_id as number),
    });
  } else if (row.refund_invoice_id) {
    actions.push({
      key: "pdf",
      icon: <FileText aria-hidden />,
      label: common("invoicePdfLabel"),
      onSelect: () => void downloadInvoicePdf(row.refund_invoice_id as number),
    });
  }
  if (row.invoice_id && row.invoice_number) {
    actions.push({
      key: "paid",
      icon: <Banknote aria-hidden />,
      label: t("modulesMarkPaid"),
      onSelect: () => openTool({ kind: "paid", invoiceId: row.invoice_id as number, number: row.invoice_number as string }),
    });
    actions.push({
      key: "cancel",
      icon: <XCircle aria-hidden />,
      label: t("modulesCancelOrder"),
      onSelect: () => openTool({ kind: "cancel", invoiceId: row.invoice_id as number, number: row.invoice_number as string }),
    });
  }
  if (row.refund_invoice_id && row.refund_invoice_number) {
    actions.push({
      key: "refund",
      icon: <Undo2 aria-hidden />,
      label: t("modulesRecordRefund"),
      onSelect: () =>
        openTool({
          kind: "refund",
          invoiceId: row.refund_invoice_id as number,
          number: row.refund_invoice_number as string,
        }),
    });
  }
  actions.push({
    key: "grant",
    icon: <Gift aria-hidden />,
    label: t("modulesFreeGrant"),
    onSelect: () =>
      openTool({
        kind: "grant",
        clubId: String(row.club_id),
        moduleId: row.module_ids[0] || GRANT_MODULES[0],
      }),
  });
  return actions;
}

function panelTitle(t: (key: string) => string, tool: Tool) {
  if (tool.kind === "paid") return t("modulesMarkPaidTitle");
  if (tool.kind === "grant") return t("modulesGrantTitle");
  if (tool.kind === "refund") return t("modulesRefundTitle");
  return t("modulesCancelTitle");
}

function panelBody(t: (key: string, values?: Record<string, string | number>) => string, tool: Tool) {
  if (tool.kind === "paid") return t("modulesMarkPaidBody", { number: tool.number });
  if (tool.kind === "grant") return t("modulesGrantBody");
  if (tool.kind === "refund") return t("modulesRefundBody", { number: tool.number });
  return t("modulesCancelBody", { number: tool.number });
}
