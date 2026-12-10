"use client";

import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";

import { ClubAdminLayout } from "@/components/club-admin/club-admin-layout";
import { EmptyState } from "@/components/club-admin/empty-state";
import { useClubSelection } from "@/components/club-selection-provider";
import { useDeskAccess } from "@/components/desk-access";
import { ActionNotices } from "@/components/ui/list-page-chrome";
import { Button } from "@/components/ui/button";
import { apiRequest } from "@/lib/api";
import { formatDisplayDate } from "@/lib/date-display";
import { formatFullName } from "@/lib/person-name";

type Colour = "outline" | "green" | "amber" | "red";

type Row = {
  id: number;
  last_name: string;
  first_name: string;
  colour: Colour;
  reminded_on: string | null;
  selected: boolean;
};

const COLOUR_CLASS: Record<Colour, string> = {
  outline: "border-[var(--border)] bg-transparent",
  green: "badge-success",
  amber: "badge-warning",
  red: "badge-danger",
};

export default function MedicoRemindersPage() {
  const t = useTranslations("Common");
  const search = useSearchParams();
  const { selectedClubId } = useClubSelection();
  const { readOnly } = useDeskAccess();
  const fromQuery = Number(search.get("club") || "");
  const clubId = Number.isFinite(fromQuery) && fromQuery > 0 ? fromQuery : selectedClubId;
  const [rows, setRows] = useState<Row[]>([]);
  const [picked, setPicked] = useState<number[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (clubId == null) {
      setRows([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const result = await apiRequest<{ members: Row[] }>(`/api/club-management/medico-reminders/?club=${clubId}`);
      setRows(result.members);
      setPicked(result.members.filter((row) => row.selected).map((row) => row.id));
    } catch (error) {
      setNotice(error instanceof Error ? error.message : t("medicoReminderNone"));
    } finally {
      setLoading(false);
    }
  }, [clubId, t]);

  useEffect(() => {
    void load();
  }, [load]);

  function toggle(id: number) {
    setPicked((current) => (current.includes(id) ? current.filter((item) => item !== id) : [...current, id]));
  }

  async function send() {
    if (clubId == null || readOnly) return;
    setBusy(true);
    setNotice(null);
    try {
      await apiRequest(`/api/club-management/medico-reminders/?club=${clubId}`, {
        method: "POST",
        body: JSON.stringify({ member_ids: picked }),
      });
      await load();
    } catch (error) {
      setNotice(error instanceof Error ? error.message : t("medicoReminderNone"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <ClubAdminLayout title={t("medicoReminderTitle")}>
      <div className="w-full max-w-5xl space-y-3">
        <ActionNotices error={notice} onDismiss={() => setNotice(null)} />
        <p className="text-sm text-muted">{t("medicoReminderHint")}</p>
        {loading ? (
          <EmptyState title={t("medicoReminderTitle")} description={t("medicoReminderHint")} loading />
        ) : rows.length === 0 ? (
          <p className="text-sm text-muted">{t("medicoReminderNone")}</p>
        ) : (
          <ul className="space-y-2">
            {rows.map((row) => (
              <li
                key={row.id}
                className="flex flex-wrap items-center gap-3 rounded-[var(--radius-card)] border border-border bg-card px-3 py-2"
              >
                <input
                  type="checkbox"
                  className="size-4"
                  checked={picked.includes(row.id)}
                  disabled={readOnly}
                  onChange={() => toggle(row.id)}
                  aria-label={formatFullName(row)}
                />
                <span className="text-sm text-foreground">{formatFullName(row)}</span>
                <span
                  className={`inline-flex size-4 rounded-full border ${COLOUR_CLASS[row.colour]}`}
                  aria-label={t("competingBadge")}
                />
                {row.reminded_on ? (
                  <span className="text-sm text-muted">
                    {t("medicoReminderLast", { date: formatDisplayDate(row.reminded_on) })}
                  </span>
                ) : null}
              </li>
            ))}
          </ul>
        )}
        {readOnly ? null : (
          <Button type="button" disabled={busy || picked.length === 0} onClick={() => void send()}>
            {t("medicoReminderSend")}
          </Button>
        )}
      </div>
    </ClubAdminLayout>
  );
}
