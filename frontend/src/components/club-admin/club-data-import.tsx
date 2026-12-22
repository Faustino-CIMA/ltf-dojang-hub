"use client";

import { useEffect, useId, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { Check, Download, Upload } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PopoverSelect } from "@/components/ui/popover-select";
import {
  checkImport,
  commitImport,
  describeImport,
  downloadImportResult,
  downloadImportTemplate,
  readImportBatch,
  deleteImportMapping,
  listImportMappings,
  saveImportMapping,
  undoImport,
  uploadImportFile,
  type ImportBatch,
  type ImportReport,
  type ImportSheet,
  type ImportUpload,
} from "@/lib/club-data-import";
import { ClubImportPreview } from "@/components/club-admin/club-import-preview";
import { importFailureMessage } from "@/lib/import-failure";
import { applyListedChoice, isListedDuplicate } from "@/lib/import-choices";
import { Checkbox } from "@/components/ui/checkbox";
import { WizardFooter, WizardStepPills } from "@/components/import/wizard-chrome";

const STEPS = ["file", "map", "review", "done"] as const;
const HOUSEHOLD_SHEETS = [
  "emails",
  "phones",
  "addresses",
  "people",
  "contacts",
  "person_emails",
  "person_phones",
  "person_addresses",
  "families",
  "family_members",
  "rebate_rules",
];

const CORE_CHOICES = ["members", "licences", "grades"] as const;
const EMAIL_SHEETS = ["emails", "phones", "addresses"];
const CONTACT_SHEETS = ["people", "contacts", "person_emails", "person_phones", "person_addresses"];
const FAMILY_SHEETS = ["families", "family_members", "rebate_rules"];

