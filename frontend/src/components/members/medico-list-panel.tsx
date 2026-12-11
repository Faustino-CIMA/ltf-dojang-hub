"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import { EntityTable } from "@/components/club-admin/entity-table";
import { JoinFileField } from "@/components/join/join-file-field";
import { MedicoBadge, type MedicoColour } from "@/components/members/medico-badge";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { PageNotice } from "@/components/ui/list-page-chrome";
import { PopoverSelect } from "@/components/ui/popover-select";
import { apiRequest } from "@/lib/api";
import { formatFullName } from "@/lib/person-name";

type Subject = { id: number; last_name: string; first_name: string };

type PreviewRow = {
  member_id: number;
  last_name?: string;
  first_name?: string;
  colour: MedicoColour;
};

type Preview = {
  token: string;
  matched?: number;
  unmatched?: number;
  rows?: PreviewRow[];
  applied?: boolean;
  colour?: MedicoColour;
};

export function MedicoListPanel({ clubId, memberId }: { clubId?: number | null; memberId?: number | null }) {
  const t = useTranslations("Common");
  const [file, setFile] = useState<File | null>(null);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [subject, setSubject] = useState<string>("");
  const [preview, setPreview] = useState<Preview | null>(null);
  const [notice, setNotice] = useState("");
  const [tone, setTone] = useState<"danger" | "success" | "warning">("danger");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (memberId != null || clubId != null) return;
    apiRequest<{ members: Subject[] }>("/api/club-management/medico-list/subjects/")
      .then((body) => {
        setSubjects(body.members);
        setSubject(body.members[0] ? String(body.members[0].id) : "");
      })
      .catch(() => setSubjects([]));
  }, [memberId, clubId]);

  if (clubId == null && memberId == null && subjects.length === 0) return null;

  async function readList() {
    if (!file) return;
    setBusy(true);
    setNotice("");
    const body = new FormData();
    body.append("file", file);
    const scope =
      memberId != null
        ? `member=${memberId}`
        : clubId != null
          ? `club=${clubId}`
          : `member=${subject}`;
    try {
      setPreview(await apiRequest<Preview>(`/api/club-management/medico-list/preview/?${scope}`, { method: "POST", body }));
    } catch (error) {
      setPreview(null);
      setTone("danger");
      setNotice(error instanceof Error ? error.message : t("medicoListUnreadable"));
    } finally {
      setBusy(false);
    }
  }

  async function confirm() {
    if (!preview) return;
    setBusy(true);
    setNotice("");
    try {
      const result = await apiRequest<{ applied?: boolean }>(`/api/club-management/medico-list/confirm/`, {
        method: "POST",
        body: JSON.stringify({ token: preview.token }),
      });
      setPreview(null);
      setFile(null);
      if (clubId != null) {
        setTone("success");
        setNotice(t("medicoListAppliedClub"));
      } else {
        setTone(result.applied ? "success" : "warning");
        setNotice(result.applied ? t("medicoListApplied") : t("medicoListNotApplied"));
      }
    } catch (error) {
      setTone("danger");
      setNotice(error instanceof Error ? error.message : t("medicoListUnreadable"));
    } finally {
      setBusy(false);
    }
  }

  async function cancel() {
    if (!preview) return;
    await apiRequest(`/api/club-management/medico-list/cancel/`, {
      method: "POST",
      body: JSON.stringify({ token: preview.token }),
    }).catch(() => undefined);
    setPreview(null);
  }

  return (
    <section className="space-y-3" data-testid="medico-list-panel">
      <p className="text-sm text-muted">{t("medicoListHint")}</p>
      {notice ? <PageNotice tone={tone}>{notice}</PageNotice> : null}
      {memberId == null && clubId == null && subjects.length > 1 ? (
        <div className="space-y-2">
          <Label htmlFor="medico-subject">{t("medicoListFile")}</Label>
          <PopoverSelect
            value={subject}
            onValueChange={setSubject}
            options={subjects.map((person) => ({
              value: String(person.id),
              label: formatFullName(person),
              searchText: formatFullName(person),
            }))}
            ariaLabel={t("medicoListFile")}
          />
        </div>
      ) : null}
      <div className="space-y-2">
        <Label htmlFor="medico-list-file">{t("medicoListFile")}</Label>
        <JoinFileField id="medico-list-file" accept="application/pdf,.pdf" file={file} onChange={setFile} />
      </div>
      <div className="flex flex-wrap gap-2">
        {file && !preview ? (
          <Button type="button" onClick={() => void readList()} disabled={busy}>
            {t("medicoListRead")}
          </Button>
        ) : null}
        {preview ? (
          <Button type="button" onClick={() => void confirm()} disabled={busy}>
            {t("medicoListConfirm")}
          </Button>
        ) : null}
        {preview ? (
          <Button type="button" variant="outline" onClick={() => void cancel()}>
            {t("medicoListCancel")}
          </Button>
        ) : null}
      </div>
      {preview && memberId == null && preview.rows ? (
        <div className="space-y-2">
          <p className="text-sm text-muted">
            {t("medicoListMatched")} {preview.matched ?? 0}. {t("medicoListUnmatched")} {preview.unmatched ?? 0}.
          </p>
          <EntityTable
            embedded
            rows={preview.rows.map((row) => ({ ...row, id: row.member_id }))}
            columns={[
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
            ]}
          />
        </div>
      ) : null}
      {preview && memberId != null && preview.colour ? <MedicoBadge colour={preview.colour} /> : null}
    </section>
  );
}
