"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useLocale, useTranslations } from "next-intl";

import { EmptyState } from "@/components/club-admin/empty-state";
import { PayconiqPaymentCard } from "@/components/club-admin/payconiq-payment-card";
import { useClubSelection } from "@/components/club-selection-provider";
import { Button } from "@/components/ui/button";
import { ActionNotices, FormPanel } from "@/components/ui/list-page-chrome";
import { Modal } from "@/components/ui/modal";
import { StatusBadge } from "@/components/ui/status-badge";
import {
  createClubCheckoutSession,
  createPayconiqPayment,
  getPayconiqPaymentStatus,
  type PayconiqPayment,
} from "@/lib/club-finance-api";
import { formatDisplayDate } from "@/lib/date-display";
import { rememberCheckoutReturn } from "@/lib/checkout-return";
import { channelOn } from "@/lib/payment-channels";
import {
  createModuleOrder,
  getModuleOrderCatalog,
  renewModulePurchase,
  type ModuleOrderCatalog,
  type ModuleOrderOffer,
  type ModuleOrderResult,
} from "@/lib/ltf-finance-api";

function moduleDescription(t: (key: string) => string, moduleId: string | null) {
  if (moduleId === "club_management") return t("moduleDescClubManagement");
  if (moduleId === "competition") return t("moduleDescCompetition");
  if (moduleId === "event_calendar") return t("moduleDescEventCalendar");
  return "";
}

function offerPrice(t: (key: string, values?: Record<string, string>) => string, catalog: ModuleOrderCatalog, offer: ModuleOrderOffer) {
  if (!offer.estimated_amount) {
    return t("moduleOrderNoPrice");
  }
  if (offer.pricing_type === "per_active_member" && offer.amount) {
    const parts = [
      t("moduleOrderPerActive", { amount: offer.amount, currency: offer.currency }),
      t("moduleOrderMembers", { count: String(catalog.active_member_count) }),
    ];
    if (offer.minimum_amount) {
      parts.push(t("moduleOrderMinimum", { amount: offer.minimum_amount, currency: offer.currency }));
    }
    parts.push(t("moduleOrderYouPay", { amount: offer.estimated_amount, currency: offer.currency }));
    return parts.join(" · ");
  }
  return `${offer.estimated_amount} ${offer.currency}`;
}

