"use client";

import { HeartPulse } from "lucide-react";
import { useTranslations } from "next-intl";

import { formatDisplayDate } from "@/lib/date-display";

export type MedicoColour = "outline" | "green" | "amber" | "red";

const TONE: Record<MedicoColour, string> = {
  outline: "border-border bg-card text-muted",
  green: "badge-success",
  amber: "badge-warning",
  red: "badge-danger",
};

const ICON: Record<MedicoColour, string> = {
  outline: "text-muted",
  green: "text-success",
  amber: "text-warning",
  red: "text-destructive",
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
  const label = medicoAccessibleLabel(t, examinedOn, reexamYear);

  if (compact) {
    return (
      <span className={`inline-flex items-center ${ICON[colour]}`} title={label} aria-label={label} data-medico={colour}>
        <HeartPulse className="size-[13px]" aria-hidden />
      </span>
    );
  }

  return (
    <span
      className={`inline-flex h-5 items-center gap-1 rounded-[var(--radius-chip)] border px-1.5 text-xs font-medium ${TONE[colour]}`}
      title={label}
      aria-label={label}
      data-medico={colour}
    >
      <HeartPulse className="size-[13px] shrink-0" aria-hidden />
      {t("medicoBadge")}
    </span>
  );
}
