"use client";

import Link from "next/link";
import { useLocale, useTranslations } from "next-intl";

import { ClubBillingScreen } from "@/components/ltf-finance/club-billing-screen";
import { LtfFinanceLayout } from "@/components/ltf-finance/ltf-finance-layout";
import { Button } from "@/components/ui/button";

export default function ClubBillingPage() {
  const t = useTranslations("LtfFinance");
  const locale = useLocale();
  return (
    <LtfFinanceLayout title={t("navManualInvoice")} subtitle={t("manualInvoiceSubtitle")}>
      <div className="mb-3">
        <Button variant="outline" asChild>
          <Link href={`/${locale}/dashboard/ltf-finance/modules`}>{t("modulesOpenMonitor")}</Link>
        </Button>
      </div>
      <ClubBillingScreen />
    </LtfFinanceLayout>
  );
}
