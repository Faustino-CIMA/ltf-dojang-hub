"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";

import { EmptyState } from "@/components/club-admin/empty-state";
import { EntityTable } from "@/components/club-admin/entity-table";
import { CancelInvoiceForm, canCancelInvoice } from "@/components/finance/cancel-invoice-form";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { FormPanel, ActionNotices } from "@/components/ui/list-page-chrome";
import { formatDisplayDate, formatDisplayDateTime } from "@/lib/date-display";
import { openCreditNotePdf } from "@/lib/invoice-pdf";
import { formatMoneyInput } from "@/lib/money-input";
import { FinanceInvoice } from "@/lib/ltf-finance-api";

export function InvoiceCollectionsPanel({
  invoice,
  canMutate,
  onUpdated,
  onCredit,
  onCancel,
  onRefund,
  onRemind,
  creditNotesHref,
  cancellationHref,
}: {
  invoice: FinanceInvoice;
  canMutate: boolean;
  onUpdated: (invoice: FinanceInvoice) => void;
  onCredit: (input: { amount: string; reason: string }) => Promise<FinanceInvoice>;
  onCancel?: (input: { reason: string }) => Promise<FinanceInvoice>;
  onRefund?: (input: { amount: string; method: string; refunded_on: string; reference?: string }) => Promise<FinanceInvoice>;
  onRemind: () => Promise<FinanceInvoice>;
  creditNotesHref?: string;
  cancellationHref?: (requestId: number) => string;
}) {
  const t = useTranslations("LtfFinance");
  const [amount, setAmount] = useState("");
  const [reason, setReason] = useState("");
  const [refundAmount, setRefundAmount] = useState("");
  const [refundMethod, setRefundMethod] = useState("bank_transfer");
  const [refundDate, setRefundDate] = useState("");
  const [refundReference, setRefundReference] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [isRefunding, setIsRefunding] = useState(false);
  const [isReminding, setIsReminding] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const notes = invoice.credit_notes ?? [];
  const outstanding = Number(invoice.outstanding ?? invoice.total);
  const credited = Number(invoice.credited_total ?? "0");
  const room = Number(invoice.total) - credited;
  const refundDue = Number(invoice.refund_due ?? "0");
  const canCredit = canMutate && invoice.status !== "void" && room > 0;
  const canCancel = canCancelInvoice(invoice, Boolean(onCancel) && canMutate);
  const canRefund = Boolean(onRefund) && canMutate && refundDue > 0;

  const handleCredit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const formatted = formatMoneyInput(amount.trim());
    if (!formatted || !reason.trim()) {
      setErrorMessage(t("creditNoteRequiredError"));
      return;
    }
    setIsSaving(true);
    setErrorMessage(null);
    setSuccessMessage(null);
    try {
      const updated = await onCredit({ amount: formatted, reason: reason.trim() });
      onUpdated(updated);
      setAmount("");
      setReason("");
      setSuccessMessage(t("creditNoteSavedMessage"));
    } catch (error) {
      const detail = error instanceof Error ? error.message : "";
      setErrorMessage(detail === "credit_exceeds_invoice" ? t("creditExceedsInvoice") : t("creditNoteSaveError"));
    } finally {
      setIsSaving(false);
    }
  };

  const handleRefund = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!onRefund) return;
    const formatted = formatMoneyInput(refundAmount.trim());
    if (!formatted || !refundDate) {
      setErrorMessage(t("refundExceedsPaid"));
      return;
    }
    setIsRefunding(true);
    setErrorMessage(null);
    setSuccessMessage(null);
    try {
      const updated = await onRefund({
        amount: formatted,
        method: refundMethod,
        refunded_on: refundDate,
        reference: refundReference.trim(),
      });
      onUpdated(updated);
      setRefundAmount("");
      setRefundReference("");
      const latest = updated.refunds?.[0];
      setSuccessMessage(t(latest?.status === "pending" ? "refundPending" : "refundDone"));
    } catch (error) {
      const detail = error instanceof Error ? error.message : "";
      if (detail === "refund_exceeds_paid") setErrorMessage(t("refundExceedsPaid"));
      else if (detail === "refund_method_manual") setErrorMessage(t("refundMethodManual"));
      else if (detail === "refund_date_invalid") setErrorMessage(t("refundDateInvalid"));
      else if (detail === "refund_not_card") setErrorMessage(t("refundNotCard"));
      else if (detail === "refund_stripe_failed") setErrorMessage(t("refundStripeFailed"));
      else if (detail === "refund_stripe_unknown") setErrorMessage(t("refundStripeUnknown"));
      else if (detail === "refund_pending") setErrorMessage(t("refundAlreadyPending"));
      else setErrorMessage(t("refundSaveError"));
    } finally {
      setIsRefunding(false);
    }
  };

  const handleRemind = async () => {
    setIsReminding(true);
    setErrorMessage(null);
    setSuccessMessage(null);
    try {
      onUpdated(await onRemind());
      setSuccessMessage(t("reminderSentMessage"));
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("reminderSaveError"));
    } finally {
      setIsReminding(false);
    }
  };

  return (
    <section className="space-y-3">
      <ActionNotices
        error={errorMessage}
        success={successMessage}
        onDismiss={() => {
          setErrorMessage(null);
          setSuccessMessage(null);
        }}
      />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-section text-foreground">{t("creditNotesTitle")}</h2>
        {canMutate && invoice.status === "issued" && outstanding > 0 ? (
          <Button type="button" variant="outline" onClick={() => void handleRemind()} disabled={isReminding}>
            {isReminding ? t("savingAction") : t("sendReminderAction")}
          </Button>
        ) : null}
      </div>
      {invoice.last_reminded_at ? (
        <p className="text-xs text-muted">
          {t("lastRemindedAtLabel")}: {formatDisplayDateTime(invoice.last_reminded_at)}
        </p>
      ) : null}
      {notes.length === 0 ? (
        <EmptyState title={t("creditNotesEmptyTitle")} description={t("creditNotesEmptySubtitle")} />
      ) : (
        <EntityTable
          columns={[
            {
              key: "credit_number",
              header: t("creditNoteNumberLabel"),
              render: (row: { id: number; credit_number: string }) =>
                creditNotesHref ? (
                  <Link
                    className="text-link underline-offset-2 hover:underline"
                    href={`${creditNotesHref}?id=${row.id}`}
                  >
                    {row.credit_number}
                  </Link>
                ) : (
                  row.credit_number
                ),
            },
            { key: "amount", header: t("expenseAmountLabel") },
            { key: "reason", header: t("creditNoteReasonLabel") },
            {
              key: "created_at",
              header: t("issuedAtLabel"),
              render: (row: { created_at: string }) => formatDisplayDate(row.created_at),
            },
            ...(cancellationHref
              ? [
                  {
                    key: "request",
                    header: t("cancellationDetailTitle"),
                    render: (row: { cancellation_request_id?: number | null }) =>
                      row.cancellation_request_id ? (
                        <Link
                          className="text-link underline-offset-2 hover:underline"
                          href={cancellationHref(row.cancellation_request_id)}
                        >
                          {t("creditNotesOpenRequest")}
                        </Link>
                      ) : (
                        "—"
                      ),
                  },
                ]
              : []),
            {
              key: "pdf",
              header: t("downloadCreditNote"),
              render: (row: { id: number; has_pdf?: boolean }) =>
                row.has_pdf === false ? null : (
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => {
                      void openCreditNotePdf(invoice.id, Number(row.id)).catch((error: unknown) => {
                        const detail = error instanceof Error ? error.message : "";
                        setErrorMessage(
                          detail === "credit_note_pdf_missing" ? t("creditNotePdfMissing") : t("creditNotePdfError"),
                        );
                      });
                    }}
                  >
                    {t("downloadCreditNote")}
                  </Button>
                ),
            },
          ]}
          rows={notes}
        />
      )}
      {notes.some((note) => (note.lines ?? []).length > 0) ? (
        <EntityTable
          columns={[
            { key: "credit_number", header: t("creditNoteNumberLabel") },
            { key: "member_name_snapshot", header: t("memberLabel") },
            { key: "license_label_snapshot", header: t("licenseTypeLabel") },
            { key: "amount", header: t("expenseAmountLabel") },
          ]}
          rows={notes.flatMap((note) =>
            (note.lines ?? []).map((line) => ({
              id: line.id,
              credit_number: note.credit_number,
              member_name_snapshot: line.member_name_snapshot,
              license_label_snapshot: line.license_label_snapshot,
              amount: line.amount,
            })),
          )}
        />
      ) : null}
      {canCredit ? (
        <FormPanel>
          <form className="grid gap-4 md:grid-cols-2" onSubmit={handleCredit}>
            <div className="space-y-2">
              <label className="text-sm font-medium" htmlFor="credit-amount">
                {t("creditNoteAmountLabel")}
              </label>
              <Input
                id="credit-amount"
                value={amount}
                onChange={(event) => setAmount(event.target.value)}
                onBlur={() => setAmount((current) => formatMoneyInput(current))}
                placeholder="0.00"
                inputMode="decimal"
              />
            </div>
            <div className="space-y-2">
              <label className="text-sm font-medium" htmlFor="credit-reason">
                {t("creditNoteReasonLabel")}
              </label>
              <Input id="credit-reason" value={reason} onChange={(event) => setReason(event.target.value)} />
            </div>
            <div className="md:col-span-2">
              <Button type="submit" variant="primary" disabled={isSaving}>
                {isSaving ? t("savingAction") : t("addCreditNoteAction")}
              </Button>
            </div>
          </form>
        </FormPanel>
      ) : null}
      {canCancel && onCancel ? (
        <FormPanel>
          <CancelInvoiceForm onSubmit={onCancel} onDone={onUpdated} />
        </FormPanel>
      ) : null}
      {refundDue > 0 ? (
        <p className="text-sm text-foreground">
          {t("refundDueLabel")}: {refundDue.toFixed(2)} {invoice.currency}
        </p>
      ) : null}
      {(invoice.refunds ?? []).length > 0 ? (
        <EntityTable
          columns={[
            { key: "amount", header: t("refundAmount") },
            {
              key: "method",
              header: t("refundMethod"),
              render: (row: { method: string }) =>
                row.method === "bank_transfer"
                  ? t("paymentMethodBankTransfer")
                  : row.method === "cash"
                    ? t("paymentMethodCash")
                    : row.method === "offline"
                      ? t("paymentMethodOffline")
                      : row.method === "card"
                        ? t("paymentMethodCard")
                        : t("paymentMethodOther"),
            },
            {
              key: "refunded_on",
              header: t("refundDate"),
              render: (row: { refunded_on: string }) => formatDisplayDate(row.refunded_on),
            },
            { key: "reference", header: t("refundReference") },
          ]}
          rows={invoice.refunds ?? []}
        />
      ) : null}
      {canRefund ? (
        <FormPanel>
          <form className="grid gap-4 md:grid-cols-4" onSubmit={(event) => void handleRefund(event)}>
            <div className="space-y-2">
              <label className="text-sm font-medium" htmlFor="refund-amount">
                {t("refundAmount")}
              </label>
              <Input
                id="refund-amount"
                value={refundAmount}
                onChange={(event) => setRefundAmount(event.target.value)}
                onBlur={() => setRefundAmount((current) => formatMoneyInput(current))}
                inputMode="decimal"
              />
            </div>
            <div className="space-y-2">
              <label className="text-sm font-medium" htmlFor="refund-method">
                {t("refundMethod")}
              </label>
              <select
                id="refund-method"
                className="h-[var(--control-height)] w-full rounded-md border border-border bg-background px-3 text-sm text-foreground"
                value={refundMethod}
                onChange={(event) => setRefundMethod(event.target.value)}
              >
                <option value="card">{t("paymentMethodCard")}</option>
                <option value="bank_transfer">{t("paymentMethodBankTransfer")}</option>
                <option value="cash">{t("paymentMethodCash")}</option>
                <option value="offline">{t("paymentMethodOffline")}</option>
                <option value="other">{t("paymentMethodOther")}</option>
              </select>
            </div>
            <div className="space-y-2">
              <label className="text-sm font-medium" htmlFor="refund-date">
                {t("refundDate")}
              </label>
              <Input id="refund-date" type="date" value={refundDate} onChange={(event) => setRefundDate(event.target.value)} />
            </div>
            <div className="space-y-2">
              <label className="text-sm font-medium" htmlFor="refund-reference">
                {t("refundReference")}
              </label>
              <Input id="refund-reference" value={refundReference} onChange={(event) => setRefundReference(event.target.value)} />
            </div>
            <div className="md:col-span-4">
              <Button type="submit" variant="outline" disabled={isRefunding}>
                {isRefunding ? t("savingAction") : t("refundRecord")}
              </Button>
            </div>
          </form>
        </FormPanel>
      ) : null}
    </section>
  );
}
