import { redirect } from "next/navigation";

import LtfFinanceLicenseSettingsPage from "./settings-screen";

type PageProps = {
  params: Promise<{ locale: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
};

export default async function LtfFinanceSettingsPage({ params, searchParams }: PageProps) {
  const { locale } = await params;
  const query = await searchParams;
  const tab = query.tab;
  const tabValue = Array.isArray(tab) ? tab[0] : tab;
  if (tabValue === "billing") {
    redirect(`/${locale}/dashboard/ltf-finance/club-billing`);
  }
  return <LtfFinanceLicenseSettingsPage />;
}
