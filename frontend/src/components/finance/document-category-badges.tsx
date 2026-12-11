"use client";

import { useTranslations } from "next-intl";

import { StatusBadge } from "@/components/ui/status-badge";

const TONES = {
  license: "info",
  module: "neutral",
  club_fee: "warning",
  membership_fee: "info",
  license_fee: "success",
} as const;

export function DocumentCategoryBadges({ categories }: { categories?: string[] | null }) {
  const t = useTranslations("Common");
  const labels: Record<string, string> = {
    license: t("documentCategoryLicense"),
    module: t("documentCategoryModule"),
    club_fee: t("documentCategoryClubFee"),
    membership_fee: t("documentCategoryMembership"),
    license_fee: t("documentCategoryLicenseFee"),
  };
  const shown = (categories ?? []).filter((code) => labels[code]);
  if (shown.length === 0) return null;
  return (
    <span className="inline-flex flex-wrap items-center gap-1">
      {shown.map((code) => (
        <StatusBadge key={code} label={labels[code]} tone={TONES[code as keyof typeof TONES]} />
      ))}
    </span>
  );
}
