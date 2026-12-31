"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { FilePicker } from "@/components/ui/file-picker";
import { Label } from "@/components/ui/label";
import { ActionNotices, AppTextarea, FormPanel } from "@/components/ui/list-page-chrome";
import { StatusBadge } from "@/components/ui/status-badge";
import { formatDisplayDate } from "@/lib/date-display";
import {
  downloadDisciplinaryDocument,
  submitMyDisciplinaryAppeal,
  submitMyDisciplinaryDefense,
  submitTokenDisciplinaryAppeal,
  submitTokenDisciplinaryDefense,
  type DisciplinaryCaseDetail,
} from "@/lib/disciplinary-api";

export function DisciplinaryRespondForm({
  detail,
  token,
  downloadPrefix,
  onChanged,
}: {
  detail: DisciplinaryCaseDetail;
  token?: string;
  downloadPrefix: string;
  onChanged: (next: DisciplinaryCaseDetail) => void;
}) {
  const t = useTranslations("Disciplinary");
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const canDefend = detail.defense_open;
  const canAppeal = detail.appeal_open || detail.status === "decided";
  const replacementUsed =
    (canDefend && (detail.defense?.replacement_count ?? 0) >= 1) ||
    (canAppeal && !canDefend && (detail.appeal?.replacement_count ?? 0) >= 1);

  async function submit() {
    setError(null);
    try {
      const files = file ? [file] : [];
      let next: DisciplinaryCaseDetail;
      if (canDefend) {
        next = token
          ? await submitTokenDisciplinaryDefense(token, text, files)
          : await submitMyDisciplinaryDefense(detail.id, text, files);
        setSaved(t("defenseSaved"));
      } else {
        next = token
          ? await submitTokenDisciplinaryAppeal(token, text, files)
          : await submitMyDisciplinaryAppeal(detail.id, text, files);
        setSaved(t("appealSaved"));
      }
      onChanged(next);
      setText("");
      setFile(null);
    } catch (caught: unknown) {
      setError(caught instanceof Error ? caught.message : t("saveError"));
    }
  }

  return (
    <div className="space-y-3">
      <ActionNotices error={error} success={saved} onDismiss={() => { setError(null); setSaved(null); }} />
      <FormPanel>
        <div className="space-y-3">
          <StatusBadge label={t(`status_${detail.status}`)} tone="warning" />
          <p className="text-sm text-foreground">{detail.summary}</p>
          {detail.defense_due_on ? (
            <p className="text-sm text-muted">
              {t("defenseDue")}: {formatDisplayDate(detail.defense_due_on)}
            </p>
          ) : null}
          {detail.appeal_due_on ? (
            <p className="text-sm text-muted">
              {t("appealDue")}: {formatDisplayDate(detail.appeal_due_on)}
            </p>
          ) : null}
          {detail.regulation_version ? <p className="text-sm text-muted">{t("regulationLinked")}</p> : null}
          {detail.documents.map((document) => (
            <Button
              key={document.id}
              type="button"
              variant="outline"
              onClick={() =>
                void downloadDisciplinaryDocument(
                  `${downloadPrefix}/${document.id}/file/`,
                  document.filename,
                )
              }
            >
              {document.filename}
            </Button>
          ))}
          {detail.defense ? <p className="text-sm text-foreground">{detail.defense.text}</p> : null}
          {detail.decision_reason ? <p className="text-sm text-foreground">{detail.decision_reason}</p> : null}
          {(canDefend || canAppeal) && !replacementUsed ? (
            <div className="space-y-2">
              <Label htmlFor="disciplinary-response-text" required>
                {canDefend ? t("defenseText") : t("appealText")}
              </Label>
              <AppTextarea
                id="disciplinary-response-text"
                value={text}
                onChange={(event) => setText(event.target.value)}
              />
              <FilePicker
                id="disciplinary-response-file"
                accept=".pdf,.png,.jpg,.jpeg"
                file={file}
                chooseLabel={t("chooseFile")}
                replaceLabel={t("replaceFile")}
                removeLabel={t("removeFile")}
                emptyLabel={t("noFile")}
                onChange={setFile}
              />
              <Button type="button" onClick={() => void submit()}>
                {canDefend
                  ? detail.defense
                    ? t("replaceDefense")
                    : t("submitDefense")
                  : detail.appeal
                    ? t("replaceAppeal")
                    : t("submitAppeal")}
              </Button>
            </div>
          ) : null}
          {replacementUsed ? <p className="text-sm text-muted">{t("replacementUsed")}</p> : null}
          {!canDefend && !canAppeal ? <p className="text-sm text-muted">{t("windowClosed")}</p> : null}
        </div>
      </FormPanel>
    </div>
  );
}
