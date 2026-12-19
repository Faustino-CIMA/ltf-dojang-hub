"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useLocale, useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { formatDisplayDate } from "@/lib/date-display";
import { listBillingReminders, updateBillingReminder, type BillingReminder } from "@/lib/clubmgmt-api";

export function FeePendingSection({ clubId }: { clubId: number }) {
  const t = useTranslations("ClubAdmin");
  const locale = useLocale();
  const [rows, setRows] = useState<BillingReminder[]>([]);
  const [dates, setDates] = useState<Record<number, string>>({});

  const load = useCallback(() => {
    listBillingReminders(clubId)
      .then((items) => {
        setRows(items);
        setDates(Object.fromEntries(items.map((item) => [item.id, item.due_on])));
      })
      .catch(() => setRows([]));
  }, [clubId]);

  useEffect(() => {
    load();
  }, [load]);

  if (rows.length === 0) {
    return null;
  }

  return (
    <section className="space-y-2 rounded-[var(--radius-card)] border border-border bg-card p-3">
      <h2 className="text-section text-foreground">{t("feePendingTitle")}</h2>
      <ul className="space-y-2">
        {rows.map((row) => (
          <li key={row.id} className="flex flex-wrap items-end gap-2 text-sm text-foreground">
            <div className="min-w-[10rem] flex-1">
              <p className="font-medium">{row.name}</p>
              <p className="text-muted">{t("feePendingDate", { date: formatDisplayDate(row.due_on) })}</p>
            </div>
            <label className="space-y-1">
              <span className="text-xs text-muted">{t("documentsReminderDate")}</span>
              <Input
                type="date"
                value={dates[row.id] ?? row.due_on}
                onChange={(event) => setDates((current) => ({ ...current, [row.id]: event.target.value }))}
              />
            </label>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => {
                void updateBillingReminder(clubId, row.id, { due_on: dates[row.id] ?? row.due_on }).then(load);
              }}
            >
              {t("feePendingReschedule")}
            </Button>
            <Button type="button" variant="outline" size="sm" asChild>
              <Link href={`/${locale}/dashboard/club/billing`}>{t("feePendingAssign")}</Link>
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => {
                void updateBillingReminder(clubId, row.id, { dismiss: true }).then(load);
              }}
            >
              {t("feePendingDismiss")}
            </Button>
          </li>
        ))}
      </ul>
    </section>
  );
}
