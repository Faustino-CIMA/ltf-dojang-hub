"use client";

import { useEffect, useState } from "react";
import { Check, Download, Undo2 } from "lucide-react";
import { useTranslations } from "next-intl";

import { EmptyState } from "@/components/club-admin/empty-state";
import { Button } from "@/components/ui/button";
import { LoadingCard } from "@/components/ui/loading-card";
import { Modal } from "@/components/ui/modal";
import { PageNotice } from "@/components/ui/list-page-chrome";
import { StatusBadge } from "@/components/ui/status-badge";
import { UnderlineTabs } from "@/components/ui/underline-tabs";
import { formatDisplayDate } from "@/lib/date-display";
import {
  approveEnrolment,
  downloadEnrolmentPdf,
  listEnrolmentDocuments,
  withdrawEnrolment,
  type EnrolmentDocumentList,
  type EnrolmentDocumentRow,
  type EnrolmentPersonRow,
} from "@/lib/clubmgmt-api";
import { formatFullName } from "@/lib/person-name";

const KNOWN_ERRORS = new Set([
  "fernet_missing",
  "not_pending",
  "not_adult",
  "pdf_unavailable",
  "not_approved",
  "not_allowed",
  "not_found",
]);

export function enrolmentErrorKey(code: string): string {
  switch (code) {
    case "fernet_missing":
      return "documentsErrorFernet";
    case "not_pending":
      return "documentsErrorNotPending";
    case "not_adult":
      return "documentsErrorNotAdult";
    case "pdf_unavailable":
      return "documentsErrorPdf";
    case "not_approved":
      return "documentsErrorNotApproved";
    case "not_allowed":
      return "documentsErrorNotAllowed";
    case "not_found":
      return "documentsErrorNotFound";
    default:
      return "documentsErrorGeneric";
  }
}

function errorCodeOf(error: unknown, fallback: string) {
  const code = error instanceof Error ? error.message : "";
  return KNOWN_ERRORS.has(code) ? code : fallback;
}

function personName(row: EnrolmentPersonRow) {
  return formatFullName({ last_name: row.last_name, first_name: row.first_name });
}

