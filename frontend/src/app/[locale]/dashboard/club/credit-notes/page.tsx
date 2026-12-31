"use client";

import { useLocale, useTranslations } from "next-intl";

import { ClubAdminLayout } from "@/components/club-admin/club-admin-layout";
import { ClubFinanceTabs } from "@/components/club-admin/club-finance-tabs";
import { CreditNotesScreen } from "@/components/finance/credit-notes-screen";

export default function ClubCreditNotesPage() {
  const t = useTranslations("LtfFinance");
  const club = useTranslations("ClubAdmin");
  const locale = useLocale();
  return (
    <ClubAdminLayout title={t("creditNotesTitle")} subtitle={club("creditNotesClubSubtitle")} hintSubtitle>
      <div className="space-y-3">
        <ClubFinanceTabs />
        <CreditNotesScreen
          desk="club"
          invoiceHref={(invoiceId) => `/${locale}/dashboard/club/invoices/${invoiceId}`}
        />
      </div>
    </ClubAdminLayout>
  );
}
