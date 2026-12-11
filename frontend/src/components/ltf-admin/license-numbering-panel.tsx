"use client";

import { useCallback, useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { ActionNotices, FormPanel } from "@/components/ui/list-page-chrome";
import { LoadingCard } from "@/components/ui/loading-card";
import { Modal } from "@/components/ui/modal";
import {
  type LtfLicensePrefixRewritePreview,
  applyLtfLicensePrefixRewrite,
  getFederationProfile,
  getLtfLicensePrefixRewritePreview,
  updateFederationProfile,
} from "@/lib/ltf-admin-api";

export function LicenseNumberingPanel() {
  const t = useTranslations("LtfAdmin");
  const [rewriteOnImport, setRewriteOnImport] = useState(false);
  const [savedRewriteOnImport, setSavedRewriteOnImport] = useState(false);
  const [rewritePreview, setRewritePreview] = useState<LtfLicensePrefixRewritePreview | null>(null);
  const [isLoadingRewritePreview, setIsLoadingRewritePreview] = useState(true);
  const [isSavingRewrite, setIsSavingRewrite] = useState(false);
  const [isApplyingRewrite, setIsApplyingRewrite] = useState(false);
  const [isRewriteConfirmOpen, setIsRewriteConfirmOpen] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [importRewriteError, setImportRewriteError] = useState<string | null>(null);
  const [importRewriteSuccess, setImportRewriteSuccess] = useState<string | null>(null);

  const load = useCallback(async () => {
    setIsLoadingRewritePreview(true);
    setErrorMessage(null);
    try {
      const [profile, preview] = await Promise.all([
        getFederationProfile(),
        getLtfLicensePrefixRewritePreview(),
      ]);
      const enabled = Boolean(profile.rewrite_lux_prefix_on_member_import);
      setRewriteOnImport(enabled);
      setSavedRewriteOnImport(enabled);
      setRewritePreview(preview);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("existingPrefixRewriteLoadError"));
    } finally {
      setIsLoadingRewritePreview(false);
    }
  }, [t]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleSaveImportRewrite = async () => {
    setImportRewriteError(null);
    setImportRewriteSuccess(null);
    setIsSavingRewrite(true);
    try {
      await updateFederationProfile({ rewrite_lux_prefix_on_member_import: rewriteOnImport });
      setSavedRewriteOnImport(rewriteOnImport);
      setImportRewriteSuccess(t("importPrefixRewriteSaved"));
    } catch (error) {
      setImportRewriteError(error instanceof Error ? error.message : t("federationSettingsSaveError"));
    } finally {
      setIsSavingRewrite(false);
    }
  };

  const handleApplyExistingRewrite = async () => {
    setErrorMessage(null);
    setSuccessMessage(null);
    setIsApplyingRewrite(true);
    try {
      const result = await applyLtfLicensePrefixRewrite();
      setRewritePreview(result);
      setIsRewriteConfirmOpen(false);
      setSuccessMessage(
        t("existingPrefixRewriteSuccess", {
          rewritten: result.rewritten,
          skipped: result.conflict_count,
        }),
      );
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("existingPrefixRewriteError"));
    } finally {
      setIsApplyingRewrite(false);
    }
  };

  const importReady = rewriteOnImport !== savedRewriteOnImport;

  return (
    <div className="space-y-3">
      <ActionNotices
        error={errorMessage || importRewriteError}
        success={successMessage || importRewriteSuccess}
        onDismiss={() => {
          setErrorMessage(null);
          setSuccessMessage(null);
          setImportRewriteError(null);
          setImportRewriteSuccess(null);
        }}
      />
      <FormPanel className="space-y-3">
        <h2 className="text-section text-foreground">{t("importPrefixRewriteTitle")}</h2>
        <p className="text-sm text-muted">{t("importPrefixRewriteHint")}</p>
        <label className="flex items-start gap-2 text-sm text-foreground">
          <Checkbox
            checked={rewriteOnImport}
            onCheckedChange={(checked) => {
              setRewriteOnImport(checked === true);
              setImportRewriteSuccess(null);
              setImportRewriteError(null);
            }}
          />
          <span>{t("importPrefixRewriteLabel")}</span>
        </label>
        <Button type="button" variant={importReady ? "primary" : "outline"} onClick={() => void handleSaveImportRewrite()} disabled={isSavingRewrite}>
          {isSavingRewrite ? t("savingAction") : t("saveImportPrefixRewrite")}
        </Button>
      </FormPanel>
      <FormPanel className="space-y-3">
        <h2 className="text-section text-foreground">{t("existingPrefixRewriteTitle")}</h2>
        <p className="text-sm text-muted">{t("existingPrefixRewriteSubtitle")}</p>
        {isLoadingRewritePreview ? (
          <LoadingCard title={t("loadingTitle")} description={t("loadingSubtitle")} />
        ) : rewritePreview ? (
          <p className="text-sm text-foreground">
            {t("existingPrefixRewritePreview", {
              count: rewritePreview.candidate_count,
              conflicts: rewritePreview.conflict_count,
            })}
          </p>
        ) : null}
        {rewritePreview && rewritePreview.candidate_count > 0 ? (
          <Button type="button" variant="outline" disabled={isApplyingRewrite} onClick={() => setIsRewriteConfirmOpen(true)}>
            {t("existingPrefixRewriteAction")}
          </Button>
        ) : null}
      </FormPanel>
      <Modal title={t("existingPrefixRewriteAction")} isOpen={isRewriteConfirmOpen} onClose={() => setIsRewriteConfirmOpen(false)}>
        <p className="text-sm text-muted">
          {t("existingPrefixRewriteConfirm", { count: rewritePreview?.candidate_count ?? 0 })}
        </p>
        <div className="mt-3 flex flex-wrap justify-end gap-2">
          <Button variant="outline" onClick={() => setIsRewriteConfirmOpen(false)}>
            {t("existingPrefixRewriteCancel")}
          </Button>
          <Button onClick={() => void handleApplyExistingRewrite()} disabled={isApplyingRewrite}>
            {isApplyingRewrite ? t("savingAction") : t("existingPrefixRewriteAction")}
          </Button>
        </div>
      </Modal>
    </div>
  );
}
