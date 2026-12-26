"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import { EntityTable } from "@/components/club-admin/entity-table";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Modal } from "@/components/ui/modal";
import { ActionNotices } from "@/components/ui/list-page-chrome";
import {
  createLicenseCancellation,
  previewLicenseCancellation,
  type LicenseCancellationPreview,
} from "@/lib/license-cancellation-api";

type LicenseCancellationModalProps = {
  isOpen: boolean;
  licenseIds: number[];
  onClose: () => void;
  onCompleted: (message: string) => void;
};

export function LicenseCancellationModal({
  isOpen,
  licenseIds,
  onClose,
  onCompleted,
}: LicenseCancellationModalProps) {
  const t = useTranslations("Common");
  const [preview, setPreview] = useState<LicenseCancellationPreview | null>(null);
  const [reason, setReason] = useState("");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!isOpen || licenseIds.length === 0) {
      setPreview(null);
      setReason("");
      setErrorMessage(null);
      return;
    }
    let cancelled = false;
    setBusy(true);
    previewLicenseCancellation(licenseIds)
      .then((payload) => {
        if (!cancelled) {
          setPreview(payload);
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setErrorMessage(error instanceof Error ? error.message : t("cancellationPreviewError"));
        }
      })
      .finally(() => {
        if (!cancelled) {
          setBusy(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [isOpen, licenseIds, t]);

  const submit = async (approveNow: boolean) => {
    if (!reason.trim()) {
      setErrorMessage(t("cancellationReasonRequired"));
      return;
    }
    setBusy(true);
    setErrorMessage(null);
    try {
      const result = await createLicenseCancellation({
        licenseIds,
        reason: reason.trim(),
        approveNow,
      });
      const approved = result.requests.every((row) => row.status === "approved");
      onCompleted(approved ? t("cancellationApprovedNow") : t("cancellationQueued"));
      onClose();
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("cancellationSubmitError"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      title={t("cancellationRequestTitle")}
      description={t("cancellationRequestHint")}
      isOpen={isOpen}
      onClose={onClose}
      wide
    >
      <ActionNotices error={errorMessage} onDismiss={() => setErrorMessage(null)} />
      {preview?.groups.map((group) => (
        <section key={group.invoice_id} className="mb-3 space-y-2">
          <p className="text-sm font-medium text-foreground">
            {t("cancellationInvoiceGroup", {
              invoice: group.invoice_number,
              status: group.invoice_status,
              club: group.club_name,
              total: `${group.total} ${group.currency}`,
            })}
          </p>
          <EntityTable
            embedded
            columns={[
              { key: "member_name", header: t("fullNameLabel") },
              { key: "license_label", header: t("itemLicense") },
              { key: "amount", header: t("cancellationAmountLabel") },
            ]}
            rows={group.lines.map((line) => ({ ...line, id: line.license_id }))}
          />
        </section>
      ))}
      <div className="space-y-2">
        <Label htmlFor="license-cancellation-reason" required>
          {t("cancellationReasonLabel")}
        </Label>
        <textarea
          id="license-cancellation-reason"
          value={reason}
          onChange={(event) => setReason(event.target.value)}
          className="min-h-20 w-full rounded-[var(--radius-form)] border border-border bg-[var(--field-background)] px-3 py-2 text-sm text-foreground"
        />
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        <Button type="button" write disabled={busy || !preview} onClick={() => void submit(false)}>
          {t("cancellationSendToFinance")}
        </Button>
        {preview?.can_approve_now ? (
          <Button type="button" write variant="outline" disabled={busy} onClick={() => void submit(true)}>
            {t("cancellationApproveNow")}
          </Button>
        ) : null}
        <Button type="button" variant="outline" onClick={onClose}>
          {t("deleteCancelButton")}
        </Button>
      </div>
    </Modal>
  );
}
