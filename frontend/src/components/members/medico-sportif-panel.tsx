"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";

import { CompetingBadge } from "@/components/members/competing-badge";
import { MedicoBadge, type MedicoColour } from "@/components/members/medico-badge";
import { Button } from "@/components/ui/button";
import { FormPanel } from "@/components/ui/list-page-chrome";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PageNotice } from "@/components/ui/list-page-chrome";
import { Switch } from "@/components/ui/switch";
import { apiRequest } from "@/lib/api";
import { updateMember } from "@/lib/club-admin-api";
import { parseDisplayDateToIso } from "@/lib/date-display";

type CompetingFields = {
  id: number;
  is_competing?: boolean;
  can_set_competing?: boolean;
  competing_badge?: MedicoColour;
  medico_digit?: number | null;
  examined_on?: string | null;
  reexam_year?: number | null;
  guardian_email_missing?: boolean;
};

export function MedicoSportifPanel<T extends CompetingFields>({
  member,
  onChange,
}: {
  member: T;
  onChange: (member: T) => void;
}) {
  const t = useTranslations("Common");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [noticeTone, setNoticeTone] = useState<"danger" | "warning">("danger");
  const [open, setOpen] = useState(false);
  const [digit, setDigit] = useState<number | null>(null);
  const [examined, setExamined] = useState("");
  const [year, setYear] = useState("");

  async function toggle(next: boolean) {
    setBusy(true);
    setNotice("");
    try {
      const saved = await updateMember(member.id, { is_competing: next });
      onChange({ ...member, ...saved } as T);
      if (saved.guardian_email_missing) {
        setNoticeTone("warning");
        setNotice(t("medicoExamNoGuardianEmail"));
      }
    } catch (error) {
      setNoticeTone("danger");
      setNotice(error instanceof Error ? error.message : t("medicoExamNoGuardianEmail"));
    } finally {
      setBusy(false);
    }
  }

  const examinedIso = parseDisplayDateToIso(examined);
  const ready = digit != null && examinedIso != null && year.trim() !== "";

  async function saveOutcome() {
    if (!ready || digit == null || !examinedIso) return;
    setBusy(true);
    setNotice("");
    try {
      const saved = await apiRequest<CompetingFields>(`/api/members/${member.id}/medico-outcome/`, {
        method: "PUT",
        body: JSON.stringify({
          digit,
          examined_on: examinedIso,
          reexam_year: Number(year),
        }),
      });
      onChange({ ...member, ...saved } as T);
      setOpen(false);
      setDigit(null);
      setExamined("");
      setYear("");
    } catch (error) {
      setNoticeTone("danger");
      setNotice(error instanceof Error ? error.message : t("medicoExamNoGuardianEmail"));
    } finally {
      setBusy(false);
    }
  }

  if (!member.can_set_competing) return null;

  return (
    <FormPanel className="space-y-3">
      <h2 className="text-section text-foreground">{t("medicoBadge")}</h2>
      {notice ? <PageNotice tone={noticeTone}>{notice}</PageNotice> : null}
      <Switch
        id={`competing-${member.id}`}
        checked={Boolean(member.is_competing)}
        disabled={busy}
        onCheckedChange={(next) => void toggle(next)}
        label={<span id={`competing-${member.id}-label`}>{t("isCompeting")}</span>}
      />
      <div>
        <Button type="button" variant="outline" aria-expanded={open} onClick={() => setOpen((current) => !current)}>
          {t("medicoEnterManually")}
        </Button>
        {open ? (
          <div className="mt-3 space-y-3">
            <div className="flex flex-wrap gap-2" role="group" aria-label={t("medicoEnterManually")}>
              {([0, 1, 2, 3] as const).map((value) => (
                <button
                  key={value}
                  type="button"
                  className={`inline-flex size-[var(--control-height)] items-center justify-center rounded-[var(--radius-form)] border text-sm font-medium ${
                    digit === value
                      ? value === 3
                        ? "badge-danger"
                        : value === 0
                          ? "badge-success"
                          : "badge-warning"
                      : "border-border"
                  }`}
                  aria-pressed={digit === value}
                  onClick={() => setDigit(value)}
                >
                  {value}
                </button>
              ))}
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor={`medico-exam-${member.id}`}>{t("medicoExaminedOn")}</Label>
                <Input
                  id={`medico-exam-${member.id}`}
                  inputMode="numeric"
                  placeholder={t("medicoDatePlaceholder")}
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
            </div>
            {ready ? (
              <Button type="button" disabled={busy} onClick={() => void saveOutcome()}>
                {t("medicoSave")}
              </Button>
            ) : null}
          </div>
        ) : null}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        {member.is_competing ? <CompetingBadge label={t("competingBadge")} /> : null}
        {member.competing_badge ? (
          <MedicoBadge colour={member.competing_badge} examinedOn={member.examined_on} reexamYear={member.reexam_year} />
        ) : null}
      </div>
    </FormPanel>
  );
}

