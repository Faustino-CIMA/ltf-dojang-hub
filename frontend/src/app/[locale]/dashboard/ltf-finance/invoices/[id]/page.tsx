"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useParams } from "next/navigation";

import { LtfFinanceLayout } from "@/components/ltf-finance/ltf-finance-layout";
import { EmptyState } from "@/components/club-admin/empty-state";
import { EntityTable } from "@/components/club-admin/entity-table";
import { Button } from "@/components/ui/button";
import {
  FormPanel,
  ActionNotices
} from "@/components/ui/list-page-chrome";
import { StatusBadge } from "@/components/ui/status-badge";
import { formatDisplayDateTime } from "@/lib/date-display";
import { downloadInvoicePdf } from "@/lib/invoice-pdf";
import { DocumentCategoryBadges } from "@/components/finance/document-category-badges";
import { InvoiceCollectionsPanel } from "@/components/finance/invoice-collections-panel";
import {
  FinanceInvoice,
  FinanceOrder,
  Member,
  cancelFinanceInvoice,
  createFinanceCreditNote,
  getFinanceInvoice,
  getFinanceMembers,
  getFinanceOrder,
  modulePurchaseLineTotal,
  modulePurchaseUnitPrice,
  orderItemLabel,
  orderItemMemberDisplay,
  orderItemsAreClubFees,
  orderItemsAreModulePurchases,
  orderItemYearLabel,
  recordFinanceRefund,
  sendFinanceInvoiceReminder,
} from "@/lib/ltf-finance-api";

type InvoiceItemRow = {
  id: number;
  itemLabel: string;
  memberName: string;
  ltfLicenseId: string;
  year: string;
  quantity: number;
  unitPrice: string;
  lineTotal: string;
  credited: string;
};

