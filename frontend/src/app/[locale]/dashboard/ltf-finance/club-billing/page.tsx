"use client";

import { useTranslations } from "next-intl";

import { ClubBillingScreen } from "@/components/ltf-finance/club-billing-screen";
import { LtfFinanceLayout } from "@/components/ltf-finance/ltf-finance-layout";

export default function ClubBillingPage() {
  const t = useTranslations("LtfFinance");
  return (
    <LtfFinanceLayout title={t("navBillClubs")} subtitle={t("billClubsSubtitle")}>
      <ClubBillingScreen />
    </LtfFinanceLayout>
  );
}
