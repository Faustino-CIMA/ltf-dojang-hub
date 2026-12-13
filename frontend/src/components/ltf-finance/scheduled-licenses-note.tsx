"use client";

import { useTranslations } from "next-intl";

import { AttentionRow } from "@/components/club-admin/action-queue";

export function ScheduledLicensesNote({
  years,
  href,
}: {
  years: Array<{ year: number; count: number }>;
  href: string;
}) {
  const t = useTranslations("LtfFinance");
  const shown = years.filter((row) => row.count > 0);
  if (shown.length === 0) {
    return null;
  }
  return (
    <AttentionRow
      label={shown.map((row) => t("scheduledLicensesLine", { year: row.year, count: row.count })).join(" ")}
      href={href}
      actionLabel={t("scheduledLicensesLink")}
      severity="info"
    />
  );
}
