"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import { JoinFileField } from "@/components/join/join-file-field";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { PageNotice } from "@/components/ui/list-page-chrome";
import { apiRequest } from "@/lib/api";

type Colour = "outline" | "green" | "amber" | "red";

type Preview = {
  token: string;
  matched?: number;
  unmatched?: number;
  rows?: Array<{ member_id: number; colour: Colour }>;
  applied?: boolean;
  colour?: Colour;
};

const COLOUR_CLASS: Record<Colour, string> = {
  outline: "border-[var(--border)] bg-transparent",
  green: "badge-success",
  amber: "badge-warning",
  red: "badge-danger",
};

export function MedicoListPanel({ clubId, memberId }: { clubId?: number; memberId?: number }) {
  const t = useTranslations("Common");
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [subjects, setSubjects] = useState<number[]>(memberId != null ? [memberId] : []);
  const [chosen, setChosen] = useState<number | null>(memberId ?? null);

  useEffect(() => {
    if (memberId == null) return;
    let cancelled = false;
    apiRequest<{ members: number[] }>("/api/club-management/medico-list/subjects/")
      .then((result) => {
        if (cancelled) return;
        const ids = result.members.length ? result.members : [memberId];
        setSubjects(ids);
        setChosen(ids.includes(memberId) ? memberId : ids[0]);
      })
      .catch(() => {
        if (!cancelled) setSubjects([memberId]);
      });
    return () => {
      cancelled = true;
    };
  }, [memberId]);

  function explain(error: unknown) {
    const detail = error instanceof Error ? error.message : "";
    if (detail === "club_mismatch") return t("medicoListClub");
    if (detail === "list_unreadable" || detail === "not_allowed") return t("medicoListUnreadable");
    return t("medicoListUnreadable");
  }

  async function readList() {
    if (!file) return;
    setBusy(true);
    setNotice("");
    setPreview(null);
    const body = new FormData();
    body.set("file", file);
    const target = memberId != null ? chosen : null;
    const query = target != null ? `member=${target}` : `club=${clubId}`;
    try {
      const result = await apiRequest<Preview>(`/api/club-management/medico-list/preview/?${query}`, {
        method: "POST",
        body,
      });
      setPreview(result);
    } catch (error) {
      setNotice(explain(error));
    } finally {
      setBusy(false);
    }
  }

  async function confirm() {
    if (!preview) return;
    setBusy(true);
    setNotice("");
    try {
      const result = await apiRequest<Preview>("/api/club-management/medico-list/confirm/", {
        method: "POST",
        body: JSON.stringify({ token: preview.token }),
      });
      setPreview(null);
      setFile(null);
      if (memberId != null) setNotice(result.applied ? t("medicoListApplied") : t("medicoListNotApplied"));
      else setNotice(t("medicoListApplied"));
    } catch (error) {
      setNotice(explain(error));
    } finally {
      setBusy(false);
    }
  }

  async function cancel() {
    if (preview) {
      await apiRequest("/api/club-management/medico-list/cancel/", {
        method: "POST",
        body: JSON.stringify({ token: preview.token }),
      }).catch(() => undefined);
    }
    setPreview(null);
    setFile(null);
    setNotice("");
  }

  return (
    <section className="w-full max-w-5xl space-y-3 rounded-[var(--radius-card)] border border-border bg-card p-4">
      <div className="space-y-1">
        <h2 className="text-section text-foreground">{t("medicoListTitle")}</h2>
        <p className="text-sm text-muted">{t("medicoListHint")}</p>
      </div>
      {notice ? <PageNotice tone="info">{notice}</PageNotice> : null}
      {memberId != null && subjects.length > 1 ? (
        <label className="block space-y-2 text-sm text-foreground">
          <span>{t("medicoListMember")}</span>
          <select
            className="h-[var(--control-height)] w-full max-w-xs rounded-[var(--radius-form)] border border-border bg-[var(--field-background)] px-3 text-sm text-[var(--field-foreground)]"
            value={chosen ?? ""}
            onChange={(event) => setChosen(Number(event.target.value))}
          >
            {subjects.map((id) => (
              <option key={id} value={id}>
                {t("medicoListMember")} {id}
              </option>
            ))}
          </select>
        </label>
      ) : null}
      <div className="space-y-2">
        <Label htmlFor="medico-list-file">{t("medicoListTitle")}</Label>
        <JoinFileField id="medico-list-file" accept="application/pdf" file={file} onChange={setFile} />
      </div>
      <div className="flex flex-wrap gap-2">
        <Button type="button" disabled={busy || !file || (memberId != null && chosen == null)} onClick={() => void readList()}>
          {t("medicoListRead")}
        </Button>
        {preview ? (
          <>
            <Button type="button" disabled={busy} onClick={() => void confirm()}>
              {t("medicoListConfirm")}
            </Button>
            <Button type="button" variant="outline" disabled={busy} onClick={() => void cancel()}>
              {t("medicoListCancel")}
            </Button>
          </>
        ) : null}
      </div>
      {preview && memberId == null ? (
        <div className="space-y-2 text-sm text-foreground">
          <p>
            {t("medicoListMatched")} {preview.matched ?? 0}
          </p>
          <p>
            {t("medicoListUnmatched")} {preview.unmatched ?? 0}
          </p>
          <ul className="space-y-1">
            {(preview.rows ?? []).map((row) => (
              <li key={row.member_id} className="flex items-center gap-2">
                <span>
                  {t("medicoListMember")} {row.member_id}
                </span>
                <span
                  className={`inline-flex size-4 rounded-full border ${COLOUR_CLASS[row.colour]}`}
                  aria-label={t("competingBadge")}
                />
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      {preview && memberId != null ? (
        <p className="flex items-center gap-2 text-sm text-foreground">
          {preview.applied ? t("medicoListApplied") : t("medicoListNotApplied")}
          {preview.colour ? (
            <span
              className={`inline-flex size-4 rounded-full border ${COLOUR_CLASS[preview.colour]}`}
              aria-label={t("competingBadge")}
            />
          ) : null}
        </p>
      ) : null}
    </section>
  );
}