export function ClubDataImport({ locale, managed = false }: { locale: string; managed?: boolean }) {
  const t = useTranslations("ClubAdmin");
  const titleRef = useRef<HTMLHeadingElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const fieldId = useId();
  const [step, setStep] = useState(0);
  const [file, setFile] = useState<File | null>(null);
  const [upload, setUpload] = useState<ImportUpload | null>(null);
  const [mapping, setMapping] = useState<Record<string, Record<string, string>>>({});
  const [mappingName, setMappingName] = useState("");
  const [report, setReport] = useState<ImportReport | null>(null);
  const [actions, setActions] = useState<Record<string, string>>({});
  const [modes, setModes] = useState<Record<string, "add" | "replace">>({});
  const [busy, setBusy] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [batch, setBatch] = useState<ImportBatch | null>(null);
  const [undoText, setUndoText] = useState("");
  const [chosen, setChosen] = useState<Record<string, boolean>>({
    members: true,
    licences: true,
    grades: true,
    emails: true,
    contacts: true,
    families: true,
  });
  const [csvSheet, setCsvSheet] = useState("members");
  const [sheetMap, setSheetMap] = useState<Record<string, string>>({});
  const [included, setIncluded] = useState<Record<string, boolean>>({});
  const [dragging, setDragging] = useState(false);

  const selectedSheets = [
    ...(chosen.members ? ["members"] : []),
    ...(chosen.licences ? ["licences"] : []),
    ...(chosen.grades ? ["grades"] : []),
    ...(managed && chosen.emails ? EMAIL_SHEETS : []),
    ...(managed && chosen.contacts ? CONTACT_SHEETS : []),
    ...(managed && chosen.families ? FAMILY_SHEETS : []),
  ];

  function parseOptions() {
    const sheets = upload
      ? upload.sheets.filter((sheet) => included[sheet.key] !== false).map((sheet) => sheet.key)
      : selectedSheets;
    return { csvSheet, sheets, sheetMap };
  }

  useEffect(() => {
    titleRef.current?.focus();
  }, [step]);

  function go(next: number) {
    setErrorMessage(null);
    setStep(next);
  }

  async function uploadFile() {
    if (!file || busy) {
      return;
    }
    setBusy(true);
    setErrorMessage(null);
    try {
      const result = await uploadImportFile(file, { csvSheet, sheets: selectedSheets });
      const next: Record<string, Record<string, string>> = {};
      const nextIncluded: Record<string, boolean> = {};
      for (const sheet of result.sheets) {
        next[sheet.key] = sheet.suggested;
        nextIncluded[sheet.key] = true;
      }
      setUpload(result);
      setMapping(next);
      setIncluded(nextIncluded);
      setSheetMap({});
      go(1);
    } catch (error) {
      setErrorMessage(importFailureMessage(t, error, "dataImportFailed"));
    } finally {
      setBusy(false);
    }
  }

  async function loadSaved(sheet: string) {
    try {
      const rows = await listImportMappings(sheet);
      setSavedMaps((current) => ({ ...current, [sheet]: rows }));
    } catch (error) {
      setErrorMessage(importFailureMessage(t, error, "dataImportFailed"));
    }
  }

  async function removeSaved(sheet: string, id: number) {
    try {
      await deleteImportMapping(id);
      setSavedMaps((current) => ({ ...current, [sheet]: (current[sheet] || []).filter((row) => row.id !== id) }));
    } catch (error) {
      setErrorMessage(importFailureMessage(t, error, "dataImportFailed"));
    }
  }

  async function remember(sheet: ImportSheet) {
    const name = mappingName.trim();
    if (!name || !upload) {
      return;
    }
    setBusy(true);
    setErrorMessage(null);
    try {
      await saveImportMapping({
        name,
        sheet: sheet.key,
        headers: sheet.headers,
        mapping: mapping[sheet.key] || {},
      });
      setMappingName("");
    } catch (error) {
      setErrorMessage(importFailureMessage(t, error, "dataImportFailed"));
    } finally {
      setBusy(false);
    }
  }

  const [dateFormat, setDateFormat] = useState("");
  const [skipErrors, setSkipErrors] = useState(false);
  const [savedMaps, setSavedMaps] = useState<Record<string, { id: number; name: string; mapping: Record<string, string> }[]>>({});

  async function runCheckWith(chosen: Record<string, string>) {
    if (!upload) {
      return;
    }
    setBusy(true);
    setErrorMessage(null);
    try {
      const nextActions = { ...chosen };
      for (const [sheet, mode] of Object.entries(modes)) {
        nextActions[`__mode:${sheet}`] = mode;
      }
      if (dateFormat) {
        nextActions.__date_format = dateFormat;
      }
      if (skipErrors) {
        nextActions.__skip_errors = "1";
      }
      const result = await checkImport(upload.id, mapping, nextActions, false, parseOptions());
      setReport(result);
    } catch (error) {
      setErrorMessage(importFailureMessage(t, error, "dataImportFailed"));
    } finally {
      setBusy(false);
    }
  }

  async function runCheck(dryRun: boolean) {
    if (!upload || busy) {
      return;
    }
    setBusy(true);
    setErrorMessage(null);
    try {
      const nextActions = actionsWithModes();
      if (dateFormat) {
        nextActions.__date_format = dateFormat;
      }
      if (skipErrors) {
        nextActions.__skip_errors = "1";
      }
      const result = await checkImport(upload.id, mapping, nextActions, dryRun, parseOptions());
      setReport(result);
      go(2);
    } catch (error) {
      setErrorMessage(importFailureMessage(t, error, "dataImportFailed"));
    } finally {
      setBusy(false);
    }
  }

  async function startCommit() {
    if (!upload || !report || busy) {
      return;
    }
    setBusy(true);
    setErrorMessage(null);
    try {
      const nextActions = actionsWithModes();
      if (dateFormat) {
        nextActions.__date_format = dateFormat;
      }
      if (skipErrors) {
        nextActions.__skip_errors = "1";
      }
      let next = await commitImport(upload.id, mapping, nextActions, parseOptions());
      go(3);
      setBatch(next);
      const started = Date.now();
      while (next.status === "queued" || next.status === "running") {
        if (Date.now() - started > 120_000) {
          throw new Error("timeout");
        }
        await new Promise((resolve) => window.setTimeout(resolve, 1000));
        next = await readImportBatch(next.id);
        setBatch(next);
      }
      if (next.status === "failed") {
        setErrorMessage(t("dataImportFailed"));
      }
    } catch (error) {
      setErrorMessage(importFailureMessage(t, error, "dataImportFailed"));
    } finally {
      setBusy(false);
    }
  }

  async function runUndo() {
    if (!batch || busy) {
      return;
    }
    setBusy(true);
    setErrorMessage(null);
    try {
      const next = await undoImport(batch.id, undoText.trim());
      setBatch(next);
    } catch (error) {
      setErrorMessage(importFailureMessage(t, error, "dataImportUndoFailed"));
    } finally {
      setBusy(false);
    }
  }

  function actionsWithModes() {
    const next = { ...actions };
    for (const [sheet, mode] of Object.entries(modes)) {
      const key = `__mode:${sheet}`;
      if (mode === "replace") {
        next[key] = "replace";
      } else {
        delete next[key];
      }
    }
    return next;
  }

  function applyAll(action: "create" | "update" | "skip") {
    if (!report) {
      return;
    }
    setActions((current) => applyListedChoice(report.rows, current, action));
  }

  function showFailure(error: unknown, fallbackKey = "dataImportFailed") {
    setErrorMessage(importFailureMessage(t, error, fallbackKey));
  }

  async function applySheetChoices() {
    if (!upload || busy) {
      return;
    }
    setBusy(true);
    setErrorMessage(null);
    try {
      const result = await describeImport(upload.id, parseOptions());
      const next: Record<string, Record<string, string>> = {};
      const nextIncluded: Record<string, boolean> = { ...included };
      for (const sheet of result.sheets) {
        next[sheet.key] = mapping[sheet.key] || sheet.suggested;
        if (nextIncluded[sheet.key] === undefined) {
          nextIncluded[sheet.key] = true;
        }
      }
      setUpload(result);
      setMapping(next);
      setIncluded(nextIncluded);
    } catch (error) {
      setErrorMessage(importFailureMessage(t, error, "dataImportFailed"));
    } finally {
      setBusy(false);
    }
  }

  const stepTitle = t(`dataImportStep_${STEPS[step]}`);

  return (
    <div className="space-y-3">
      <WizardStepPills
        steps={STEPS.map((name) => ({ id: name, label: t(`dataImportStep_${name}`) }))}
        currentId={STEPS[step]}
        completeAll={batch?.status === "succeeded"}
      />
      <section className="app-panel space-y-3 p-3">
      <h2 ref={titleRef} tabIndex={-1} className="text-section text-foreground outline-none">
        {stepTitle}
      </h2>
      {errorMessage ? <p className="text-sm text-destructive">{errorMessage}</p> : null}

      {step === 0 ? (
        <div className="space-y-3">
          <fieldset className="space-y-2">
            <legend className="text-sm font-medium text-foreground">{t("dataImportDatasets")}</legend>
            {CORE_CHOICES.map((key) => (
              <label key={key} className="flex min-h-[var(--control-height)] items-center gap-2 text-sm text-foreground">
                <Checkbox checked={chosen[key]} onCheckedChange={(checked) => setChosen((current) => ({ ...current, [key]: Boolean(checked) }))} />
                <span>{t(`dataImportSheet_${key}`)}</span>
              </label>
            ))}
            {managed ? (
              <>
                <label className="flex min-h-[var(--control-height)] items-center gap-2 text-sm text-foreground">
                  <Checkbox checked={chosen.emails} onCheckedChange={(checked) => setChosen((current) => ({ ...current, emails: Boolean(checked) }))} />
                  <span>{t("dataEmails")}</span>
                </label>
                <label className="flex min-h-[var(--control-height)] items-center gap-2 text-sm text-foreground">
                  <Checkbox checked={chosen.contacts} onCheckedChange={(checked) => setChosen((current) => ({ ...current, contacts: Boolean(checked) }))} />
                  <span>{t("dataContacts")}</span>
                </label>
                <label className="flex min-h-[var(--control-height)] items-center gap-2 text-sm text-foreground">
                  <Checkbox checked={chosen.families} onCheckedChange={(checked) => setChosen((current) => ({ ...current, families: Boolean(checked) }))} />
                  <span>{t("dataFamilies")}</span>
                </label>
              </>
            ) : null}
          </fieldset>
          <p className="text-sm text-muted">{t("dataImportTemplateHint")}</p>
          <p className="text-sm text-muted">{t("dataImportWhichScreen")}</p>
          <div className="flex flex-col gap-2 sm:flex-row">
            <Button type="button" variant="outline" className="w-full sm:w-auto" disabled={selectedSheets.length === 0} onClick={() => void downloadImportTemplate("xlsx", locale, selectedSheets).catch(showFailure)}>
              <Download aria-hidden />
              {t("dataImportTemplateXlsx")}
            </Button>
            <Button type="button" variant="outline" className="w-full sm:w-auto" disabled={selectedSheets.length === 0} onClick={() => void downloadImportTemplate("csv", locale, selectedSheets).catch(showFailure)}>
              <Download aria-hidden />
              {t("dataImportTemplateCsv")}
            </Button>
          </div>
          <input
            ref={fileRef}
            id={fieldId}
            type="file"
            accept=".csv,.xlsx,.json,.zip,text/csv,application/json"
            className="sr-only"
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          />
          <div
            className={`rounded-[var(--radius-form)] border border-dashed p-4 ${dragging ? "border-primary bg-secondary" : "border-border"}`}
            onDragOver={(event) => {
              event.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(event) => {
              event.preventDefault();
              setDragging(false);
              setFile(event.dataTransfer.files?.[0] ?? null);
            }}
          >
            {file ? (
              <div className="flex flex-wrap items-center gap-2">
                <p className="text-sm text-foreground">
                  {file.name} ({Math.max(1, Math.round(file.size / 1024))} KB)
                </p>
                <Button type="button" variant="outline" onClick={() => fileRef.current?.click()}>
                  {t("dataImportReplaceFile")}
                </Button>
                <Button type="button" variant="outline" onClick={() => setFile(null)}>
                  {t("dataImportRemoveFile")}
                </Button>
              </div>
            ) : (
              <Button type="button" variant="outline" onClick={() => fileRef.current?.click()}>
                <Upload aria-hidden />
                {t("dataImportDropFile")}
              </Button>
            )}
          </div>
          {file?.name.toLowerCase().endsWith(".csv") && selectedSheets.length > 1 ? (
            <div className="max-w-sm space-y-2">
              <p className="text-sm font-medium text-foreground">{t("dataImportCsvTarget")}</p>
              <PopoverSelect
                ariaLabel={t("dataImportCsvTarget")}
                className="w-full"
                value={selectedSheets.includes(csvSheet) ? csvSheet : selectedSheets[0]}
                onValueChange={setCsvSheet}
                options={selectedSheets.map((key) => ({ value: key, label: t(`dataImportSheet_${key}`) }))}
              />
            </div>
          ) : null}
          <WizardFooter sticky>
            <span />
            {file && selectedSheets.length > 0 && !busy ? (
              <Button type="button" onClick={() => void uploadFile()}>
                {t("dataImportUpload")}
              </Button>
            ) : (
              <Button type="button" variant="outline" disabled>
                {t("dataImportUpload")}
              </Button>
            )}
          </WizardFooter>
        </div>
      ) : null}

      {step === 1 && upload ? (
        <div className="space-y-4">
          {(upload.unmatched || []).length > 0 ? (
            <div className="space-y-2">
              <p className="text-sm font-medium text-foreground">{t("dataImportAssignSheets")}</p>
              {(upload.unmatched || []).map((tab) => (
                <div key={tab.name} className="grid gap-2 sm:grid-cols-2">
                  <p className="text-sm text-foreground">{tab.name}</p>
                  <PopoverSelect
                    ariaLabel={tab.name}
                    className="w-full"
                    value={sheetMap[tab.name] || "skip"}
                    onValueChange={(value) => setSheetMap((current) => ({ ...current, [tab.name]: value }))}
                    options={[
                      { value: "skip", label: t("dataImportSkipSheet") },
                      ...selectedSheets.map((key) => ({ value: key, label: t(`dataImportSheet_${key}`) })),
                    ]}
                  />
                </div>
              ))}
              <Button type="button" variant="outline" disabled={busy} onClick={() => void applySheetChoices()}>
                {t("dataImportContinue")}
              </Button>
            </div>
          ) : null}
          {upload.sheets.length > 1
            ? upload.sheets.map((sheet) => (
                <label key={`include-${sheet.key}`} className="flex min-h-[var(--control-height)] items-center gap-2 text-sm text-foreground">
                  <Checkbox
                    checked={included[sheet.key] !== false}
                    onCheckedChange={(checked) => setIncluded((current) => ({ ...current, [sheet.key]: Boolean(checked) }))}
                  />
                  <span>{t("dataImportIncludeSheet", { sheet: t(`dataImportSheet_${sheet.key}`) })}</span>
                </label>
              ))
            : null}
          {upload.warnings.map((warning) => (
            <p key={`${warning.code}-${warning.sheet}`} className="text-sm text-muted">
              {t("dataImportSheetSkipped", { sheet: warning.sheet || "" })}
            </p>
          ))}
          {upload.sheets.map((sheet) => {
            const chosenFields = Object.values(mapping[sheet.key] || {}).filter((field) => field && field !== "ignore");
            const refTargets = ["member_ref", "ltf_licenseid", "wt_licenseid"];
            const needsMemberRef = (sheet.required || []).includes("member_ref");
            const mappedRefs = chosenFields.filter((field) => refTargets.includes(field));
            const missing = (sheet.required || []).filter((field) => field !== "member_ref" && !chosenFields.includes(field));
            const duplicates = chosenFields.filter((field, index) => chosenFields.indexOf(field) !== index);
            return (
            <details key={sheet.key} open className="rounded-[var(--radius-form)] border border-border p-3">
              <summary className="cursor-pointer text-sm font-medium text-foreground">{t(`dataImportSheet_${sheet.key}`)}</summary>
              <div className="mt-2 space-y-2">
              {sheet.saved ? <p className="text-sm text-muted">{t("dataImportSavedMapping", { name: sheet.saved.name })}</p> : null}
              {modes[sheet.key] === "replace" ? (
                <p className="text-sm text-destructive">{t("dataImportReplaceWarning")}</p>
              ) : null}
              {missing.length > 0 ? (
                <p className="text-sm text-destructive">{t("dataImportMissingRequired", { fields: missing.map((field) => t(`dataImportField_${field}`)).join(", ") })}</p>
              ) : null}
              {needsMemberRef && mappedRefs.length === 0 ? (
                <p className="text-sm text-destructive">{t("dataImportMissingMemberRef")}</p>
              ) : null}
              {needsMemberRef && mappedRefs.length > 1 ? (
                <p className="text-sm text-destructive">{t("dataImportMemberRefConflict")}</p>
              ) : null}
              {duplicates.length > 0 ? (
                <p className="text-sm text-destructive">{t("dataImportDuplicateTarget")}</p>
              ) : null}
              <div className="flex flex-wrap gap-2">
                <Button type="button" variant="outline" onClick={() => void loadSaved(sheet.key)}>
                  {t("dataImportSavedList")}
                </Button>
                {(savedMaps[sheet.key] || []).map((item) => (
                  <span key={item.id} className="inline-flex items-center gap-2">
                    <Button type="button" variant="outline" onClick={() => setMapping((current) => ({ ...current, [sheet.key]: item.mapping }))}>
                      {item.name}
                    </Button>
                    <Button type="button" variant="outline" onClick={() => void removeSaved(sheet.key, item.id)}>
                      {t("dataImportRemoveFile")}
                    </Button>
                  </span>
                ))}
              </div>
              <table className="app-data-table w-full text-sm">
                <thead>
                  <tr>
                    <th className="px-2 py-1 text-left font-medium">{t("dataImportSourceColumn")}</th>
                    <th className="px-2 py-1 text-left font-medium">{t("dataImportSampleValues")}</th>
                    <th className="px-2 py-1 text-left font-medium">{t("dataImportTargetField")}</th>
                  </tr>
                </thead>
                <tbody>
              {sheet.headers.map((header) => (
                <tr key={header}>
                  <td className="px-2 py-1 align-top">{header}</td>
                  <td className="px-2 py-1 align-top text-muted">{(sheet.samples?.[header] || []).filter(Boolean).join(" · ")}</td>
                  <td className="px-2 py-1 align-top">
                  <PopoverSelect
                    ariaLabel={header}
                    className="w-full"
                    value={mapping[sheet.key]?.[header] || "ignore"}
                    onValueChange={(value) =>
                      setMapping((current) => ({
                        ...current,
                        [sheet.key]: { ...current[sheet.key], [header]: value },
                      }))
                    }
                    options={[
                      { value: "ignore", label: t("dataImportIgnore") },
                      ...sheet.fields.map((field) => ({
                        value: field,
                        label: `${t(`dataImportField_${field}`)}${(sheet.required || []).includes(field) || (needsMemberRef && refTargets.includes(field)) ? " *" : ""}`,
                      })),
                    ]}
                  />
                  </td>
                </tr>
              ))}
                </tbody>
              </table>
              </div>
            </details>
            );
          })}
          {needsDateFormat(upload) ? (
            <div className="max-w-sm space-y-2">
              <p className="text-sm font-medium text-foreground">{t("dataImportDateFormat")}</p>
              <PopoverSelect
                ariaLabel={t("dataImportDateFormat")}
                className="w-full"
                value={dateFormat || "DD/MM/YYYY"}
                onValueChange={setDateFormat}
                options={[
                  { value: "DD/MM/YYYY", label: "DD/MM/YYYY" },
                  { value: "MM/DD/YYYY", label: "MM/DD/YYYY" },
                  { value: "DD-MM-YYYY", label: "DD-MM-YYYY" },
                  { value: "DD.MM.YYYY", label: "DD.MM.YYYY" },
                  { value: "YYYY-MM-DD", label: "YYYY-MM-DD" },
                ]}
              />
            </div>
          ) : null}
          {upload.sheets
            .filter((sheet) => HOUSEHOLD_SHEETS.includes(sheet.key))
            .map((sheet) => (
              <fieldset key={sheet.key} className="space-y-2">
                <legend className="text-sm font-medium text-foreground">{t(`dataImportSheet_${sheet.key}`)}</legend>
                <label className="flex min-h-[var(--control-height)] items-center gap-2 text-sm text-foreground">
                  <input
                    type="radio"
                    name={`import-mode-${sheet.key}`}
                    checked={(modes[sheet.key] ?? "add") === "add"}
                    onChange={() => setModes((current) => ({ ...current, [sheet.key]: "add" }))}
                  />
                  {t("dataImportAddUpdate")}
                </label>
                <label className="flex min-h-[var(--control-height)] items-center gap-2 text-sm text-foreground">
                  <input
                    type="radio"
                    name={`import-mode-${sheet.key}`}
                    checked={modes[sheet.key] === "replace"}
                    onChange={() => setModes((current) => ({ ...current, [sheet.key]: "replace" }))}
                  />
                  {t("dataImportReplace")}
                </label>
              </fieldset>
            ))}
          <div className="max-w-sm space-y-2">
            <Label htmlFor={`${fieldId}-mapping`}>{t("dataImportMappingName")}</Label>
            <Input id={`${fieldId}-mapping`} value={mappingName} onChange={(event) => setMappingName(event.target.value)} />
          </div>
          {upload.sheets.map((sheet) => (
            <Button
              key={`save-${sheet.key}`}
              type="button"
              variant="outline"
              className="w-full sm:w-auto"
              disabled={!mappingName.trim() || busy}
              onClick={() => void remember(sheet)}
            >
              {t("dataImportSaveMapping")} · {t(`dataImportSheet_${sheet.key}`)}
            </Button>
          ))}
          <div className="flex flex-col gap-2 sm:flex-row">
            <Button type="button" variant="outline" className="w-full sm:w-auto" onClick={() => go(0)}>
              {t("dataImportBack")}
            </Button>
            {(upload.unmatched || []).length > 0 || busy ? (
              <Button type="button" variant="outline" disabled>
                {t("dataImportCheck")}
              </Button>
            ) : (
              <Button type="button" className="w-full sm:w-auto" onClick={() => void runCheck(false)}>
                {t("dataImportCheck")}
              </Button>
            )}
          </div>
        </div>
      ) : null}

      {step === 2 && report ? (
        <div className="space-y-3">
          {report.truncated ? <p className="text-sm text-foreground">{t("dataImportPreviewTruncated")}</p> : null}
          <p className="text-sm text-foreground">
            {t("dataImportReviewCounts", {
              create: report.counts.create,
              update: report.counts.update,
              skip: report.counts.skip,
              errors: report.counts.error,
              remove: report.counts.remove ?? 0,
            })}
          </p>
          {report.rows.some((row) => isListedDuplicate(row)) ? (
            <div className="flex flex-col gap-2 sm:flex-row">
              <Button type="button" variant="outline" onClick={() => applyAll("update")}>
                {t("dataImportApplyUpdate")}
              </Button>
              <Button type="button" variant="outline" onClick={() => applyAll("skip")}>
                {t("dataImportApplySkip")}
              </Button>
            </div>
          ) : null}
          <ClubImportPreview
            rows={report.rows}
            actions={actions}
            onAction={(key, value) => setActions((current) => ({ ...current, [key]: value }))}
            onAddressChoice={(key, value) => {
              setActions((current) => {
                const next = { ...current, [key]: value };
                void runCheckWith(next);
                return next;
              });
            }}
          />
          {report.counts.error > 0 ? (
            <div className="space-y-2">
              <Button type="button" variant="outline" onClick={() => downloadErrorReport(report)}>
                {t("dataImportDownloadErrors")}
              </Button>
              <label className="flex min-h-[var(--control-height)] items-center gap-2 text-sm text-foreground">
                <Checkbox checked={skipErrors} onCheckedChange={(checked) => setSkipErrors(Boolean(checked))} />
                <span>{t("dataImportSkipErrors", { count: report.counts.error })}</span>
              </label>
            </div>
          ) : null}
          <WizardFooter sticky>
            <p className="text-sm text-muted">{t("dataImportNothingSaved")}</p>
            <div className="flex flex-wrap gap-2">
              <Button type="button" variant="outline" onClick={() => go(1)}>
                {t("dataImportBack")}
              </Button>
              {canImport(report, skipErrors) && !busy ? (
                <Button type="button" onClick={() => void startCommit()}>
                  {t("dataImportCommitRows", { count: report.counts.create + report.counts.update + (report.counts.remove ?? 0) })}
                </Button>
              ) : (
                <Button type="button" variant="outline" disabled>
                  {t("dataImportCommit")}
                </Button>
              )}
            </div>
          </WizardFooter>
        </div>
      ) : null}

      {step === 3 && report ? (
        <CommitStep
          report={report}
          grades={Boolean(upload?.sheets.some((sheet) => sheet.key === "grades"))}
          busy={busy}
          batch={batch}
          undoText={undoText}
          onUndoText={setUndoText}
          onBack={() => go(2)}
          onDuplicates={() => go(2)}
          onImport={() => void startCommit()}
          onDownload={(fileFormat) => void downloadImportResult(batch?.id || 0, fileFormat).catch(showFailure)}
          onUndo={() => void runUndo()}
          onAgain={() => {
            setUpload(null);
            setReport(null);
            setBatch(null);
            setFile(null);
            go(0);
          }}
        />
      ) : null}
      </section>
    </div>
  );
}

function CommitStep({
  report,
  grades,
  busy,
  batch,
  undoText,
  onUndoText,
  onBack,
  onDuplicates,
  onImport,
  onDownload,
  onUndo,
  onAgain,
}: {
  report: ImportReport;
  grades: boolean;
  busy: boolean;
  batch: ImportBatch | null;
  undoText: string;
  onUndoText: (value: string) => void;
  onBack: () => void;
  onDuplicates: () => void;
  onImport: () => void;
  onDownload: (fileFormat: "csv" | "json") => void;
  onUndo: () => void;
  onAgain: () => void;
}) {
  const t = useTranslations("ClubAdmin");
  const workable = report.counts.create + report.counts.update + (report.counts.remove ?? 0);
  const ready = report.counts.error === 0 && workable > 0;
  const running = batch != null && (batch.status === "queued" || batch.status === "running");
  return (
    <div className="space-y-3">
      {grades ? <p className="text-sm text-muted">{t("dataImportGradesNotice")}</p> : null}
      {running ? (
        <div className="space-y-2">
          <p className="text-sm text-muted" role="status">
            {t("dataImportProgress", { done: batch.rows_done, total: batch.rows_total })}
          </p>
          <div className="h-2 overflow-hidden rounded-[var(--radius-chip)] bg-secondary">
            <div
              className="h-2 bg-primary"
              style={{ width: `${batch.rows_total ? Math.round((batch.rows_done / batch.rows_total) * 100) : 0}%` }}
            />
          </div>
        </div>
      ) : null}
      {batch?.status === "succeeded" ? (
        <div className="space-y-3">
          <div
            className={`rounded-[var(--radius-form)] border px-3 py-2 text-sm ${(batch.counts.errors || 0) > 0 ? "banner-warning" : "banner-success"}`}
            role="status"
          >
            <p className="flex items-center gap-2 font-medium">
              <Check aria-hidden className="size-4" />
              {(batch.counts.errors || 0) > 0 ? t("dataImportFinishedPartial") : t("dataImportFinished")}
            </p>
            <p>
              {t("dataImportResultCounts", {
                created: batch.counts.created || 0,
                updated: batch.counts.updated || 0,
                skipped: batch.counts.skipped || 0,
                errors: batch.counts.errors || 0,
              })}
            </p>
          </div>
          <div className="flex flex-col gap-2 sm:flex-row">
            <Button type="button" variant="outline" className="w-full sm:w-auto" onClick={() => onDownload("csv")}>
              <Download aria-hidden />
              {t("dataImportDownloadCsv")}
            </Button>
            <Button type="button" variant="outline" className="w-full sm:w-auto" onClick={() => onDownload("json")}>
              <Download aria-hidden />
              {t("dataImportDownloadJson")}
            </Button>
          </div>
          {batch.undo_open ? (
            <div className="space-y-2">
              <Label htmlFor="import-undo">{t("dataImportUndoHint", { id: batch.id })}</Label>
              <Input id="import-undo" value={undoText} onChange={(event) => onUndoText(event.target.value)} />
              <Button type="button" variant="outline" className="w-full sm:w-auto" disabled={busy} onClick={onUndo}>
                {t("dataImportUndo")}
              </Button>
            </div>
          ) : null}
          {batch.undone ? <p className="text-sm text-foreground">{t("dataImportUndone")}</p> : null}
          <Button type="button" variant="outline" onClick={onAgain}>
            {t("dataImportAnother")}
          </Button>
        </div>
      ) : null}
      {batch == null ? (
        <div className="space-y-3">
          <p className="text-sm text-foreground">
            {t("dataImportDryRunCounts", {
              create: report.counts.create,
              update: report.counts.update,
              skip: report.counts.skip,
            })}
          </p>
          {!ready ? (
            <div className="space-y-2">
              <p className="text-sm text-destructive">
                {report.counts.error > 0 ? t("dataImportError_fix_errors") : t("dataImportNothingToImport")}
              </p>
              {report.counts.error === 0 ? (
                <Button type="button" variant="outline" className="w-full sm:w-auto" onClick={onDuplicates}>
                  {t("dataImportBackToDuplicates")}
                </Button>
              ) : null}
            </div>
          ) : null}
          <div className="flex flex-col gap-2 sm:flex-row">
            <Button type="button" variant="outline" className="w-full sm:w-auto" onClick={onBack}>
              {t("dataImportBack")}
            </Button>
            {ready && !busy ? (
              <Button type="button" className="w-full sm:w-auto" onClick={onImport}>
                {t("dataImportCommit")}
              </Button>
            ) : (
              <Button type="button" variant="outline" disabled>
                {t("dataImportCommit")}
              </Button>
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}

function needsDateFormat(upload: ImportUpload) {
  return upload.sheets.some((sheet) =>
    Object.values(sheet.samples || {}).some((values) =>
      values.some((value) => {
        const match = /^(\d{1,2})[/-](\d{1,2})[/-]\d{4}$/.exec(value.trim());
        return Boolean(match && Number(match[1]) <= 12 && Number(match[2]) <= 12 && match[1] !== match[2]);
      }),
    ),
  );
}

function canImport(report: ImportReport, skipErrors: boolean) {
  const workable = report.counts.create + report.counts.update + (report.counts.remove ?? 0);
  return workable > 0 && (report.counts.error === 0 || skipErrors);
}

function downloadErrorReport(report: ImportReport) {
  const rows = report.error_rows || report.rows.filter((row) => row.status === "error");
  const lines = ["sheet,line,issues", ...rows.map((row) => `${row.sheet},${row.line},"${(row.codes || []).join(" ")}"`)];
  const blob = new Blob([lines.join("\n")], { type: "text/csv" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "import-errors.csv";
  anchor.click();
  URL.revokeObjectURL(url);
}
