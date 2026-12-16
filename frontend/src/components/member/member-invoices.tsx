"use client";

import { useEffect, useState } from "react";
import { FileText } from "lucide-react";
import { useTranslations } from "next-intl";

import { EntityTable } from "@/components/club-admin/entity-table";
import { EmptyState } from "@/components/club-admin/empty-state";
import { FormPanel } from "@/components/ui/list-page-chrome";
import { RowActionMenu } from "@/components/ui/row-action-menu";
import { StatusBadge } from "@/components/ui/status-badge";
import { formatDisplayDate } from "@/lib/date-display";
import { apiRequest } from "@/lib/api";
import { downloadInvoicePdf } from "@/lib/invoice-pdf";

type OwnInvoice = {
  id: number;
  invoice_number: string;
  status: string;
  total: string;
  currency: string;
  issued_at: string | null;
  paid_at: string | null;
  club_name: string;
};

export function MemberInvoices() {
  const t = useTranslations("Member");
  const common = useTranslations("Common");
  const [rows, setRows] = useState<OwnInvoice[] | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    apiRequest<OwnInvoice[]>("/api/my-invoices/")
      .then((data) => {
        if (!cancelled) setRows(data);
      })
      .catch((error: unknown) => {
        if (!cancelled) setErrorMessage(error instanceof Error ? error.message : t("myInvoicesEmpty"));
      });
    return () => {
      cancelled = true;
    };
  }, [t]);

  return (
    <FormPanel>
      <h2 className="text-section text-foreground">{t("myInvoicesTitle")}</h2>
      {errorMessage ? <p className="mt-2 text-sm text-destructive">{errorMessage}</p> : null}
      {rows === null ? null : rows.length === 0 ? (
        <div className="mt-3">
          <EmptyState title={t("myInvoicesEmpty")} description="" />
        </div>
      ) : (
        <div className="mt-3">
          <EntityTable
            columns={[
              { key: "invoice_number", header: t("myInvoicesNumber") },
              { key: "club_name", header: t("myInvoicesClub") },
              {
                key: "status",
                header: t("myInvoicesStatus"),
                render: (row: OwnInvoice) => (
                  <StatusBadge
                    label={row.status === "paid" ? common("statusPaid") : common("statusIssued")}
                    tone={row.status === "paid" ? "success" : "warning"}
                  />
                ),
              },
              {
                key: "total",
                header: t("myInvoicesTotal"),
                render: (row: OwnInvoice) => `${row.total} ${row.currency}`,
              },
              {
                key: "issued_at",
                header: t("myInvoicesIssued"),
                render: (row: OwnInvoice) => formatDisplayDate(row.issued_at),
              },
              {
                key: "actions",
                header: common("rowActionsLabel"),
                render: (row: OwnInvoice) => (
                  <RowActionMenu
                    label={common("rowActionsLabel")}
                    actions={[
                      {
                        key: "pdf",
                        icon: <FileText aria-hidden />,
                        label: common("invoicePdfLabel"),
                        onSelect: () => void downloadInvoicePdf(row.id),
                      },
                    ]}
                  />
                ),
              },
            ]}
            rows={rows}
          />
        </div>
      )}
    </FormPanel>
  );
}
