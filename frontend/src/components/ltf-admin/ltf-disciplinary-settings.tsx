"use client";

import { useCallback, useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { FilePicker } from "@/components/ui/file-picker";
import { Input } from "@/components/ui/input";
import { Label, RequiredForm } from "@/components/ui/label";
import { FormPanel } from "@/components/ui/list-page-chrome";
import { formatDisplayDate } from "@/lib/date-display";
import {
  getDisciplinarySettings,
  markDisciplinaryRegulationCurrent,
  saveDisciplinarySettings,
  uploadDisciplinaryRegulation,
  type DisciplinaryRegulationVersion,
} from "@/lib/disciplinary-api";

export function LtfDisciplinarySettings({
  onError,
  onSaved,
}: {
  onError: (message: string) => void;
  onSaved: (message: string) => void;
}) {
  const t = useTranslations("LtfAdmin");
  const [defenseDays, setDefenseDays] = useState("14");
  const [banDays, setBanDays] = useState("90");
  const [appealDays, setAppealDays] = useState("14");
  const [effectiveOn, setEffectiveOn] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [versions, setVersions] = useState<DisciplinaryRegulationVersion[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const settings = await getDisciplinarySettings();
      setDefenseDays(String(settings.defense_days));
      setBanDays(String(settings.revocation_ban_days));
      setAppealDays(String(settings.appeal_days));
      setVersions(settings.regulations);
    } catch (error) {
      onError(error instanceof Error ? error.message : t("disciplinarySettingsLoadError"));
    } finally {
      setLoading(false);
    }
  }, [onError, t]);

  useEffect(() => {
    void load();
  }, [load]);

  const saveDays = async () => {
    setSaving(true);
    try {
      const saved = await saveDisciplinarySettings({
        defense_days: Number(defenseDays),
        revocation_ban_days: Number(banDays),
        appeal_days: Number(appealDays),
      });
      setDefenseDays(String(saved.defense_days));
      setBanDays(String(saved.revocation_ban_days));
      setAppealDays(String(saved.appeal_days));
      setVersions(saved.regulations);
      onSaved(t("disciplinarySettingsSaved"));
    } catch (error) {
      onError(error instanceof Error ? error.message : t("disciplinarySettingsSaveError"));
    } finally {
      setSaving(false);
    }
  };

  const upload = async () => {
    if (!file || !effectiveOn) {
      onError(t("disciplinaryRegulationNeedFile"));
      return;
    }
    setSaving(true);
    try {
      await uploadDisciplinaryRegulation({ file, effective_on: effectiveOn });
      setFile(null);
      await load();
      onSaved(t("disciplinaryRegulationUploaded"));
    } catch (error) {
      onError(error instanceof Error ? error.message : t("disciplinarySettingsSaveError"));
    } finally {
      setSaving(false);
    }
  };

  const markCurrent = async (versionId: number) => {
    setSaving(true);
    try {
      await markDisciplinaryRegulationCurrent(versionId);
      await load();
      onSaved(t("disciplinaryRegulationCurrentSaved"));
    } catch (error) {
      onError(error instanceof Error ? error.message : t("disciplinarySettingsSaveError"));
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <p className="text-sm text-muted">{t("loadingSubtitle")}</p>;
  }

  const current = versions.find((row) => row.is_current);

  return (
    <div className="space-y-3">
      <FormPanel>
        <h2 className="text-section text-foreground">{t("disciplinarySettingsTitle")}</h2>
        <p className="mt-2 text-sm text-muted">{t("disciplinarySettingsSubtitle")}</p>
        <RequiredForm className="mt-4 grid gap-4 md:grid-cols-3">
          <div className="space-y-2">
            <Label htmlFor="disciplinary-defense-days" required>
              {t("disciplinaryDefenseDaysLabel")}
            </Label>
            <Input
              id="disciplinary-defense-days"
              type="number"
              min={1}
              max={365}
              value={defenseDays}
              onChange={(event) => setDefenseDays(event.target.value)}
            />
            <p className="text-xs text-muted">{t("disciplinaryDefenseDaysHint")}</p>
          </div>
          <div className="space-y-2">
            <Label htmlFor="disciplinary-ban-days" required>
              {t("disciplinaryBanDaysLabel")}
            </Label>
            <Input
              id="disciplinary-ban-days"
              type="number"
              min={1}
              max={365}
              value={banDays}
              onChange={(event) => setBanDays(event.target.value)}
            />
            <p className="text-xs text-muted">{t("disciplinaryBanDaysHint")}</p>
          </div>
          <div className="space-y-2">
            <Label htmlFor="disciplinary-appeal-days" required>
              {t("disciplinaryAppealDaysLabel")}
            </Label>
            <Input
              id="disciplinary-appeal-days"
              type="number"
              min={1}
              max={365}
              value={appealDays}
              onChange={(event) => setAppealDays(event.target.value)}
            />
            <p className="text-xs text-muted">{t("disciplinaryAppealDaysHint")}</p>
          </div>
        </RequiredForm>
        <div className="mt-4">
          <Button type="button" onClick={() => void saveDays()} disabled={saving}>
            {t("disciplinarySaveSettings")}
          </Button>
        </div>
      </FormPanel>

      <FormPanel>
        <h2 className="text-section text-foreground">{t("disciplinaryRegulationTitle")}</h2>
        <p className="mt-2 text-sm text-muted">{t("disciplinaryRegulationSubtitle")}</p>
        <div className="mt-4 space-y-2">
          <Label htmlFor="disciplinary-regulation-file">{t("disciplinaryRegulationFileLabel")}</Label>
          <FilePicker
            id="disciplinary-regulation-file"
            accept="application/pdf,.pdf"
            file={file}
            storedName={current?.filename}
            chooseLabel={t("disciplinaryChooseFile")}
            replaceLabel={t("disciplinaryReplaceFile")}
            removeLabel={t("disciplinaryRemoveFile")}
            emptyLabel={t("disciplinaryNoFile")}
            onChange={setFile}
          />
        </div>
        <div className="mt-4 space-y-2">
          <Label htmlFor="disciplinary-effective-on" required>
            {t("disciplinaryEffectiveOnLabel")}
          </Label>
          <Input
            id="disciplinary-effective-on"
            type="date"
            value={effectiveOn}
            onChange={(event) => setEffectiveOn(event.target.value)}
          />
        </div>
        <div className="mt-4">
          <Button type="button" variant="outline" onClick={() => void upload()} disabled={saving}>
            {t("disciplinaryUploadRegulation")}
          </Button>
        </div>
        {versions.length === 0 ? (
          <p className="mt-4 text-sm text-muted">{t("disciplinaryRegulationEmpty")}</p>
        ) : (
          <ul className="mt-4 space-y-2">
            {versions.map((row) => (
              <li key={row.id} className="flex flex-wrap items-center justify-between gap-2 text-sm">
                <span>
                  {t("disciplinaryRegulationVersion", {
                    version: row.version,
                    date: formatDisplayDate(row.effective_on),
                  })}
                  {row.is_current ? ` · ${t("disciplinaryRegulationCurrent")}` : ""}
                </span>
                {row.is_current ? null : (
                  <Button type="button" variant="outline" onClick={() => void markCurrent(row.id)}>
                    {t("disciplinaryMarkCurrent")}
                  </Button>
                )}
              </li>
            ))}
          </ul>
        )}
      </FormPanel>
    </div>
  );
}
