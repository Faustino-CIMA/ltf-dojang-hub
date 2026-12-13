"use client";

import Link from "next/link";
import { useTranslations } from "next-intl";

import { PageNotice } from "@/components/ui/list-page-chrome";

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
    <PageNotice tone="info">
      {shown.map((row) => t("scheduledLicensesLine", { year: row.year, count: row.count })).join(" ")}{" "}
      <Link
        href={href}
        className="ml-2 inline-flex h-[var(--control-height)] min-h-[var(--control-height)] items-center justify-center rounded-[var(--radius-chip)] border border-current px-4 text-xs font-semibold"
      >
        {t("scheduledLicensesLink")}
      </Link>
    </PageNotice>
  );
}
