"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PageNotice } from "@/components/ui/list-page-chrome";
import { apiRequest } from "@/lib/api";
import { updateMember } from "@/lib/club-admin-api";
import { formatDisplayDate } from "@/lib/date-display";

type CompetingFields = {
  id: number;
  is_competing?: boolean;
  can_set_competing?: boolean;
  competing_badge?: "outline" | "green" | "amber" | "red";
  medico_digit?: number | null;
  examined_on?: string | null;
  reexam_year?: number | null;
  guardian_email_missing?: boolean;
};

const COLOUR_CLASS = {
  outline: "border-[var(--border)] bg-transparent text-foreground",
  green: "badge-success",
  amber: "badge-warning",
  red: "badge-danger",
} as const;

export function CompetingMark<T extends CompetingFields>({
  member,
  onChange,
}: {
  member: T;
  onChange: (member: T) => void;
}) {
  const t = useTranslations("Common");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [digit, setDigit] = useState(member.medico_digit ?? 0);
  const [examined, setExamined] = useState(member.examined_on ?? "");
  const [year, setYear] = useState(member.reexam_year ? String(member.reexam_year) : "");

  async function toggle(next: boolean) {
    setBusy(true);
    setNotice("");
    try {
      const saved = await updateMember(member.id, { is_competing: next });
      onChange({ ...member, ...saved });
      if (saved.guardian_email_missing) setNotice(t("medicoExamNoGuardianEmail"));
    } catch (error) {
      setNotice(error instanceof Error ? error.message : t("medicoExamNoGuardianEmail"));
    } finally {
      setBusy(false);
    }
  }

  async function saveOutcome() {
    setBusy(true);
    setNotice("");
    try {
      const saved = await apiRequest<CompetingFields>(`/api/members/${member.id}/medico-outcome/`, {
        method: "PUT",
        body: JSON.stringify({
          digit,
          examined_on: examined,
          reexam_year: Number(year),
        }),
      });
      onChange({ ...member, ...saved });
      setDigit(saved.medico_digit ?? digit);
      setExamined(saved.examined_on ?? examined);
      setYear(saved.reexam_year ? String(saved.reexam_year) : year);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : t("medicoExamNoGuardianEmail"));
    } finally {
      setBusy(false);
    }
  }

  const colour = member.competing_badge;
  if (!member.can_set_competing && !colour && !member.is_competing) return null;

  return (
    <div className="space-y-3 rounded-[var(--radius-card)] border border-border bg-card p-3">
      {notice ? <PageNotice tone="warning">{notice}</PageNotice> : null}
      <div className="flex flex-wrap items-center gap-3">
        {member.can_set_competing ? (
          <label className="flex items-center gap-2 text-sm text-foreground">
            <input
              type="checkbox"
              className="size-4"
              checked={Boolean(member.is_competing)}
              disabled={busy}
              onChange={(event) => void toggle(event.target.checked)}
            />
            {t("isCompeting")}
          </label>
        ) : null}
        {colour ? (
          <span
            className={`inline-flex h-[var(--control-height)] min-w-8 items-center rounded-[var(--radius-chip)] border px-2 text-sm ${COLOUR_CLASS[colour]}`}
            aria-label={t("competingBadge")}
          />
        ) : null}
        {member.examined_on ? (
          <span className="text-sm text-foreground">
            {t("medicoExaminedOn")} {formatDisplayDate(member.examined_on)}
          </span>
        ) : null}
        {member.reexam_year ? (
          <span className="text-sm text-foreground">
            {t("medicoReexamYear")} {member.reexam_year}
          </span>
        ) : null}
      </div>
      {member.can_set_competing ? (
        <div className="flex flex-wrap items-end gap-3">
          <div className="space-y-2">
            <Label>{t("medicoDigit")}</Label>
            <div className="flex gap-2">
              {([0, 1, 2, 3] as const).map((value) => (
                <button
                  key={value}
                  type="button"
                  className={`inline-flex size-[var(--control-height)] items-center justify-center rounded-[var(--radius-form)] border text-sm ${
                    digit === value
                      ? COLOUR_CLASS[value === 0 ? "green" : value === 3 ? "red" : "amber"]
                      : "border-[var(--border)] bg-transparent text-foreground"
                  }`}
                  aria-pressed={digit === value}
                  onClick={() => setDigit(value)}
                >
                  {value}
                </button>
              ))}
            </div>
          </div>
          <div className="space-y-2">
            <Label htmlFor={`medico-exam-${member.id}`}>{t("medicoExaminedOn")}</Label>
            <Input
              id={`medico-exam-${member.id}`}
              type="date"
              value={examined}
              onChange={(event) => setExamined(event.target.value)}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor={`medico-year-${member.id}`}>{t("medicoReexamYear")}</Label>
            <Input
              id={`medico-year-${member.id}`}
              inputMode="numeric"
              value={year}
              onChange={(event) => setYear(event.target.value)}
            />
          </div>
          <Button type="button" disabled={busy || !examined || !year} onClick={() => void saveOutcome()}>
            {t("medicoSave")}
          </Button>
        </div>
      ) : null}
    </div>
  );
}
