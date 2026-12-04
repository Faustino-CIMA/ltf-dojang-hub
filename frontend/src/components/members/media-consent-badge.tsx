"use client";

import { Megaphone } from "lucide-react";
import { useId, useState } from "react";
import { useTranslations } from "next-intl";

export function MediaConsentBadge({
  social,
  web,
  print,
}: {
  social: boolean;
  web: boolean;
  print: boolean;
}) {
  const t = useTranslations("ClubMgmt");
  const detailId = useId();
  const [open, setOpen] = useState(false);
  const types = [
    { on: social, name: t("mediaSocial") },
    { on: web, name: t("webpage") },
    { on: print, name: t("printMedia") },
  ];
  const allowed = types.filter((item) => item.on).length;
  const missing = types.filter((item) => !item.on).map((item) => item.name);
  const summary = allowed === 3 ? t("mediaAllAllowed") : allowed === 0 ? t("mediaNoneAllowed") : missing.join(", ");
  const tone =
    allowed === 3
      ? "badge-success"
      : allowed === 0
        ? "border-[var(--border)] bg-transparent text-foreground"
        : "badge-warning";

  return (
    <span className="relative inline-flex" onClick={(event) => event.stopPropagation()}>
      <button
        type="button"
        aria-expanded={open}
        aria-controls={detailId}
        aria-label={`${t("mediaBadge")}: ${summary}`}
        className={`inline-flex max-w-56 items-start gap-1 rounded-[var(--radius-chip)] border px-1.5 py-0.5 text-left text-xs font-medium ${tone}`}
        onClick={() => setOpen((current) => !current)}
      >
        <Megaphone className="mt-0.5 size-3 shrink-0" aria-hidden />
        <span>{summary}</span>
      </button>
        <span
          id={detailId}
          className="absolute left-0 top-6 z-20 min-w-40 rounded-[var(--radius-form)] border border-border bg-card px-2 py-1 text-left text-xs font-normal text-foreground shadow-[var(--shadow-float)]"
          hidden={!open}
        >
          {summary}
        </span>
    </span>
  );
}
