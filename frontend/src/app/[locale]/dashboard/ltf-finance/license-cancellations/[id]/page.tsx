"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useLocale, useTranslations } from "next-intl";
import { useParams, useRouter, useSearchParams } from "next/navigation";

import { EmptyState } from "@/components/club-admin/empty-state";
import { EntityTable } from "@/components/club-admin/entity-table";
import { LtfFinanceLayout } from "@/components/ltf-finance/ltf-finance-layout";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { ActionNotices, FormPanel } from "@/components/ui/list-page-chrome";
import { StatusBadge } from "@/components/ui/status-badge";
import { formatDisplayDate } from "@/lib/date-display";
import {
  approveLicenseCancellation,
  declineLicenseCancellation,
  getLicenseCancellation,
  type LicenseCancellationRequest,
} from "@/lib/license-cancellation-api";

function listHref(locale: string, status: string | null, rowStatus?: string) {
  const tab = status === "approved" || status === "declined" || status === "all" ? status : rowStatus;
  const suffix =
    tab === "approved" || tab === "declined" || tab === "all" ? `?status=${tab}` : "";
  return `/${locale}/dashboard/ltf-finance/license-cancellations${suffix}`;
}

export default function LicenseCancellationDetailPage() {
  const t = useTranslations("LtfFinance");
  const common = useTranslations("Common");
  const locale = useLocale();
  const router = useRouter();
  const params = useParams();
  const searchParams = useSearchParams();
  const requestId = useMemo(() => {
    const raw = params?.id;
    return Number(Array.isArray(raw) ? raw[0] : raw);
  }, [params]);
  const [row, setRow] = useState<LicenseCancellationRequest | null>(null);
  const [selectedLineIds, setSelectedLineIds] = useState<number[]>([]);
  const [declineReason, setDeclineReason] = useState("");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [isLoading, setIsLoading] = useState(true);

  const load = useCallback(async () => {
    if (!requestId || Number.isNaN(requestId)) {
      setErrorMessage(t("cancellationLoadError"));
      setIsLoading(false);
      return;
    }
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const payload = await getLicenseCancellation(requestId);
      setRow(payload);
      setSelectedLineIds(payload.lines.filter((line) => line.status === "pending").map((line) => line.id));
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("cancellationLoadError"));
    } finally {
      setIsLoading(false);
    }
  }, [requestId, t]);

  useEffect(() => {
    void load();
  }, [load]);

  const approve = async () => {
    if (!row) {
      return;
    }
    setBusy(true);
    setErrorMessage(null);
    try {
      const updated = await approveLicenseCancellation(row.id, selectedLineIds);
      setRow(updated);
      setSuccessMessage(t("cancellationApprovedMessage", { credit: updated.credit_number }));
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("cancellationApproveError"));
    } finally {
      setBusy(false);
    }
  };

  const decline = async () => {
    if (!row) {
      return;
    }
    if (!declineReason.trim()) {
      setErrorMessage(t("cancellationDeclineReasonRequired"));
      return;
    }
    setBusy(true);
    setErrorMessage(null);
    try {
      const updated = await declineLicenseCancellation(row.id, declineReason.trim());
      setRow(updated);
      setSuccessMessage(t("cancellationDeclinedMessage"));
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("cancellationDeclineError"));
    } finally {
      setBusy(false);
    }
  };

  const backHref = listHref(locale, searchParams.get("status"), row?.status);

  if (isLoading) {
    return (
      <LtfFinanceLayout title={t("cancellationDetailTitle")} subtitle={t("cancellationQueueSubtitle")}>
        <EmptyState title={t("loadingTitle")} description={t("loadingSubtitle")} loading />
      </LtfFinanceLayout>
    );
  }

  if (!row) {
    return (
      <LtfFinanceLayout title={t("cancellationDetailTitle")} subtitle={t("cancellationQueueSubtitle")}>
        <EmptyState title={t("cancellationLoadError")} description={errorMessage ?? ""} />
      </LtfFinanceLayout>
    );
  }

  const pending = row.status === "pending";
  const statusLabel =
    row.status === "approved"
      ? t("cancellationStatusApproved")
      : row.status === "declined"
        ? t("cancellationStatusDeclined")
        : common("cancellationRequestedBadge");

  return (
    <LtfFinanceLayout title={t("cancellationDetailTitle")} subtitle={t("cancellationQueueSubtitle")}>
      <div className="flex flex-wrap gap-2">
        <Button asChild variant="outline">
          <Link href={backHref}>{t("cancellationBackToQueue")}</Link>
        </Button>
        <Button asChild variant="outline">
          <Link href={`/${locale}/dashboard/ltf-finance/invoices/${row.invoice_id}`}>{row.invoice_number}</Link>
        </Button>
        {row.credit_note_id ? (
          <Button asChild variant="outline">
            <Link href={`/${locale}/dashboard/ltf-finance/credit-notes?id=${row.credit_note_id}`}>
              {row.credit_number}
            </Link>
          </Button>
        ) : null}
      </div>
      <ActionNotices
        error={errorMessage}
        success={successMessage}
        onDismiss={() => {
          setErrorMessage(null);
          setSuccessMessage(null);
        }}
      />
      <FormPanel>
        <div className="grid gap-4 text-sm text-foreground md:grid-cols-2">
          <div>
            <p className="text-xs text-muted">{t("invoiceNumberLabel")}</p>
            <p className="font-medium">{row.invoice_number}</p>
          </div>
          <div>
            <p className="text-xs text-muted">{t("statusLabel")}</p>
            <StatusBadge
              label={statusLabel}
              tone={pending ? "warning" : row.status === "approved" ? "success" : "neutral"}
            />
          </div>
          <div>
            <p className="text-xs text-muted">{t("clubLabel")}</p>
            <p className="font-medium">{row.club_name}</p>
          </div>
          <div>
            <p className="text-xs text-muted">{t("cancellationRequesterLabel")}</p>
            <p className="font-medium">
              {row.requester_name} ·{" "}
              {row.requester_desk === "club_admin" ? t("cancellationRequesterClub") : t("cancellationRequesterLtf")}
            </p>
          </div>
          <div>
            <p className="text-xs text-muted">{t("totalLabel")}</p>
            <p className="font-medium">
              {row.total} {row.currency}
            </p>
          </div>
          <div>
            <p className="text-xs text-muted">{common("cancellationReasonLabel")}</p>
            <p className="font-medium">{row.reason}</p>
          </div>
          {row.resolved_at ? (
            <div>
              <p className="text-xs text-muted">{t("cancellationResolvedOnLabel")}</p>
              <p className="font-medium">{formatDisplayDate(row.resolved_at)}</p>
            </div>
          ) : null}
          {row.resolved_by_name ? (
            <div>
              <p className="text-xs text-muted">{t("cancellationResolvedByLabel")}</p>
              <p className="font-medium">{row.resolved_by_name}</p>
            </div>
          ) : null}
          {row.status === "declined" && row.decline_reason ? (
            <div>
              <p className="text-xs text-muted">{t("cancellationDeclineReasonLabel")}</p>
              <p className="font-medium">{row.decline_reason}</p>
            </div>
          ) : null}
        </div>
      </FormPanel>
      <EntityTable
        columns={[
          ...(pending
            ? [
                {
                  key: "select",
                  header: common("selectAllLabel"),
                  render: (line: LicenseCancellationRequest["lines"][number]) => (
                    <Checkbox
                      aria-label={common("selectRowLabel")}
                      checked={selectedLineIds.includes(line.id)}
                      onCheckedChange={() =>
                        setSelectedLineIds((current) =>
                          current.includes(line.id)
                            ? current.filter((id) => id !== line.id)
                            : [...current, line.id],
                        )
                      }
                    />
                  ),
                },
              ]
            : []),
          { key: "member_name", header: common("fullNameLabel") },
          { key: "license_label", header: t("licenseTypeLabel") },
          {
            key: "amount",
            header: t("totalLabel"),
            render: (line: LicenseCancellationRequest["lines"][number]) => `${line.amount} ${row.currency}`,
          },
          { key: "status", header: t("statusLabel") },
        ]}
        rows={row.lines}
      />
      {pending ? (
        <FormPanel>
          <div className="flex flex-wrap gap-2">
            <Button type="button" write disabled={busy || selectedLineIds.length === 0} onClick={() => void approve()}>
              {t("cancellationApproveAction")}
            </Button>
          </div>
          <div className="mt-3 space-y-2">
            <Label htmlFor="cancellation-decline-reason" required>
              {t("cancellationDeclineReasonLabel")}
            </Label>
            <textarea
              id="cancellation-decline-reason"
              value={declineReason}
              onChange={(event) => setDeclineReason(event.target.value)}
              className="min-h-20 w-full rounded-[var(--radius-form)] border border-border bg-[var(--field-background)] px-3 py-2 text-sm text-foreground"
            />
            <Button type="button" variant="outline" disabled={busy} onClick={() => void decline()}>
              {t("cancellationDeclineAction")}
            </Button>
          </div>
        </FormPanel>
      ) : (
        <FormPanel>
          <p className="text-sm text-foreground">{t("cancellationResolvedHint")}</p>
          <Button type="button" variant="outline" className="mt-3" onClick={() => router.push(backHref)}>
            {t("cancellationBackToQueue")}
          </Button>
        </FormPanel>
      )}
    </LtfFinanceLayout>
  );
}
