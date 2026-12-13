import Link from "next/link";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export type ActionQueueSeverity = "info" | "warning" | "critical";

export type ActionQueueItem = {
  id: string;
  label: string;
  count?: number;
  detail?: string;
  severity: ActionQueueSeverity;
  href: string;
};

type ActionQueueProps = {
  title: string;
  emptyLabel: string;
  countLabel?: (count: number) => string;
  openLabel: string;
  items: ActionQueueItem[];
  preface?: ReactNode;
  footer?: ReactNode;
};

const severityBar: Record<ActionQueueSeverity, string> = {
  info: "bg-link",
  warning: "bg-warning",
  critical: "bg-destructive",
};

const severitySurface: Record<ActionQueueSeverity, string> = {
  info: "badge-info",
  warning: "badge-warning",
  critical: "badge-danger",
};

export function AttentionRow({
  label,
  detail,
  note,
  href,
  actionLabel,
  severity,
}: {
  label: string;
  detail?: string;
  note?: string;
  href: string;
  actionLabel: string;
  severity: ActionQueueSeverity;
}) {
  return (
    <div
      className={cn(
        "flex flex-wrap items-center justify-between gap-3 overflow-hidden rounded-[var(--radius-control)] border px-3 py-3",
        severitySurface[severity],
      )}
      data-severity={severity}
    >
      <div className="flex min-w-0 items-start gap-3">
        <span className={cn("mt-0.5 h-4 w-1 shrink-0 rounded-[var(--radius-chip)]", severityBar[severity])} />
        <div className="min-w-0">
          <p className="text-sm font-medium">{label}</p>
          {detail ? <p className="text-meta">{detail}</p> : null}
          {note ? <p className="text-meta">{note}</p> : null}
        </div>
      </div>
      <Button variant="outline" size="default" asChild>
        <Link href={href}>{actionLabel}</Link>
      </Button>
    </div>
  );
}

export function OverviewRefresh({
  label,
  action,
  busyLabel,
  busy,
  onRefresh,
}: {
  label: string;
  action: string;
  busyLabel: string;
  busy: boolean;
  onRefresh: () => void;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3" data-overview-refresh="">
      <p className="text-meta">{label}</p>
      <Button variant="outline" size="default" onClick={onRefresh} disabled={busy}>
        {busy ? busyLabel : action}
      </Button>
    </div>
  );
}

export function ActionQueue({
  title,
  emptyLabel,
  countLabel,
  openLabel,
  items,
  preface,
  footer,
}: ActionQueueProps) {
  return (
    <section className="app-panel space-y-3 p-3">
      <h2 className="text-section text-foreground">{title}</h2>
      {preface}
      {items.length === 0 && !preface ? (
        <p className="text-sm text-muted">{emptyLabel}</p>
      ) : (
        <div className="space-y-2">
          {items.map((item) => (
            <AttentionRow
              key={item.id}
              label={item.label}
              detail={item.detail ?? (countLabel && typeof item.count === "number" ? countLabel(item.count) : undefined)}
              href={item.href}
              actionLabel={openLabel}
              severity={item.severity}
            />
          ))}
        </div>
      )}
      {footer}
    </section>
  );
}