export function ClubModulesScreen() {
  const t = useTranslations("ClubAdmin");
  const common = useTranslations("Common");
  const locale = useLocale();
  const { selectedClubId } = useClubSelection();
  const [catalog, setCatalog] = useState<ModuleOrderCatalog | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [pending, setPending] = useState<ModuleOrderOffer | null>(null);
  const [isOrdering, setIsOrdering] = useState(false);
  const [created, setCreated] = useState<ModuleOrderResult | null>(null);
  const [isPaying, setIsPaying] = useState(false);
  const [payconiqPayment, setPayconiqPayment] = useState<PayconiqPayment | null>(null);
  const [isPayconiqBusy, setIsPayconiqBusy] = useState(false);

  const load = useCallback(async (clubId: number) => {
    setCatalog(await getModuleOrderCatalog(clubId));
  }, []);

  useEffect(() => {
    if (!selectedClubId) {
      setCatalog(null);
      return;
    }
    let cancelled = false;
    load(selectedClubId).catch((error: unknown) => {
      if (!cancelled) {
        setErrorMessage(error instanceof Error ? error.message : t("moduleOrderError"));
      }
    });
    return () => {
      cancelled = true;
    };
  }, [load, selectedClubId, t]);

  const order = async (offer: ModuleOrderOffer) => {
    if (!selectedClubId) return;
    setIsOrdering(true);
    setErrorMessage(null);
    try {
      const result = await createModuleOrder(selectedClubId, {
        modules: offer.module_id ? [offer.module_id] : [],
        bundles: offer.bundle_id ? [offer.bundle_id] : [],
      });
      setCreated(result);
      setPending(null);
      setPayconiqPayment(null);
      await load(selectedClubId);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("moduleOrderError"));
    } finally {
      setIsOrdering(false);
    }
  };

  const renew = async (purchaseId: number) => {
    if (!selectedClubId) return;
    setIsOrdering(true);
    setErrorMessage(null);
    try {
      const result = await renewModulePurchase(selectedClubId, purchaseId);
      setCreated(result);
      setPayconiqPayment(null);
      await load(selectedClubId);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("moduleOrderError"));
    } finally {
      setIsOrdering(false);
    }
  };

  const payNow = async () => {
    if (!created) return;
    setIsPaying(true);
    setErrorMessage(null);
    try {
      const response = await createClubCheckoutSession(created.order_id);
      if (response.url) {
        rememberCheckoutReturn(`/${locale}/dashboard/club/modules`, locale);
        window.location.href = response.url;
        return;
      }
      setErrorMessage(common("paymentFailed"));
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : common("paymentFailed"));
    } finally {
      setIsPaying(false);
    }
  };

  if (!selectedClubId) {
    return <EmptyState title={t("navModules")} description={t("moduleOrderNeedClub")} />;
  }
  if (!catalog) {
    return <EmptyState title={t("navModules")} description={t("loadingSubtitle")} loading />;
  }

  const invoicePath = (invoiceId: number) => `/${locale}/dashboard/club/invoices/${invoiceId}`;

  return (
    <div className="space-y-3">
      <ActionNotices error={errorMessage} onDismiss={() => setErrorMessage(null)} />
      <FormPanel>
        <div className="space-y-3">
          <p className="text-sm text-muted">
            {t("moduleOrderPeriod", { months: String(catalog.subscription_months) })}
            {" · "}
            {t("moduleOrderMembers", { count: String(catalog.active_member_count) })}
          </p>
          {(catalog.counters ?? []).some((row) => row.access === "grace") ? (
            <p className="rounded-[var(--radius-card)] border border-[var(--warning)] bg-[var(--badge-warning-bg)] px-3 py-2 text-sm text-foreground">
              {t("moduleGraceBanner")}
            </p>
          ) : null}
          {(catalog.counters ?? []).some((row) => row.access === "readonly") ? (
            <p className="rounded-[var(--radius-card)] border border-border bg-secondary px-3 py-2 text-sm text-foreground">
              {t("moduleReadonlyBanner")}
            </p>
          ) : null}
          {(catalog.counters ?? []).length > 0 ? (
            <ul className="space-y-2">
              {(catalog.counters ?? []).map((row) => (
                <li key={row.purchase_id} className="flex flex-wrap items-center justify-between gap-3 text-sm">
                  <div>
                    <p className="font-medium text-foreground">{row.name}</p>
                    <p className="text-muted">
                      {formatDisplayDate(row.ends_at)}
                      {" · "}
                      {row.days_left >= 0
                        ? t("moduleRenewDays", { days: String(row.days_left) })
                        : t("moduleRenewEnded", { days: String(Math.abs(row.days_left)) })}
                      {row.active_member_count != null
                        ? ` · ${t("moduleOrderMembers", { count: String(row.active_member_count) })}`
                        : ""}
                    </p>
                    {row.next_amount ? (
                      <p className="text-muted">
                        {t("moduleRenewToday", { amount: row.next_amount, currency: row.currency })}
                        {row.pricing_type === "per_active_member" && row.unit_amount
                          ? ` · ${t("moduleOrderPerActive", { amount: row.unit_amount, currency: row.currency })}`
                          : ""}
                        {row.minimum_amount
                          ? ` · ${t("moduleOrderMinimum", { amount: row.minimum_amount, currency: row.currency })}`
                          : ""}
                      </p>
                    ) : null}
                  </div>
                  {row.invoice_id ? (
                    <Button variant="outline" asChild>
                      <Link href={invoicePath(row.invoice_id)}>
                        {t("moduleOrderOpenInvoice", { number: row.invoice_number ?? "" })}
                      </Link>
                    </Button>
                  ) : row.can_renew ? (
                    <Button type="button" variant="outline" onClick={() => void renew(row.purchase_id)}>
                      {t("moduleRenewAction")}
                    </Button>
                  ) : null}
                </li>
              ))}
            </ul>
          ) : null}
          {catalog.offers.length === 0 ? (
            <p className="text-sm text-muted">{t("moduleOrderEmpty")}</p>
          ) : (
            <ul className="space-y-2">
              {catalog.offers.map((offer) => {
                const description =
                  offer.kind === "bundle" ? offer.module_names.join(", ") : moduleDescription(t, offer.module_id);
                return (
                  <li
                    key={offer.key}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-[var(--radius-form)] border border-border px-3 py-2"
                  >
                    <div className="min-w-0">
                      <p className="text-sm font-medium text-foreground">{offer.name}</p>
                      {description ? <p className="text-sm text-muted">{description}</p> : null}
                      <p className="text-sm text-muted">{offerPrice(t, catalog, offer)}</p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      {offer.state === "on" ? (
                        <StatusBadge
                          label={
                            offer.ends_at
                              ? t("moduleOrderUntil", { date: formatDisplayDate(offer.ends_at) })
                              : t("moduleStatusOn")
                          }
                          tone="success"
                        />
                      ) : null}
                      {offer.state === "open_invoice" && offer.invoice_id ? (
                        <Button variant="outline" asChild>
                          <Link href={invoicePath(offer.invoice_id)}>
                            {t("moduleOrderOpenInvoice", { number: offer.invoice_number ?? "" })}
                          </Link>
                        </Button>
                      ) : null}
                      {offer.state === "blocked" ? <StatusBadge label={t("moduleOrderBlocked")} tone="neutral" /> : null}
                      {offer.state === "available" && offer.estimated_amount ? (
                        <Button type="button" variant="outline" onClick={() => setPending(offer)}>
                          {t("moduleOrderAction")}
                        </Button>
                      ) : null}
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </FormPanel>

      {created ? (
        <FormPanel>
          <div className="space-y-3">
            <h2 className="text-section text-foreground">{t("moduleOrderPayTitle")}</h2>
            <p className="text-sm text-foreground">
              <Link href={invoicePath(created.invoice_id)} className="text-link underline-offset-4 hover:underline">
                {created.invoice_number}
              </Link>
              {` · ${created.total} ${created.currency}`}
            </p>
            {channelOn(created.payment_channels, "bank_transfer") ? (
              <p className="text-sm text-muted">{t("moduleOrderBankTransfer")}</p>
            ) : null}
            {channelOn(created.payment_channels, "card") ? (
              <div className="flex flex-wrap gap-2">
                <Button type="button" variant="primary" onClick={() => void payNow()} disabled={isPaying}>
                  {isPaying ? common("paymentProcessing") : common("payNow")}
                </Button>
              </div>
            ) : null}
            {channelOn(created.payment_channels, "payconiq") ? (
            <PayconiqPaymentCard
              payment={payconiqPayment}
              isBusy={isPayconiqBusy}
              onCreate={async () => {
                setIsPayconiqBusy(true);
                try {
                  setPayconiqPayment(await createPayconiqPayment(created.invoice_id));
                } finally {
                  setIsPayconiqBusy(false);
                }
              }}
              onRefresh={async () => {
                if (!payconiqPayment) return;
                setIsPayconiqBusy(true);
                try {
                  setPayconiqPayment(await getPayconiqPaymentStatus(payconiqPayment.id));
                } finally {
                  setIsPayconiqBusy(false);
                }
              }}
            />
            ) : null}
          </div>
        </FormPanel>
      ) : null}

      {pending ? (
        <Modal
          isOpen
          title={pending.name}
          description={offerPrice(t, catalog, pending)}
          onClose={() => setPending(null)}
        >
          <p className="text-sm text-muted">{t("moduleOrderPeriod", { months: String(catalog.subscription_months) })}</p>
          <div className="mt-3 flex flex-wrap justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setPending(null)}>
              {t("moduleOrderClose")}
            </Button>
            <Button type="button" variant="primary" onClick={() => void order(pending)} disabled={isOrdering}>
              {isOrdering ? t("moduleOrderSaving") : t("moduleOrderAction")}
            </Button>
          </div>
        </Modal>
      ) : null}
    </div>
  );
}

export function ClubModuleRenewalCard({ clubId }: { clubId: number }) {
  const t = useTranslations("ClubAdmin");
  const locale = useLocale();
  const [catalog, setCatalog] = useState<ModuleOrderCatalog | null>(null);

  useEffect(() => {
    let cancelled = false;
    getModuleOrderCatalog(clubId)
      .then((next) => {
        if (!cancelled) setCatalog(next);
      })
      .catch(() => {
        if (!cancelled) setCatalog(null);
      });
    return () => {
      cancelled = true;
    };
  }, [clubId]);

  const rows = catalog?.counters ?? [];
  if (rows.length === 0) {
    return null;
  }
  return (
    <FormPanel>
      <div className="space-y-2">
        {rows.map((row) => (
          <div key={row.purchase_id} className="flex flex-wrap items-baseline justify-between gap-2 text-sm">
            <p className="font-medium text-foreground">{row.name}</p>
            <p className="text-muted">
              {formatDisplayDate(row.ends_at)}
              {" · "}
              {row.days_left >= 0
                ? t("moduleRenewDays", { days: String(row.days_left) })
                : t("moduleRenewEnded", { days: String(Math.abs(row.days_left)) })}
              {row.next_amount ? ` · ${t("moduleRenewToday", { amount: row.next_amount, currency: row.currency })}` : ""}
            </p>
          </div>
        ))}
        <Button variant="outline" asChild>
          <Link href={`/${locale}/dashboard/club/modules`}>{t("navModules")}</Link>
        </Button>
      </div>
    </FormPanel>
  );
}
