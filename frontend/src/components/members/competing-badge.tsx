import { Trophy } from "lucide-react";

export function CompetingBadge({ label, iconOnly = false }: { label: string; iconOnly?: boolean }) {
  if (iconOnly) {
    return (
      <span className="inline-flex items-center text-link" title={label} data-competing="true">
        <Trophy className="h-3.5 w-3.5" aria-hidden="true" />
        <span className="sr-only">{label}</span>
      </span>
    );
  }
  return (
    <span
      className="badge-info inline-flex h-5 items-center gap-1 rounded-[var(--radius-chip)] border px-1.5 text-xs font-medium"
      data-competing="true"
    >
      <Trophy className="h-3.5 w-3.5" aria-hidden="true" />
      {label}
    </span>
  );
}