export default function LtfFinanceInvoiceDetailPage() {
  const t = useTranslations("LtfFinance");
  const common = useTranslations("Common");
  const locale = useLocale();
  const params = useParams();
  const [invoice, setInvoice] = useState<FinanceInvoice | null>(null);
  const [order, setOrder] = useState<FinanceOrder | null>(null);
  const [members, setMembers] = useState<Member[]>([]);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const invoiceId = useMemo(() => {
    const rawId = params?.id;
    if (Array.isArray(rawId)) {
      return Number(rawId[0]);
    }
    return Number(rawId);
  }, [params]);

  useEffect(() => {
    if (!invoiceId || Number.isNaN(invoiceId)) {
      setErrorMessage(t("invoicesLoadError"));
      setIsLoading(false);
      return;
    }
    let isMounted = true;
    const load = async () => {
      setIsLoading(true);
      setErrorMessage(null);
      try {
        const invoiceResponse = await getFinanceInvoice(invoiceId);
        if (!isMounted) {
          return;
        }
        setInvoice(invoiceResponse);
        if (invoiceResponse.order) {
          const [orderResponse, membersResponse] = await Promise.all([
            getFinanceOrder(invoiceResponse.order),
            getFinanceMembers(),
          ]);
          if (!isMounted) {
            return;
          }
          setOrder(orderResponse);
          setMembers(membersResponse);
        }
      } catch (error) {
        if (!isMounted) {
          return;
        }
        setErrorMessage(error instanceof Error ? error.message : t("invoicesLoadError"));
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    };
    void load();
    return () => {
      isMounted = false;
    };
  }, [invoiceId, t]);

  const statusMeta = useMemo(() => {
    const status = invoice?.status ?? "";
    switch (status) {
      case "draft":
        return { label: common("statusDraft"), tone: "neutral" as const };
      case "issued":
        return { label: common("statusIssued"), tone: "warning" as const };
      case "paid":
        return { label: common("statusPaid"), tone: "success" as const };
      case "void":
        return { label: common("statusVoid"), tone: "danger" as const };
      default:
        return { label: status || "-", tone: "neutral" as const };
    }
  }, [invoice?.status, common]);

  const memberById = useMemo(() => {
    return members.reduce<Record<number, Member>>((acc, member) => {
      acc[member.id] = member;
      return acc;
    }, {});
  }, [members]);

  const items = useMemo<InvoiceItemRow[]>(() => {
    if (!order) {
      return [];
    }
    return (order.items ?? []).map((item) => {
      const display = orderItemMemberDisplay(item, memberById, "-");
      return {
        id: item.id,
        itemLabel: orderItemLabel(item),
        memberName: display.name,
        ltfLicenseId: display.ltfLicenseId,
        year: orderItemYearLabel(item),
        quantity: item.quantity,
        unitPrice: modulePurchaseUnitPrice(item, order.currency),
        lineTotal: modulePurchaseLineTotal(item, order.currency),
        credited: item.credited ? item.credit_number || common("invoiceLineCredited") : "",
      };
    });
  }, [order, memberById, common]);

  const totalQuantity = useMemo(() => {
    if (!order) {
      return 0;
    }
    return (order.items ?? []).reduce((sum, item) => sum + item.quantity, 0);
  }, [order]);

  const outstanding = invoice ? Number(invoice.outstanding ?? invoice.total) : 0;
  const canRecord = invoice
    ? invoice.status !== "paid" && invoice.status !== "void" && outstanding > 0
    : false;
  const modulePurchase = orderItemsAreModulePurchases(order?.items);
  const feeOnly = orderItemsAreClubFees(order?.items);
  const columns = modulePurchase
    ? [
        { key: "itemLabel", header: t("invoiceItemLabel") },
        { key: "quantity", header: common("qtyLabel") },
        { key: "unitPrice", header: t("invoiceUnitLabel") },
        { key: "lineTotal", header: t("invoiceLineTotalLabel") },
      ]
    : feeOnly
    ? [
        { key: "itemLabel", header: t("invoiceItemLabel") },
        { key: "quantity", header: common("qtyLabel") },
      ]
    : [
        { key: "memberName", header: t("memberLabel") },
        { key: "ltfLicenseId", header: t("ltfLicenseLabel") },
        { key: "year", header: t("yearLabel") },
        { key: "quantity", header: common("qtyLabel") },
        { key: "credited", header: common("invoiceLineCredited") },
      ];

  if (isLoading) {
    return (
      <LtfFinanceLayout title={t("invoiceDetailTitle")} subtitle={t("invoiceDetailSubtitle")}>
        <EmptyState title={t("loadingTitle")} description={t("loadingSubtitle")} loading />
      </LtfFinanceLayout>
    );
  }

  if (errorMessage || !invoice) {
    return (
      <LtfFinanceLayout title={t("invoiceDetailTitle")} subtitle={t("invoiceDetailSubtitle")}>
        <EmptyState title={t("invoicesLoadError")} description={errorMessage ?? ""} />
      </LtfFinanceLayout>
    );
  }

  return (
    <LtfFinanceLayout title={t("invoiceDetailTitle")} subtitle={t("invoiceDetailSubtitle")}>
      <div className="flex flex-wrap gap-2">
        <Button asChild variant="outline" className="w-fit">
          <Link href={`/${locale}/dashboard/ltf-finance/invoices`}>{t("backToInvoices")}</Link>
        </Button>
        {canRecord ? (
          <Button asChild variant="primary">
            <Link href={`/${locale}/dashboard/ltf-finance/payments/${invoice.id}/record`}>
              {t("recordPaymentButton")}
            </Link>
          </Button>
        ) : null}
        {invoice.status === "issued" || invoice.status === "paid" ? (
          <Button type="button" variant="outline" onClick={() => void downloadInvoicePdf(invoice.id)}>
            {common("invoicePdfLabel")}
          </Button>
        ) : null}
      </div>

      <ActionNotices error={errorMessage} onDismiss={() => setErrorMessage(null)} />

      <FormPanel>
        <div className="grid gap-4 text-sm text-foreground md:grid-cols-2">
          <div className="flex flex-col gap-1">
            <span className="text-xs text-muted">{t("invoiceNumberLabel")}</span>
            <span className="inline-flex flex-wrap items-center gap-2">
              <span className="font-medium">{invoice.invoice_number}</span>
              <DocumentCategoryBadges categories={invoice.categories} />
            </span>
          </div>
          <div className="flex flex-col gap-1">
            <span className="text-xs text-muted">{t("statusLabel")}</span>
            <StatusBadge label={statusMeta.label} tone={statusMeta.tone} />
          </div>
          <div className="flex flex-col gap-1">
            <span className="text-xs text-muted">{t("orderNumberLabel")}</span>
            <span className="font-medium">{order?.order_number ?? "-"}</span>
          </div>
          <div className="flex flex-col gap-1">
            <span className="text-xs text-muted">{t("totalLabel")}</span>
            <span className="font-medium">
              {invoice.total} {invoice.currency}
            </span>
          </div>
          <div className="flex flex-col gap-1">
            <span className="text-xs text-muted">{t("creditedTotalLabel")}</span>
            <span className="font-medium">
              {invoice.credited_total ?? "0.00"} {invoice.currency}
            </span>
          </div>
          <div className="flex flex-col gap-1">
            <span className="text-xs text-muted">{t("outstandingLabel")}</span>
            <span className="font-medium">
              {invoice.outstanding ?? invoice.total} {invoice.currency}
            </span>
          </div>
          <div className="flex flex-col gap-1">
            <span className="text-xs text-muted">{t("issuedAtLabel")}</span>
            <span className="font-medium">
              {formatDisplayDateTime(invoice.issued_at)}
            </span>
          </div>
          <div className="flex flex-col gap-1">
            <span className="text-xs text-muted">{t("paidAtLabel")}</span>
            <span className="font-medium">
              {formatDisplayDateTime(invoice.paid_at)}
            </span>
          </div>
          <div className="flex flex-col gap-1">
            <span className="text-xs text-muted">{feeOnly ? t("totalItemsLabel") : t("totalLicensesLabel")}</span>
            <span className="font-medium">{totalQuantity}</span>
          </div>
        </div>
      </FormPanel>

      <section className="space-y-3">
        {invoice.payment_methods && invoice.payment_methods.length > 0 ? (
          <section className="rounded-[var(--radius-card)] border border-border bg-card p-3">
            <h2 className="text-section text-foreground">{common("paymentReceptionsTitle")}</h2>
            <ul className="mt-3 space-y-3">
              {invoice.payment_methods.map((method) => (
                <li key={method.id}>
                  <p className="text-sm font-medium text-foreground">{method.name}</p>
                  {method.lines.map((line) => (
                    <p key={line} className="text-sm text-muted">{line}</p>
                  ))}
                </li>
              ))}
            </ul>
          </section>
        ) : null}
        <h2 className="text-section text-foreground">{t("invoiceItemsTitle")}</h2>
        <EntityTable columns={columns} rows={items} />
      </section>

      <InvoiceCollectionsPanel
        invoice={invoice}
        canMutate
        onUpdated={setInvoice}
        onCredit={(input) => createFinanceCreditNote(invoice.id, input)}
        onCancel={(input) => cancelFinanceInvoice(invoice.id, input)}
        onRefund={(input) => recordFinanceRefund(invoice.id, input)}
        onRemind={() => sendFinanceInvoiceReminder(invoice.id)}
      />
    </LtfFinanceLayout>
  );
}
