"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";

import { EntityTable } from "@/components/club-admin/entity-table";
import { ModulePriceText } from "@/components/finance/module-price-text";
import { StatusBadge } from "@/components/ui/status-badge";
import { formatDisplayDate } from "@/lib/date-display";
import type { ClubModuleFeeQuote } from "@/lib/ltf-finance-api";
import { visibleMaximumAmount, visibleMinimumAmount } from "@/lib/module-fee-display";
import type { TableSort } from "@/lib/table-sort";

function euro(amount: string | null | undefined): string {
  if (!amount) return "";
  return `€${amount}`;
}

export function ClubModulePrices({ quote }: { quote: ClubModuleFeeQuote }) {
  const t = useTranslations("ClubAdmin");
  const finance = useTranslations("LtfFinance");
  const [sort, setSort] = useState<TableSort | null>({ key: "module", direction: "asc" });

  const moduleName = (moduleId: string) => {
    if (moduleId === "club_management") return t("moduleClubManagement");
    if (moduleId === "competition") return t("moduleCompetition");
    if (moduleId === "event_calendar") return t("moduleEventCalendar");
    return moduleId;
  };

  const pricingLabel = (pricing: string | null) => {
    if (pricing === "per_active_member") return t("modulePricesPricingPerMember");
    if (pricing === "flat") return t("modulePricesPricingFlat");
    return t("modulePricesNoPrice");
  };

  return (
    <section className="app-panel p-3">
      <h2 className="text-lg font-semibold text-foreground">{t("modulePricesTitle")}</h2>
      <p className="mt-2 text-sm text-muted">{t("modulePricesSubtitle")}</p>
      <p className="mt-2 text-sm text-muted">{t("modulePricesEstimateHint")}</p>
      <div className="mt-3">
        <EntityTable
          clientSort
          sort={sort}
          onSortChange={setSort}
          rows={quote.modules.map((row) => ({ ...row, id: row.module_id }))}
          columns={[
            {
              key: "module",
              header: t("modulePricesColumnModule"),
              sortable: true,
              sortValue: (row) => moduleName(row.module_id),
              render: (row) => moduleName(row.module_id),
            },
            {
              key: "status",
              header: t("modulePricesColumnStatus"),
              sortable: true,
              sortValue: (row) => (row.enabled ? 1 : 0),
              render: (row) => (
                <div className="space-y-1">
                  <StatusBadge
                    label={row.switched_off ? t("moduleSwitchedOff") : row.enabled ? t("modulePricesOn") : t("modulePricesOff")}
                    tone={row.switched_off ? "warning" : row.enabled ? "success" : "neutral"}
                  />
                  {row.switched_off && row.switched_off_reason ? (
                    <p className="text-sm text-muted">
                      {t("moduleSwitchedOffReason", {
                        reason: row.switched_off_reason,
                        date: row.switched_off_at ? formatDisplayDate(row.switched_off_at) : "",
                      })}
                    </p>
                  ) : null}
                </div>
              ),
            },
            {
              key: "pricing",
              header: t("modulePricesColumnPricing"),
              sortable: true,
              sortValue: (row) => row.pricing_type ?? "",
              render: (row) => pricingLabel(row.pricing_type),
            },
            {
              key: "price",
              header: t("modulePricesColumnPrice"),
              sortable: true,
              sortValue: (row) => Number(row.amount ?? 0),
              render: (row) =>
                row.amount ? (
                  <ModulePriceText amount={row.amount} currency={row.currency} pricingType={row.pricing_type} />
                ) : (
                  t("modulePricesNoPrice")
                ),
            },
            {
              key: "minimum",
              header: t("modulePricesColumnMinimum"),
              sortable: true,
              sortValue: (row) => Number(row.minimum_amount ?? 0),
              render: (row) =>
                visibleMinimumAmount(row.pricing_type, row.amount, row.minimum_amount) ?? "—",
            },
            {
              key: "maximum",
              header: finance("moduleFeeMaximumLabel"),
              sortable: true,
              sortValue: (row) => Number(row.maximum_amount ?? 0),
              render: (row) => {
                const maximum = visibleMaximumAmount(row.pricing_type, row.amount, row.maximum_amount);
                return maximum
                  ? finance("moduleFeeMaximumShown", { amount: maximum, currency: row.currency })
                  : "—";
              },
            },
            {
              key: "estimate",
              header: t("modulePricesColumnEstimate"),
              sortable: true,
              sortValue: (row) => Number(row.estimated_amount ?? 0),
              render: (row) => {
                if (!row.has_price || !row.estimated_amount) {
                  return t("modulePricesNoPrice");
                }
                if (row.pricing_type === "per_active_member") {
                  const calculation = t("modulePricesCalculation", {
                    count: String(row.active_member_count),
                    price: euro(row.amount),
                    calculated: euro(row.calculated_amount),
                  });
                  const parts = [calculation];
                  if (row.minimum_applied) {
                    parts.push(t("modulePricesMinimumLine", {
                      minimum: euro(row.minimum_amount),
                      estimate: euro(row.estimated_amount),
                    }));
                  }
                  if (row.maximum_applied && row.maximum_amount) {
                    parts.push(finance("moduleFeeMaximumShown", {
                      amount: row.maximum_amount,
                      currency: row.currency,
                    }));
                  }
                  return parts.join(" ");
                }
                return t("modulePricesFlat", { amount: euro(row.estimated_amount) });
              },
            },
          ]}
        />
      </div>
    </section>
  );
}
