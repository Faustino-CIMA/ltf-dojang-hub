"use client";

import { FormEvent, useState } from "react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { PageNotice } from "@/components/ui/list-page-chrome";
import { FinanceInvoice } from "@/lib/ltf-finance-api";

/** Same gate as the invoice detail panel: a club desk that can record payments, and an issued or paid invoice. */
export function canCancelInvoice(invoice: { status: string }, canMutate: boolean) {
  return canMutate && (invoice.status === "issued" || invoice.status === "paid");
}

export function cancelInvoiceErrorText(error: unknown, translate: (key: string) => string) {
  const detail = error instanceof Error ? error.message : "";
  if (detail === "invoice_already_void") return translate("invoiceAlreadyVoid");
  if (detail === "invoice_has_payments") return translate("invoiceHasPayments");
  if (detail === "invoice_not_issued") return translate("invoiceNotIssued");
  if (detail === "reason_required") return translate("cancelInvoiceReasonRequired");
  return translate("cancelInvoiceSaveError");
}

export function CancelInvoiceForm({
  onSubmit,
  onDone,
  reasonFieldId = "cancel-reason",
}: {
  onSubmit: (input: { reason: string }) => Promise<FinanceInvoice>;
  onDone: (invoice: FinanceInvoice) => void;
  reasonFieldId?: string;
}) {
  const t = useTranslations("LtfFinance");
  const [reason, setReason] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!reason.trim()) {
      setSuccessMessage(null);
      setErrorMessage(t("cancelInvoiceReasonRequired"));
      return;
    }
    setIsSaving(true);
    setErrorMessage(null);
    setSuccessMessage(null);
    try {
      const updated = await onSubmit({ reason: reason.trim() });
      onDone(updated);
      setReason("");
      setSuccessMessage(t("cancelInvoiceDone"));
    } catch (error) {
      setErrorMessage(cancelInvoiceErrorText(error, t));
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <form className="grid gap-4" onSubmit={(event) => void handleSubmit(event)}>
      {errorMessage ? <PageNotice tone="danger">{errorMessage}</PageNotice> : null}
      {successMessage ? <PageNotice tone="success">{successMessage}</PageNotice> : null}
      <p className="text-sm text-foreground">{t("cancelInvoiceConfirm")}</p>
      <div className="space-y-2">
        <label className="text-sm font-medium" htmlFor={reasonFieldId}>
          {t("cancelInvoiceReason")}
        </label>
        <Input id={reasonFieldId} value={reason} onChange={(event) => setReason(event.target.value)} />
      </div>
      <div>
        <Button type="submit" variant="outline" disabled={isSaving}>
          {isSaving ? t("savingAction") : t("cancelInvoice")}
        </Button>
      </div>
    </form>
  );
}
