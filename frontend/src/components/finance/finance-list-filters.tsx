"use client";

import type { ReactNode } from "react";
import { useTranslations } from "next-intl";

import {
  ClubLedgerFilter,
  type ClubLedgerFilterValue,
} from "@/components/club-admin/club-finance-tabs";
import { MemberFilterBar } from "@/components/members/member-filter-bar";

export function FinanceListFilters({
  statusActive,
  onResetStatus,
  status,
  ledger,
  onLedgerChange,
  creditActive,
  onResetCredit,
  credit,
}: {
  statusActive: boolean;
  onResetStatus: () => void;
  status: ReactNode;
  ledger?: ClubLedgerFilterValue;
  onLedgerChange?: (value: ClubLedgerFilterValue) => void;
  creditActive?: boolean;
  onResetCredit?: () => void;
  credit?: ReactNode;
}) {
  const common = useTranslations("Common");
  const club = useTranslations("ClubAdmin");
  const finance = useTranslations("LtfFinance");
  const ledgerActive = ledger != null && ledger !== "all";
  return (
    <MemberFilterBar
      resetLabel={common("resetFilters")}
      onReset={() => {
        onResetStatus();
        onLedgerChange?.("all");
        onResetCredit?.();
      }}
      groups={[
        {
          id: "status",
          label: common("filterGroupStatus"),
          count: statusActive ? 1 : 0,
          pressedLabel: common("filterGroupCountLabel", {
            label: common("filterGroupStatus"),
            count: statusActive ? 1 : 0,
          }),
          children: status,
        },
        ...(credit
          ? [
              {
                id: "credit",
                label: finance("filterGroupCredit"),
                count: creditActive ? 1 : 0,
                pressedLabel: common("filterGroupCountLabel", {
                  label: finance("filterGroupCredit"),
                  count: creditActive ? 1 : 0,
                }),
                children: credit,
              },
            ]
          : []),
        ...(ledger != null && onLedgerChange
          ? [
              {
                id: "ledger",
                label: club("financeLedgerLabel"),
                count: ledgerActive ? 1 : 0,
                pressedLabel: common("filterGroupCountLabel", {
                  label: club("financeLedgerLabel"),
                  count: ledgerActive ? 1 : 0,
                }),
                guide: "invoice.accounting",
                children: <ClubLedgerFilter value={ledger} onChange={onLedgerChange} />,
              },
            ]
          : []),
      ]}
    />
  );
}