export function EnrolmentDocuments({ clubId }: { clubId: number }) {
  const t = useTranslations("ClubAdmin");
  const [list, setList] = useState<EnrolmentDocumentList | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [errorCode, setErrorCode] = useState("");
  const [notice, setNotice] = useState("");
  const [undoRow, setUndoRow] = useState<EnrolmentDocumentRow | null>(null);

  const load = async () => {
    try {
      const next = await listEnrolmentDocuments(clubId);
      setList(next);
      setErrorCode("");
    } catch (caught) {
      setList(null);
      setErrorCode(errorCodeOf(caught, "load"));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let cancelled = false;
    listEnrolmentDocuments(clubId)
      .then((next) => {
        if (cancelled) return;
        setList(next);
        setErrorCode("");
        setLoading(false);
      })
      .catch((caught: unknown) => {
        if (cancelled) return;
        setList(null);
        setErrorCode(errorCodeOf(caught, "load"));
        setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [clubId]);

  const run = async (action: () => Promise<unknown>, done: string) => {
    setBusy(true);
    setErrorCode("");
    setNotice("");
    try {
      await action();
      setNotice(done);
      await load();
    } catch (caught) {
      setErrorCode(errorCodeOf(caught, "action"));
    } finally {
      setBusy(false);
    }
  };

  const error =
    errorCode === "load"
      ? t("documentsLoadError")
      : errorCode === "action"
        ? t("documentsErrorGeneric")
        : errorCode
          ? t(enrolmentErrorKey(errorCode))
          : "";
  const pending = list?.pending ?? [];
  const enrolments = list?.enrolments ?? [];
  const canApprove = Boolean(list?.can_approve);

  return (
    <div className="space-y-3">
      {error ? <PageNotice tone="danger">{error}</PageNotice> : null}
      {notice ? <PageNotice tone="success">{notice}</PageNotice> : null}
      <p className="text-sm text-muted">{t("documentsHint")}</p>
      {loading && !list ? <LoadingCard title={t("documentsTitle")} /> : null}
      {canApprove ? (
        <section className="app-panel overflow-x-auto p-3" aria-labelledby="enrolment-pending-title">
          <h2 id="enrolment-pending-title" className="text-sm font-semibold text-foreground">
            {t("documentsPendingTitle")}
          </h2>
          {pending.length === 0 ? (
            <p className="mt-2 text-sm text-muted">{t("documentsPendingEmpty")}</p>
          ) : (
            <table className="app-data-table mt-2 min-w-[40rem] text-left text-sm">
              <thead className="border-b border-border text-xs uppercase tracking-wide text-muted">
                <tr>
                  <th className="px-[var(--control-padding-x)] py-1 font-medium" scope="col">
                    {t("documentsMember")}
                  </th>
                  <th className="px-[var(--control-padding-x)] py-1 font-medium" scope="col">
                    {t("documentsEnrolled")}
                  </th>
                  <th className="px-[var(--control-padding-x)] py-1 font-medium" scope="col">
                    <span className="sr-only">{t("documentsApprove")}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {pending.map((row) => (
                  <tr key={row.id} className="h-[var(--table-row-height)] border-b border-border">
                    <td className="px-[var(--control-padding-x)] py-1">{personName(row)}</td>
                    <td className="px-[var(--control-padding-x)] py-1">{formatDisplayDate(row.enrolled)}</td>
                    <td className="px-[var(--control-padding-x)] py-1 text-right">
                      <Button
                        type="button"
                        size="sm"
                        write
                        disabled={busy}
                        onClick={() => void run(() => approveEnrolment(clubId, row.id), t("documentsApprovedDone"))}
                      >
                        <Check aria-hidden />
                        {t("documentsApprove")}
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      ) : null}
      <section className="app-panel space-y-3 p-3">
        <UnderlineTabs
          value="enrolments"
          options={[{ value: "enrolments", label: t("documentsEnrolmentsTab") }]}
          onChange={() => undefined}
          ariaLabel={t("documentsTabsAria")}
          idPrefix="club-documents"
        />
        <div role="tabpanel" id="club-documents-panel" aria-labelledby="club-documents-enrolments">
          {list && enrolments.length === 0 ? (
            <EmptyState title={t("documentsEmpty")} description={t("documentsHint")} />
          ) : null}
          {enrolments.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="app-data-table min-w-[40rem] text-left text-sm">
                <thead className="border-b border-border text-xs uppercase tracking-wide text-muted">
                  <tr>
                    <th className="px-[var(--control-padding-x)] py-1 font-medium" scope="col">
                      {t("documentsMember")}
                    </th>
                    <th className="px-[var(--control-padding-x)] py-1 font-medium" scope="col">
                      {t("documentsEnrolled")}
                    </th>
                    <th className="px-[var(--control-padding-x)] py-1 font-medium" scope="col">
                      {t("documentsApproved")}
                    </th>
                    <th className="px-[var(--control-padding-x)] py-1 font-medium" scope="col">
                      {t("documentsFile")}
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {enrolments.map((row) => (
                    <tr key={row.id} className="h-[var(--table-row-height)] border-b border-border">
                      <td className="px-[var(--control-padding-x)] py-1">
                        <span className="inline-flex items-center gap-2">
                          {personName(row)}
                          {row.status === "withdrawn" ? (
                            <StatusBadge label={t("documentsWithdrawn")} tone="warning" />
                          ) : null}
                        </span>
                      </td>
                      <td className="px-[var(--control-padding-x)] py-1">{formatDisplayDate(row.enrolled)}</td>
                      <td className="px-[var(--control-padding-x)] py-1">{formatDisplayDate(row.approved)}</td>
                      <td className="px-[var(--control-padding-x)] py-1">
                        <span className="inline-flex flex-wrap items-center gap-2">
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            disabled={busy}
                            onClick={() =>
                              void run(() => downloadEnrolmentPdf(clubId, row.id), "")
                            }
                          >
                            <Download aria-hidden />
                            {t("documentsDownload")}
                          </Button>
                          {canApprove && row.status === "approved" ? (
                            <Button type="button" size="sm" variant="outline" write disabled={busy} onClick={() => setUndoRow(row)}>
                              <Undo2 aria-hidden />
                              {t("documentsUndo")}
                            </Button>
                          ) : null}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
        </div>
      </section>
      <Modal
        title={t("documentsUndoTitle")}
        description={t("documentsUndoBody")}
        isOpen={undoRow !== null}
        onClose={() => setUndoRow(null)}
      >
        <div className="flex flex-wrap justify-end gap-2">
          <Button type="button" variant="outline" onClick={() => setUndoRow(null)}>
            {t("documentsCancel")}
          </Button>
          <Button
            type="button"
            write
            disabled={busy || undoRow === null}
            onClick={() => {
              const row = undoRow;
              if (!row) return;
              setUndoRow(null);
              void run(() => withdrawEnrolment(clubId, row.id), t("documentsWithdrawnDone"));
            }}
          >
            <Undo2 aria-hidden />
            {t("documentsUndoConfirm")}
          </Button>
        </div>
      </Modal>
    </div>
  );
}
