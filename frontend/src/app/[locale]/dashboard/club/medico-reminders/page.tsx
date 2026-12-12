"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";

import { ClubAdminLayout } from "@/components/club-admin/club-admin-layout";
import { EmptyState } from "@/components/club-admin/empty-state";
import { EntityTable } from "@/components/club-admin/entity-table";
import { useClubSelection } from "@/components/club-selection-provider";
import { useDeskAccess } from "@/components/desk-access";
import { MedicoBadge, type MedicoColour } from "@/components/members/medico-badge";
import { ActionNotices } from "@/components/ui/list-page-chrome";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { apiRequest } from "@/lib/api";
import { formatDisplayDate } from "@/lib/date-display";
import { formatFullName } from "@/lib/person-name";

type Row = {
  id: number;
  last_name: string;
  first_name: string;
  colour: MedicoColour;
  reminded_on: string | null;
  selected: boolean;
};

export default function MedicoRemindersPage() {
  const t = useTranslations("Common");
  const locale = useLocale();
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
    if (clubId == null || readOnly || picked.length === 0) return;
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
      <div className="w-full space-y-3">
        <Button variant="outline" asChild>
          <Link href={`/${locale}/dashboard/club/settings?tab=medico`}>{t("medicoRemindersBack")}</Link>
        </Button>
        <ActionNotices error={notice} onDismiss={() => setNotice(null)} />
        <p className="text-sm text-muted">{t("medicoReminderHint")}</p>
        {loading ? (
          <EmptyState title={t("medicoReminderTitle")} description={t("medicoReminderHint")} loading />
        ) : rows.length === 0 ? (
          <EmptyState title={t("medicoReminderNone")} />
        ) : (
          <EntityTable
            rows={rows}
            columns={[
              {
                key: "pick",
                header: "",
                render: (row) => (
                  <Checkbox
                    checked={picked.includes(row.id)}
                    disabled={readOnly}
                    aria-label={formatFullName(row)}
                    onCheckedChange={() => toggle(row.id)}
                  />
                ),
              },
              {
                key: "name",
                header: t("medicoListMember"),
                render: (row) => formatFullName(row),
              },
              {
                key: "badge",
                header: t("medicoBadge"),
                render: (row) => <MedicoBadge colour={row.colour} />,
              },
              {
                key: "reminded",
                header: t("medicoReminderColumn"),
                render: (row) =>
                  row.reminded_on ? t("medicoReminderLast", { date: formatDisplayDate(row.reminded_on) }) : "",
              },
            ]}
          />
        )}
        {!readOnly && picked.length > 0 ? (
          <Button type="button" disabled={busy} onClick={() => void send()}>
            {t("medicoReminderSend")}
          </Button>
        ) : null}
      </div>
    </ClubAdminLayout>
  );
}
