"use client";

import { useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import { CircleDollarSign } from "lucide-react";

import { EmptyState } from "@/components/club-admin/empty-state";
import { EntityTable } from "@/components/club-admin/entity-table";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { RowActionMenu } from "@/components/ui/row-action-menu";
import { SidePanel } from "@/components/ui/side-panel";
import { StatusBadge } from "@/components/ui/status-badge";
import { formatDisplayDate } from "@/lib/date-display";
import {
  classifyLicensePrices,
  formatLicenseMoney,
  licensePriceAmountIsValid,
  normalizeLicensePriceAmount,
  type LicensePriceState,
  type LicensePriceSummary,
} from "@/lib/license-price-rows";
import type { FinanceLicenseType, LicensePrice } from "@/lib/ltf-finance-api";
import type { TableSort } from "@/lib/table-sort";

type PriceTarget = {
  id: number;
  name: string;
  retired: boolean;
  summary: LicensePriceSummary;
};

const EMPTY = "—";

function statusTone(status: LicensePriceSummary["status"] | LicensePriceState) {
  if (status === "active") return "success" as const;
  if (status === "scheduled") return "info" as const;
  if (status === "past") return "neutral" as const;
  return "warning" as const;
}

export function LicensePricesPanel({
  licenseTypes,
  prices,
  today,
  onlyWithoutActivePrice,
  onSave,
}: {
  licenseTypes: FinanceLicenseType[];
  prices: LicensePrice[];
  today: string;
  onlyWithoutActivePrice: boolean;
  onSave: (licenseTypeId: number, draft: { amount: string; effectiveFrom: string; currency: string }) => Promise<void>;
}) {
  const t = useTranslations("LtfFinance");
  const common = useTranslations("Common");
  const [sort, setSort] = useState<TableSort | null>({ key: "name", direction: "asc" });
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [amount, setAmount] = useState("");
  const [effectiveFrom, setEffectiveFrom] = useState("");
  const [saving, setSaving] = useState(false);

  const statusLabel = (status: LicensePriceSummary["status"] | LicensePriceState) => {
    if (status === "active") return t("licensePriceStatusActive");
    if (status === "scheduled") return t("licensePriceStatusScheduled");
    if (status === "past") return t("licensePriceStatusPast");
    return t("licensePriceStatusNone");
  };

  const targets = useMemo(() => {
    const rows: PriceTarget[] = licenseTypes.map((licenseType) => ({
      id: licenseType.id,
      name: licenseType.name,
      retired: false,
      summary: classifyLicensePrices(
        prices.filter((price) => price.license_type === licenseType.id),
        today,
      ),
    }));
    const known = new Set(licenseTypes.map((licenseType) => licenseType.id));
    const retired = new Map<number, string>();
    prices.forEach((price) => {
      if (!known.has(price.license_type) && !retired.has(price.license_type)) {
        retired.set(price.license_type, price.license_type_name || String(price.license_type));
      }
    });
    retired.forEach((name, id) => {
      rows.push({
        id,
        name,
        retired: true,
        summary: classifyLicensePrices(
          prices.filter((price) => price.license_type === id),
          today,
        ),
      });
    });
    return onlyWithoutActivePrice ? rows.filter((row) => row.summary.status !== "active") : rows;
  }, [licenseTypes, onlyWithoutActivePrice, prices, today]);

  const selected = targets.find((row) => row.id === selectedId) ?? null;
  const canSave = licensePriceAmountIsValid(amount);

  const open = (row: PriceTarget) => {
    setSelectedId(row.id);
    setAmount("");
    setEffectiveFrom("");
  };

  const save = async () => {
    if (!selected || !canSave) {
      return;
    }
    setSaving(true);
    try {
      await onSave(selected.id, {
        amount: normalizeLicensePriceAmount(amount),
        effectiveFrom,
        currency: selected.summary.active?.currency ?? selected.summary.scheduled?.currency ?? "EUR",
      });
      setAmount("");
      setEffectiveFrom("");
    } catch {
      // The page shows the error. Keep the amount so it can be sent again.
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      {targets.length === 0 ? (
        <EmptyState title={t("priceHistoryEmptyTitle")} description={t("priceHistoryEmptySubtitle")} />
      ) : (
        <EntityTable
          clientSort
          sort={sort}
          onSortChange={setSort}
          rows={targets}
          onRowClick={open}
          columns={[
            {
              key: "name",
              header: t("licenseTypeNameLabel"),
              sortable: true,
              sortValue: (row) => row.name,
              render: (row) => (
                <span>
                  {row.name}
                  {row.retired ? <span className="ml-2 text-xs text-muted">{t("licenseTypeRetiredLabel")}</span> : null}
                </span>
              ),
            },
            {
              key: "current",
              header: t("licensePriceCurrent"),
              sortable: true,
              sortValue: (row) => Number(row.summary.active?.amount ?? -1),
              render: (row) =>
                row.summary.active
                  ? formatLicenseMoney(row.summary.active.amount, row.summary.active.currency)
                  : EMPTY,
            },
            {
              key: "since",
              header: t("licensePriceEffectiveSince"),
              sortable: true,
              sortValue: (row) => row.summary.active?.effective_from ?? "",
              render: (row) =>
                row.summary.active ? formatDisplayDate(row.summary.active.effective_from) : EMPTY,
            },
            {
              key: "scheduled",
              header: t("licensePriceScheduled"),
              sortable: true,
              sortValue: (row) => row.summary.scheduled?.effective_from ?? "",
              render: (row) =>
                row.summary.scheduled ? (
                  <span>
                    {formatLicenseMoney(row.summary.scheduled.amount, row.summary.scheduled.currency)}
                    <span className="mt-0.5 block text-xs text-muted">
                      {formatDisplayDate(row.summary.scheduled.effective_from)}
                    </span>
                  </span>
                ) : (
                  EMPTY
                ),
            },
            {
              key: "status",
              header: t("licensePriceStatus"),
              sortable: true,
              sortValue: (row) => row.summary.status,
              render: (row) => (
                <StatusBadge label={statusLabel(row.summary.status)} tone={statusTone(row.summary.status)} />
              ),
            },
            {
              key: "actions",
              header: <span className="sr-only">{common("rowActionsLabel")}</span>,
              render: (row) => (
                <div onClick={(event) => event.stopPropagation()}>
                  <RowActionMenu
                    label={common("rowActionsLabel")}
                    actions={[
                      {
                        key: "add",
                        icon: <CircleDollarSign aria-hidden />,
                        label: t("licensePriceAddAction"),
                        onSelect: () => open(row),
                      },
                    ]}
                  />
                </div>
              ),
            },
          ]}
        />
      )}

      <SidePanel
        open={selected !== null}
        title={selected?.name ?? t("licensePriceAddTitle")}
        closeLabel={common("modalClose")}
        onClose={() => setSelectedId(null)}
      >
        {selected ? (
          <div className="space-y-3">
            <div className="space-y-2 rounded-[var(--radius-card)] border border-border bg-secondary px-3 py-2">
              <p className="text-sm text-foreground">
                <span className="text-muted">{t("licensePriceCurrent")}: </span>
                {selected.summary.active
                  ? `${formatLicenseMoney(selected.summary.active.amount, selected.summary.active.currency)} · ${formatDisplayDate(selected.summary.active.effective_from)}`
                  : EMPTY}
              </p>
              <p className="text-sm text-foreground">
                <span className="text-muted">{t("licensePriceScheduled")}: </span>
                {selected.summary.scheduled
                  ? `${formatLicenseMoney(selected.summary.scheduled.amount, selected.summary.scheduled.currency)} · ${formatDisplayDate(selected.summary.scheduled.effective_from)}`
                  : EMPTY}
              </p>
            </div>

            <div className="space-y-2">
              <h3 className="text-sm font-medium text-foreground">{t("licensePriceAddTitle")}</h3>
              <div className="space-y-2">
                <Label htmlFor="license-price-amount">{t("priceAmountLabel")}</Label>
                <Input
                  id="license-price-amount"
                  value={amount}
                  inputMode="decimal"
                  placeholder="0.00"
                  onChange={(event) => setAmount(event.target.value)}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="license-price-from">{t("priceEffectiveFromLabel")}</Label>
                <Input
                  id="license-price-from"
                  type="date"
                  value={effectiveFrom}
                  onChange={(event) => setEffectiveFrom(event.target.value)}
                />
                <p className="text-xs text-muted">{t("priceEffectiveFromHint")}</p>
              </div>
              <Button type="button" variant={canSave ? "primary" : "outline"} disabled={!canSave || saving} onClick={() => void save()}>
                {saving ? t("priceSaving") : t("priceSaveButton")}
              </Button>
            </div>

            <div className="space-y-2">
              <h3 className="text-sm font-medium text-foreground">{t("priceHistoryTitle")}</h3>
              {selected.summary.rows.length === 0 ? (
                <p className="text-sm text-muted">{t("priceHistoryEmptySubtitle")}</p>
              ) : (
                <EntityTable
                  embedded
                  rows={selected.summary.rows}
                  columns={[
                    {
                      key: "amount",
                      header: t("priceAmountLabel"),
                      render: (row) => formatLicenseMoney(row.amount, row.currency),
                    },
                    {
                      key: "from",
                      header: t("priceEffectiveFromLabel"),
                      render: (row) => formatDisplayDate(row.effective_from),
                    },
                    {
                      key: "state",
                      header: t("licensePriceStatus"),
                      render: (row) => <StatusBadge label={statusLabel(row.state)} tone={statusTone(row.state)} />,
                    },
                  ]}
                />
              )}
            </div>
          </div>
        ) : null}
      </SidePanel>
    </>
  );
}
