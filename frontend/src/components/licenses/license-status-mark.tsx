"use client";

import { useTranslations } from "next-intl";

import { InfoHint } from "@/components/ui/info-hint";
import { StatusBadge } from "@/components/ui/status-badge";
import { formatDisplayDate } from "@/lib/date-display";

type StatusTone = "success" | "warning" | "neutral" | "danger" | "info";

export function LicenseStatusMark({
  status,
  displayStatus,
  scheduledOn,
  label,
  tone,
  underInvestigation = false,
}: {
  status: string;
  displayStatus?: string | null;
  scheduledOn?: string | null;
  label: string;
  tone: StatusTone;
  underInvestigation?: boolean;
}) {
  const t = useTranslations("Common");
  const scheduled = displayStatus === "scheduled" && Boolean(scheduledOn);
  const note = scheduled ? t("licenseAutoActivates", { date: formatDisplayDate(scheduledOn) }) : "";
  const investigationNote = t("investigationNote");
  return (
    <span className="inline-flex items-center gap-1">
      <StatusBadge label={scheduled ? t("statusScheduled") : label || status} tone={scheduled ? "info" : tone} />
      {scheduled ? (
        <InfoHint size="compact" ariaLabel={note}>
          {note}
        </InfoHint>
      ) : null}
      {underInvestigation ? (
        <>
          <StatusBadge label={t("investigationBadge")} tone="warning" />
          <InfoHint size="compact" ariaLabel={investigationNote}>
            {investigationNote}
          </InfoHint>
        </>
      ) : null}
    </span>
  );
}
