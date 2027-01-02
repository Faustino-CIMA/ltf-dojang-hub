"use client";

import { LicenseStatusMark } from "@/components/licenses/license-status-mark";
import { PublishedLicenseCardPreview } from "@/components/member/published-license-card-preview";
import { InfoHint } from "@/components/ui/info-hint";
import { StatusBadge } from "@/components/ui/status-badge";

export type CurrentLicense = {
  id: number;
  year: number;
  status: string;
  display_status?: string | null;
  scheduled_activation_date?: string | null;
  license_type: number;
  license_type_name: string;
  under_investigation?: boolean;
  sanction_until?: string | null;
  sanction_open_ended?: boolean;
};

type CurrentLicensesPanelProps = {
  memberId?: number;
  licenses: CurrentLicense[];
  title: string;
  subtitle: string;
  emptyLabel: string;
  pendingHint: string;
  yearLabel: string;
  typeLabel: string;
  statusLabel: string;
  pendingLabel: string;
  activeLabel: string;
  expiredLabel: string;
  revokedLabel: string;
  suspendedLabel?: string;
  cardPreviewTitle: string;
  cardPreviewFrontLabel: string;
  cardPreviewBackLabel: string;
  cardPreviewUnavailable: string;
  photoWaitingLabel?: string;
  photoWaitingNote?: string;
  photoWaitingInfoLabel?: string;
};

function statusTone(status: string): "success" | "warning" | "neutral" | "danger" {
  if (status === "active") {
    return "success";
  }
  if (status === "pending") {
    return "warning";
  }
  if (status === "revoked" || status === "suspended") {
    return "danger";
  }
  return "neutral";
}

function statusLabelFor(
  status: string,
  labels: Pick<
    CurrentLicensesPanelProps,
    "pendingLabel" | "activeLabel" | "expiredLabel" | "revokedLabel" | "suspendedLabel"
  >
) {
  if (status === "pending") {
    return labels.pendingLabel;
  }
  if (status === "active") {
    return labels.activeLabel;
  }
  if (status === "expired") {
    return labels.expiredLabel;
  }
  if (status === "revoked") {
    return labels.revokedLabel;
  }
  if (status === "suspended") {
    return labels.suspendedLabel || status;
  }
  return status;
}

export function CurrentLicensesPanel({
  memberId,
  licenses,
  title,
  subtitle,
  emptyLabel,
  pendingHint,
  yearLabel,
  typeLabel,
  statusLabel,
  pendingLabel,
  activeLabel,
  expiredLabel,
  revokedLabel,
  suspendedLabel,
  cardPreviewTitle,
  cardPreviewFrontLabel,
  cardPreviewBackLabel,
  cardPreviewUnavailable,
  photoWaitingLabel,
  photoWaitingNote,
  photoWaitingInfoLabel,
}: CurrentLicensesPanelProps) {
  const hasPending = licenses.some(
    (license) => license.status === "pending" && license.display_status !== "scheduled",
  );
  const previewLicense =
    licenses.find((license) => license.status === "active") ?? licenses[0] ?? null;
  return (
    <section className="app-panel p-3">
      <h2 className="text-section text-foreground">{title}</h2>
      <p className="mt-1 text-sm text-muted">{subtitle}</p>
      {memberId && previewLicense ? (
        <div className="mt-3 space-y-3">
          {photoWaitingNote ? (
            <div className="space-y-2">
              <div className="flex items-center gap-2">
                <StatusBadge label={photoWaitingLabel || photoWaitingNote} tone="warning" />
                <InfoHint size="compact" ariaLabel={photoWaitingInfoLabel || photoWaitingNote}>
                  {photoWaitingNote}
                </InfoHint>
              </div>
              <p className="text-sm text-muted">{photoWaitingNote}</p>
            </div>
          ) : null}
          <PublishedLicenseCardPreview
            memberId={memberId}
            licenseId={previewLicense.id}
            title={cardPreviewTitle}
            frontLabel={cardPreviewFrontLabel}
            backLabel={cardPreviewBackLabel}
            unavailableLabel={cardPreviewUnavailable}
          />
        </div>
      ) : null}
      {licenses.length === 0 ? (
        <p className="mt-3 text-sm text-muted">{emptyLabel}</p>
      ) : (
        <div className="mt-3 overflow-x-auto">
          <table className="app-data-table min-w-full text-left text-sm">
            <thead className="border-b border-border bg-secondary/70 text-xs uppercase tracking-wide text-muted">
              <tr>
                <th className="px-[var(--control-padding-x)] py-1 font-medium">{yearLabel}</th>
                <th className="px-[var(--control-padding-x)] py-1 font-medium">{typeLabel}</th>
                <th className="px-[var(--control-padding-x)] py-1 font-medium">{statusLabel}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border/80">
              {licenses.map((license) => (
                <tr key={license.id} className="h-[var(--table-row-height)] text-foreground">
                  <td className="px-[var(--control-padding-x)] py-1">{license.year}</td>
                  <td className="px-[var(--control-padding-x)] py-1">{license.license_type_name}</td>
                  <td className="px-[var(--control-padding-x)] py-1">
                    <LicenseStatusMark
                      status={license.status}
                      displayStatus={license.display_status}
                      scheduledOn={license.scheduled_activation_date}
                      label={statusLabelFor(license.status, {
                        pendingLabel,
                        activeLabel,
                        expiredLabel,
                        revokedLabel,
                        suspendedLabel,
                      })}
                      tone={statusTone(license.status)}
                      underInvestigation={Boolean(license.under_investigation)}
                      sanctionUntil={license.sanction_until}
                      sanctionOpenEnded={license.sanction_open_ended}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {hasPending ? <p className="mt-3 text-sm text-muted">{pendingHint}</p> : null}
    </section>
  );
}
