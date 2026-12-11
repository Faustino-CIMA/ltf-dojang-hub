"use client";

import { HeartPulse } from "lucide-react";
import { useTranslations } from "next-intl";

import { formatDisplayDate } from "@/lib/date-display";

export type MedicoColour = "outline" | "green" | "amber" | "red";

const PALETTE: Record<MedicoColour, { background: string; border: string; color: string }> = {
  outline: { background: "#ffffff", border: "#cbd5e1", color: "#64748b" },
  green: { background: "#ecfdf5", border: "#a7f3d0", color: "#047857" },
  amber: { background: "#fffbeb", border: "#fde68a", color: "#b45309" },
  red: { background: "#fef2f2", border: "#fecaca", color: "#b91c1c" },
};

export function medicoAccessibleLabel(
  t: (key: string, values?: Record<string, string | number>) => string,
  examinedOn?: string | null,
  reexamYear?: number | null,
) {
  const parts = [t("medicoBadge")];
  if (examinedOn) {
    parts.push(t("medicoBadgeExam", { date: formatDisplayDate(examinedOn) }));
  }
  if (reexamYear) {
    parts.push(t("medicoBadgeYear", { year: reexamYear }));
  }
  return parts.join(" ");
}

export function MedicoBadge({
  colour,
  examinedOn,
  reexamYear,
  compact = false,
}: {
  colour: MedicoColour;
  examinedOn?: string | null;
  reexamYear?: number | null;
  compact?: boolean;
}) {
  const t = useTranslations("Common");
  const paint = PALETTE[colour];
  const label = medicoAccessibleLabel(t, examinedOn, reexamYear);
  const style = { background: paint.background, borderColor: paint.border, color: paint.color };

  if (compact) {
    return (
      <span className="inline-flex items-center" style={{ color: paint.color }} title={label} aria-label={label} data-medico={colour}>
        <HeartPulse className="size-[13px]" aria-hidden />
      </span>
    );
  }

  return (
    <span
      className="inline-flex h-5 items-center gap-1 rounded-[var(--radius-chip)] border px-1.5 text-xs font-medium"
      style={style}
      title={label}
      aria-label={label}
      data-medico={colour}
    >
      <HeartPulse className="size-[13px] shrink-0" aria-hidden />
      {t("medicoBadge")}
    </span>
  );
}
