"use client";

import { Switch } from "@/components/ui/switch";

export type FeatureRow = {
  id: string;
  label: string;
  hint?: string;
  checked: boolean;
};

type FeatureSwitchesProps = {
  title: string;
  hint?: string;
  rows: FeatureRow[];
  onToggle: (id: string, next: boolean) => void;
};

export function FeatureSwitches({ title, hint, rows, onToggle }: FeatureSwitchesProps) {
  if (rows.length === 0) {
    return null;
  }
  return (
    <section className="rounded-[var(--radius-panel)] border border-[var(--border)] bg-[var(--surface)] p-4">
      <h2 className="text-section text-foreground">{title}</h2>
      {hint ? <p className="mt-2 text-sm text-muted">{hint}</p> : null}
      <div className="mt-4 space-y-3">
        {rows.map((row) => (
          <div key={row.id} className="space-y-1">
            <Switch
              id={`feature-${row.id}`}
              checked={row.checked}
              label={row.label}
              onCheckedChange={(next) => onToggle(row.id, next)}
            />
            {row.hint ? <p className="pl-11 text-sm text-muted">{row.hint}</p> : null}
          </div>
        ))}
      </div>
    </section>
  );
}
