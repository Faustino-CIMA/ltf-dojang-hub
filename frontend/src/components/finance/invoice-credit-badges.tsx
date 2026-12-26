"use client";

import { useTranslations } from "next-intl";

import { StatusBadge } from "@/components/ui/status-badge";
import { FinanceInvoice } from "@/lib/ltf-finance-api";

export function InvoiceCreditBadges({ invoice }: { invoice: FinanceInvoice }) {
  const t = useTranslations("LtfFinance");
  const count = invoice.credit_note_count ?? invoice.credit_notes?.length ?? 0;
  const credited = Number(invoice.credited_total ?? "0");
  const refundDue = Number(invoice.refund_due ?? "0");
  if (count <= 0 && credited <= 0 && refundDue <= 0) {
    return null;
  }
  return (
    <span className="inline-flex flex-wrap items-center gap-1">
      {count > 0 || credited > 0 ? (
        <StatusBadge
          label={
            count > 1
              ? t("invoiceCreditNoteCountBadge", {
                  count,
                  amount: invoice.credited_total ?? "0.00",
                  currency: invoice.currency,
                })
              : t("invoiceCreditNoteAmountBadge", {
                  amount: invoice.credited_total ?? "0.00",
                  currency: invoice.currency,
                })
          }
          tone="info"
        />
      ) : null}
      {refundDue > 0 ? (
        <StatusBadge
          label={t("invoiceRefundDueBadge", {
            amount: invoice.refund_due ?? "0.00",
            currency: invoice.currency,
          })}
          tone="warning"
        />
      ) : null}
    </span>
  );
}
