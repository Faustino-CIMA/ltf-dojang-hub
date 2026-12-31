"use client";

import { useLocale, useTranslations } from "next-intl";

import { CreditNotesScreen } from "@/components/finance/credit-notes-screen";
import { LtfFinanceLayout } from "@/components/ltf-finance/ltf-finance-layout";

export default function LtfFinanceCreditNotesPage() {
  const t = useTranslations("LtfFinance");
  const locale = useLocale();
  return (
    <LtfFinanceLayout title={t("creditNotesTitle")} subtitle={t("creditNotesListSubtitle")}>
      <CreditNotesScreen
        desk="finance"
        invoiceHref={(invoiceId) => `/${locale}/dashboard/ltf-finance/invoices/${invoiceId}`}
        requestHref={(requestId) => `/${locale}/dashboard/ltf-finance/license-cancellations/${requestId}`}
      />
    </LtfFinanceLayout>
  );
}
