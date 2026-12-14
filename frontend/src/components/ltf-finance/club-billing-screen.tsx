"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Building2, CalendarDays, Check, Receipt, Repeat, TriangleAlert } from "lucide-react";

import { ClubModuleOrder } from "@/components/club-admin/club-module-order";
import { EntityTable } from "@/components/club-admin/entity-table";
import { ModulePriceBounds } from "@/components/finance/module-price-bounds";
import { ModulePriceText } from "@/components/finance/module-price-text";
import { moduleFeeLabelKey } from "@/components/ltf-finance/module-fees-panel";
import { ActionNotices, FormPanel } from "@/components/ui/list-page-chrome";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/modal";
import { Checkbox } from "@/components/ui/checkbox";
import { InfoHint } from "@/components/ui/info-hint";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Club, getClubs, updateClub } from "@/lib/club-admin-api";
import { formatDisplayDate, luxembourgTodayIso } from "@/lib/date-display";
import {
  ClubFeeBillingSchedule,
  ClubFeeCadence,
  ClubFeeChargeStatus,
  ClubFeeType,
  createClubFeeBilling,
  previewClubFeeBilling,
  getClubFeeBillingSchedules,
  type ClubFeeBillingPreview,
  getClubFeeBillingStatus,
  getClubFeeTypes,
  updateClubFeeBillingSchedule,
} from "@/lib/ltf-finance-api";
import { cn } from "@/lib/utils";

function readyBillingYear(value: string): number | null {
  return /^\d{4}$/.test(value) ? Number(value) : null;
}

export function ClubBillingScreen() {
  const t = useTranslations("LtfFinance");
  const locale = useLocale();
  const common = useTranslations("Common");
  const [clubFeeTypes, setClubFeeTypes] = useState<ClubFeeType[]>([]);
  const [clubs, setClubs] = useState<Club[]>([]);
  const [schedules, setSchedules] = useState<ClubFeeBillingSchedule[]>([]);
  const [billingCharges, setBillingCharges] = useState<ClubFeeChargeStatus[]>([]);
  const [selectedFeeIds, setSelectedFeeIds] = useState<number[]>([]);
  const [selectedClubIds, setSelectedClubIds] = useState<number[]>([]);
  const [billAllActiveClubs, setBillAllActiveClubs] = useState(true);
  const [billingDate, setBillingDate] = useState(() => luxembourgTodayIso());
  const [billingYear, setBillingYear] = useState(() => String(new Date().getFullYear()));
  const [billingRebill, setBillingRebill] = useState(false);
  const [billingRecurring, setBillingRecurring] = useState(false);
  const [billingRecurrence, setBillingRecurrence] = useState<"monthly" | "annual">("annual");
  const [isBilling, setIsBilling] = useState(false);
  const [isReviewing, setIsReviewing] = useState(false);
  const [preview, setPreview] = useState<ClubFeeBillingPreview | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const loadCatalog = useCallback(async () => {
    const [feeTypesResponse, clubsResponse, schedulesResponse] = await Promise.all([
      getClubFeeTypes(),
      getClubs(),
      getClubFeeBillingSchedules(),
    ]);
    setClubFeeTypes(feeTypesResponse);
    setClubs(clubsResponse);
    setSchedules(schedulesResponse);
  }, []);

  useEffect(() => {
    let cancelled = false;
    loadCatalog().catch((error: unknown) => {
      if (!cancelled) {
        setErrorMessage(error instanceof Error ? error.message : t("clubFeeBillingError"));
      }
    });
    return () => {
      cancelled = true;
    };
    // Catalog data does not depend on the translator. Keeping t here refetches whenever its identity changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loadCatalog]);

  const chargesYear = readyBillingYear(billingYear);

  useEffect(() => {
    if (chargesYear === null) {
      setBillingCharges((current) => (current.length === 0 ? current : []));
      return;
    }
    let cancelled = false;
    getClubFeeBillingStatus(chargesYear)
      .then((response) => {
        if (!cancelled) {
          setBillingCharges(response.charges);
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setErrorMessage(error instanceof Error ? error.message : t("clubFeeBillingError"));
        }
      });
    return () => {
      cancelled = true;
    };
    // Only a finished four-digit year should load charges. The translator identity must not refetch.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chargesYear]);

  const cadenceLabel = (cadence: ClubFeeCadence) => {
    if (cadence === "annual") {
      return t("clubFeeCadenceAnnual");
    }
    if (cadence === "per_member") {
      return t("clubFeeCadencePerMember");
    }
    if (cadence === "per_event") {
      return t("clubFeeCadencePerEvent");
    }
    return t("clubFeeCadenceOneOff");
  };

  const activeFees = useMemo(() => clubFeeTypes.filter((fee) => fee.is_active), [clubFeeTypes]);
  const feeDisplayName = (fee: ClubFeeType) => {
    const key = moduleFeeLabelKey(fee.module_id);
    return key ? t(key) : fee.name;
  };
  const activeClubCount = useMemo(() => clubs.filter((club) => club.is_active).length, [clubs]);
  const selectedClubCount = billAllActiveClubs ? activeClubCount : selectedClubIds.length;
  const billedCount = billingCharges.length;

  const billingRequest = () => ({
    fee_type_ids: selectedFeeIds,
    club_ids: billAllActiveClubs ? undefined : selectedClubIds,
    billed_on: billingDate,
    period_year: chargesYear ?? new Date().getFullYear(),
    rebill: billingRebill,
    recurring: billingRecurring,
    recurrence: billingRecurring ? billingRecurrence : null,
  });

  useEffect(() => {
    setPreview(null);
  }, [
    selectedFeeIds,
    selectedClubIds,
    billAllActiveClubs,
    billingDate,
    billingYear,
    billingRebill,
    billingRecurring,
    billingRecurrence,
  ]);

  const reviewBilling = async () => {
    if (selectedFeeIds.length === 0) {
      setErrorMessage(t("clubFeeBillingNoFees"));
      return;
    }
    setErrorMessage(null);
    setSuccessMessage(null);
    setIsReviewing(true);
    try {
      setPreview(await previewClubFeeBilling(billingRequest()));
    } catch (error) {
      setPreview(null);
      setErrorMessage(error instanceof Error ? error.message : t("clubFeeBillingError"));
    } finally {
      setIsReviewing(false);
    }
  };

  const skipReason = (reason: string) => {
    if (reason === "inactive") return t("billClubsSkipInactive");
    if (reason === "already_billed") return t("billClubsSkipAlreadyBilled");
    if (reason === "paid") return t("billClubsSkipPaid");
    if (reason === "covered") return t("billClubsSkipCovered");
    return reason;
  };

  const toggleFeeId = (feeId: number) => {
    setSelectedFeeIds((current) => (current.includes(feeId) ? current.filter((id) => id !== feeId) : [...current, feeId]));
  };

  const toggleClubId = (clubId: number) => {
    setSelectedClubIds((current) =>
      current.includes(clubId) ? current.filter((id) => id !== clubId) : [...current, clubId],
    );
  };

  const submitBilling = async () => {
    if (selectedFeeIds.length === 0) {
      setErrorMessage(t("clubFeeBillingNoFees"));
      return;
    }
    setErrorMessage(null);
    setSuccessMessage(null);
    setIsBilling(true);
    try {
      const result = await createClubFeeBilling({
        fee_type_ids: selectedFeeIds,
        club_ids: billAllActiveClubs ? undefined : selectedClubIds,
        billed_on: billingDate,
        period_year: chargesYear ?? new Date().getFullYear(),
        rebill: billingRebill,
        recurring: billingRecurring,
        recurrence: billingRecurring ? billingRecurrence : null,
      });
      const skipped = result.skipped ?? [];
      const skippedPaid = skipped.filter((row) => row.reason === "paid").length;
      const skippedCount = skipped.length;
      const rebilledCount = result.rebilled?.length ?? 0;
      if (rebilledCount > 0) {
        setSuccessMessage(t("clubFeeBillingSuccessRebill", { count: result.invoice_count, rebilled: rebilledCount }));
      } else if (result.invoice_count === 0 && skippedPaid === skippedCount && skippedPaid > 0) {
        setSuccessMessage(t("clubFeeBillingSkippedPaid", { skipped: skippedPaid }));
      } else if (skippedCount > 0) {
        setSuccessMessage(t("clubFeeBillingSuccessWithSkip", { count: result.invoice_count, skipped: skippedCount }));
      } else {
        setSuccessMessage(t("clubFeeBillingSuccess", { count: result.invoice_count }));
      }
      await loadCatalog();
      if (chargesYear !== null) {
        const status = await getClubFeeBillingStatus(chargesYear);
        setBillingCharges(status.charges);
      }
      setPreview(null);
      setConfirmOpen(false);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("clubFeeBillingError"));
    } finally {
      setIsBilling(false);
    }
  };

  const toggleClubActive = async (club: Club, nextActive: boolean) => {
    setErrorMessage(null);
    try {
      const updated = await updateClub(club.id, { is_active: nextActive });
      setClubs((current) => current.map((item) => (item.id === club.id ? { ...item, ...updated } : item)));
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("clubFeeBillingError"));
    }
  };

  const toggleSchedule = async (schedule: ClubFeeBillingSchedule) => {
    setErrorMessage(null);
    try {
      await updateClubFeeBillingSchedule(schedule.id, { is_active: !schedule.is_active });
      await loadCatalog();
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("clubFeeBillingError"));
    }
  };

  return (
    <>
      <ActionNotices
        error={errorMessage}
        success={successMessage}
        onDismiss={() => {
          setErrorMessage(null);
          setSuccessMessage(null);
        }}
      />
      <div className="space-y-3">
        <div className="grid gap-4 sm:grid-cols-3">
          <div className="app-panel p-3">
            <div className="flex items-center gap-2 text-muted">
              <CalendarDays className="h-4 w-4" />
              <p className="text-xs font-medium uppercase tracking-wide">{t("clubFeeBillingYearLabel")}</p>
            </div>
            <p className="mt-2 text-2xl font-semibold tracking-tight text-foreground">{billingYear || "—"}</p>
            <p className="mt-1 text-xs text-muted">{t("clubFeeBillingYearHint")}</p>
          </div>
          <div className="app-panel p-3">
            <div className="flex items-center gap-2 text-muted">
              <Building2 className="h-4 w-4" />
              <p className="text-xs font-medium uppercase tracking-wide">{t("clubFeeBillingSummaryClubs")}</p>
            </div>
            <p className="mt-2 text-2xl font-semibold tracking-tight text-foreground">{selectedClubCount}</p>
            <p className="mt-1 text-xs text-muted">
              {billAllActiveClubs ? t("clubFeeBillingAllActiveClubs") : t("clubFeeBillingPickClubs")}
            </p>
          </div>
          <div className="app-panel p-3">
            <div className="flex items-center gap-2 text-muted">
              <Receipt className="h-4 w-4" />
              <p className="text-xs font-medium uppercase tracking-wide">{t("clubFeeBillingSummaryBilled")}</p>
            </div>
            <p className="mt-2 text-2xl font-semibold tracking-tight text-foreground">{billedCount}</p>
            <p className="mt-1 text-xs text-muted">{t("clubFeeAlreadyBilledTitle", { year: billingYear || "—" })}</p>
          </div>
        </div>

        <FormPanel>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="text-section text-foreground">{t("clubFeeBillingTitle")}</h2>
              <p className="mt-1 max-w-2xl text-sm text-muted">{t("clubFeeBillingSubtitle")}</p>
            </div>
            <Button type="button" variant="outline" onClick={() => void reviewBilling()} disabled={isReviewing}>
              {isReviewing ? t("refreshingAction") : t("clubFeeBillingReview")}
            </Button>
          </div>

          <div className="mt-6 grid gap-4 rounded-[var(--radius-card)] border border-border bg-secondary/50 p-4 md:grid-cols-3">
            <div className="space-y-2">
              <Label htmlFor="billing-year">{t("clubFeeBillingYearLabel")}</Label>
              <Input
                id="billing-year"
                value={billingYear}
                onChange={(event) => setBillingYear(event.target.value.replace(/\D/g, "").slice(0, 4))}
                inputMode="numeric"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="billing-date">{t("clubFeeBillingDateLabel")}</Label>
              <Input id="billing-date" type="date" value={billingDate} onChange={(event) => setBillingDate(event.target.value)} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="billing-recurring">{t("clubFeeBillingRecurringLabel")}</Label>
              <label className="flex min-h-[var(--control-height)] items-center gap-2 rounded-[var(--radius-form)] border border-border bg-surface px-3 text-sm">
                <Checkbox
                  id="billing-recurring"
                  checked={billingRecurring}
                  onCheckedChange={(value) => setBillingRecurring(Boolean(value))}
                />
                <Repeat className="h-4 w-4 text-muted" />
                <span>{t("clubFeeBillingRecurringLabel")}</span>
              </label>
              {billingRecurring ? (
                <Select value={billingRecurrence} onValueChange={(value) => setBillingRecurrence(value as "monthly" | "annual")}>
                  <SelectTrigger aria-label={t("clubFeeBillingRecurrenceLabel")}>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="monthly">{t("clubFeeBillingRecurrenceMonthly")}</SelectItem>
                    <SelectItem value="annual">{t("clubFeeBillingRecurrenceAnnual")}</SelectItem>
                  </SelectContent>
                </Select>
              ) : null}
            </div>
          </div>

          <div className="mt-6">
            <p className="inline-flex items-center gap-1 text-sm font-medium text-foreground">
              {t("clubFeeBillingFeesLabel")}
              {activeFees.some((fee) => fee.current_pricing_type === "per_active_member") ? (
                <InfoHint size="compact" ariaLabel={common("aboutTitle", { title: t("moduleFeePricingPerMember") })}>
                  {t("moduleFeePerMemberHint")}
                </InfoHint>
              ) : null}
            </p>
            {activeFees.length === 0 ? (
              <p className="mt-3 text-sm text-muted">{t("clubFeeEmptySubtitle")}</p>
            ) : (
              <div className="mt-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {activeFees.map((fee) => {
                  const selected = selectedFeeIds.includes(fee.id);
                  const hasAmount = Boolean(fee.current_amount);
                  return (
                    <button
                      key={fee.id}
                      type="button"
                      onClick={() => toggleFeeId(fee.id)}
                      className={cn(
                        "rounded-[var(--radius-card)] border p-4 text-left transition-colors",
                        selected ? "border-primary bg-[var(--accent-soft)]" : "border-border bg-surface hover:border-primary/40",
                      )}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <p className="text-sm font-semibold text-foreground">{feeDisplayName(fee)}</p>
                        {selected ? (
                          <span className="inline-flex h-5 items-center gap-1 rounded-[var(--radius-chip)] bg-primary px-1.5 text-xs font-medium uppercase tracking-wide text-primary-foreground">
                            <Check className="h-3 w-3" />
                            {t("clubFeeBillingFeeSelected")}
                          </span>
                        ) : null}
                      </div>
                      <p className="mt-2 text-lg font-semibold text-foreground">
                        {hasAmount ? (
                          fee.current_pricing_type === "per_active_member" ? (
                            <ModulePriceText
                              amount={fee.current_amount ?? ""}
                              currency={fee.current_currency}
                              pricingType={fee.current_pricing_type}
                              minimumAmount={fee.current_minimum_amount}
                              showMinimum
                            />
                          ) : (
                            `${fee.current_amount} ${fee.current_currency ?? "EUR"}`
                          )
                        ) : (
                          t("clubFeeNoAmountLabel")
                        )}
                      </p>
                      {fee.current_pricing_type === "per_active_member" ? null : (
                        <p className="mt-1 text-xs text-muted">{cadenceLabel(fee.cadence)}</p>
                      )}
                      <ModulePriceBounds
                        pricingType={fee.current_pricing_type}
                        amount={fee.current_amount}
                        currency={fee.current_currency}
                        minimumAmount={fee.current_pricing_type === "per_active_member" ? null : fee.current_minimum_amount}
                        maximumAmount={fee.current_maximum_amount}
                      />
                    </button>
                  );
                })}
              </div>
            )}
            {activeFees.some((fee) => selectedFeeIds.includes(fee.id) && fee.module_id) ? (
              <p className="mt-3 text-sm text-muted">{t("moduleFeeBillingHint")}</p>
            ) : null}
          </div>

          <div className="mt-6">
            <p className="text-sm font-medium text-foreground">{t("clubFeeBillingClubsLabel")}</p>
            <label className="mt-3 flex items-center gap-2 rounded-[var(--radius-form)] border border-border bg-secondary/40 px-3 py-2 text-sm">
              <Checkbox checked={billAllActiveClubs} onCheckedChange={(value) => setBillAllActiveClubs(Boolean(value))} />
              {t("clubFeeBillingAllActiveClubs")}
            </label>
            {!billAllActiveClubs ? (
              <div className="mt-3 grid gap-2 sm:grid-cols-2">
                {clubs.map((club) => {
                  const selected = selectedClubIds.includes(club.id);
                  return (
                    <label
                      key={club.id}
                      className={cn(
                        "flex items-center justify-between gap-3 rounded-[var(--radius-form)] border px-3 py-2 text-sm",
                        selected ? "border-primary bg-surface" : "border-border bg-surface",
                      )}
                    >
                      <span className="flex items-center gap-2">
                        <Checkbox checked={selected} onCheckedChange={() => toggleClubId(club.id)} />
                        {club.name}
                      </span>
                      <StatusBadge
                        label={club.is_active ? t("clubStatusActive") : t("clubStatusInactive")}
                        tone={club.is_active ? "success" : "neutral"}
                      />
                    </label>
                  );
                })}
              </div>
            ) : null}
          </div>

          <div
            className={cn(
              "mt-6 rounded-[var(--radius-card)] border px-3 py-2",
              billingRebill ? "border-[var(--warning)] bg-[var(--badge-warning-bg)]" : "border-border bg-secondary/40",
            )}
          >
            <label className="flex items-start gap-2 text-sm">
              <Checkbox checked={billingRebill} onCheckedChange={(value) => setBillingRebill(Boolean(value))} className="mt-0.5" />
              <span>
                <span className="flex items-center gap-2 font-medium text-foreground">
                  <TriangleAlert className="h-4 w-4" />
                  {t("clubFeeBillingRebillLabel")}
                </span>
                <span className="mt-1 block text-xs text-muted">{t("clubFeeBillingRebillHint")}</span>
              </span>
            </label>
          </div>

          {preview ? (
            <div className="mt-6 space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <p className="text-sm text-foreground">
                  {t("billClubsPreviewSummary", {
                    invoices: preview.invoice_count,
                    total: preview.total,
                    currency: preview.currency,
                    skipped: preview.skipped.length,
                    emails: preview.email_count,
                  })}
                </p>
                <Button type="button" variant="primary" onClick={() => setConfirmOpen(true)} disabled={isBilling}>
                  {t("clubFeeBillingSubmit")}
                </Button>
              </div>
              <div>
                <p className="mb-2 text-sm font-medium text-foreground">{t("billClubsPreviewInvoices")}</p>
                {preview.invoices.length === 0 ? (
                  <p className="text-sm text-muted">{t("billClubsPreviewEmpty")}</p>
                ) : (
                  <EntityTable
                    embedded
                    columns={[
                      { key: "club_name", header: t("clubLabel") },
                      {
                        key: "fees",
                        header: t("billClubsPreviewFees"),
                        render: (row) => row.fees.map((fee) => fee.fee_name).join(", "),
                      },
                      {
                        key: "amount",
                        header: t("billClubsPreviewAmount"),
                        render: (row) => `${row.amount} ${row.currency}`,
                      },
                    ]}
                    rows={preview.invoices.map((row) => ({ ...row, id: row.club_id }))}
                  />
                )}
              </div>
              {preview.skipped.length > 0 ? (
                <div>
                  <p className="mb-2 text-sm font-medium text-foreground">{t("billClubsPreviewSkipped")}</p>
                  <EntityTable
                    embedded
                    columns={[
                      { key: "club_name", header: t("clubLabel") },
                      { key: "fee_name", header: t("billClubsPreviewFees") },
                      {
                        key: "reason",
                        header: t("statusLabel"),
                        render: (row) => <StatusBadge label={skipReason(row.reason)} tone="neutral" />,
                      },
                    ]}
                    rows={preview.skipped.map((row, index) => ({
                      ...row,
                      id: `${row.club_id}-${row.fee_type_id ?? "club"}-${row.reason}-${index}`,
                    }))}
                  />
                </div>
              ) : null}
            </div>
          ) : null}

          <div className="mt-6">
            <p className="mb-3 text-sm font-medium text-foreground">{t("clubFeeAlreadyBilledTitle", { year: billingYear || "—" })}</p>
            {billingCharges.length === 0 ? (
              <p className="text-sm text-muted">{t("clubFeeBillingNoneYet")}</p>
            ) : (
              <EntityTable
                columns={[
                  { key: "club_name", header: t("clubLabel") },
                  { key: "fee_name", header: t("invoiceItemLabel") },
                  { key: "invoice_number", header: t("invoiceNumberLabel") },
                  {
                    key: "invoice_status",
                    header: t("statusLabel"),
                    render: (row: ClubFeeChargeStatus & { id: string }) => (
                      <StatusBadge
                        label={row.invoice_status === "paid" ? t("clubFeeInvoicePaid") : t("clubFeeInvoiceIssued")}
                        tone={row.invoice_status === "paid" ? "success" : "warning"}
                      />
                    ),
                  },
                ]}
                rows={billingCharges.map((row) => ({
                  ...row,
                  id: `${row.invoice_number}-${row.fee_type_id}-${row.club_id}`,
                }))}
              />
            )}
          </div>
        </FormPanel>

        <FormPanel>
          <h2 className="text-section text-foreground">{t("clubFeeBillingClubsLabel")}</h2>
          <p className="mt-1 text-sm text-muted">{t("clubStatusHint")}</p>
          <div className="mt-3">
            {clubs.length === 0 ? (
              <p className="text-sm text-muted">{t("clubFeeBillingPickClubs")}</p>
            ) : (
              <EntityTable
                columns={[
                  { key: "name", header: t("clubLabel") },
                  {
                    key: "is_active",
                    header: t("statusLabel"),
                    render: (club: Club) => (
                      <StatusBadge
                        label={club.is_active ? t("clubStatusActive") : t("clubStatusInactive")}
                        tone={club.is_active ? "success" : "neutral"}
                      />
                    ),
                  },
                  {
                    key: "actions",
                    header: t("actionLabel"),
                    render: (club: Club) => (
                      <Button variant="outline" size="sm" onClick={() => void toggleClubActive(club, !club.is_active)}>
                        {club.is_active ? t("clubStatusInactive") : t("clubStatusActive")}
                      </Button>
                    ),
                  },
                ]}
                rows={clubs}
              />
            )}
          </div>
        </FormPanel>

        <ClubModuleOrder
          clubs={clubs.filter((club) => club.is_active).map((club) => ({ id: club.id, name: club.name }))}
          allowUnentitled
          invoicePath={(invoiceId) => `/${locale}/dashboard/ltf-finance/invoices/${invoiceId}`}
        />

        <FormPanel>
          <h2 className="text-section text-foreground">{t("clubFeeSchedulesTitle")}</h2>
          {schedules.length === 0 ? (
            <p className="mt-3 text-sm text-muted">{t("clubFeeSchedulesEmpty")}</p>
          ) : (
            <div className="mt-4 grid gap-3 md:grid-cols-2">
              {schedules.map((schedule) => (
                <div
                  key={schedule.id}
                  className="flex items-center justify-between gap-3 rounded-[var(--radius-card)] border border-border bg-secondary/40 px-3 py-2"
                >
                  <div>
                    <p className="text-sm font-semibold text-foreground">{schedule.fee_type_name}</p>
                    <p className="mt-1 text-xs text-muted">
                      {schedule.recurrence === "monthly"
                        ? t("clubFeeBillingRecurrenceMonthly")
                        : t("clubFeeBillingRecurrenceAnnual")}
                      {" · "}
                      {t("clubFeeScheduleNextLabel")}: {formatDisplayDate(schedule.next_run_on)}
                    </p>
                  </div>
                  <Button variant="outline" size="sm" onClick={() => void toggleSchedule(schedule)}>
                    {schedule.is_active ? t("clubFeeSchedulePause") : t("clubFeeScheduleResume")}
                  </Button>
                </div>
              ))}
            </div>
          )}
        </FormPanel>
      </div>
      {preview ? (
        <Modal
          isOpen={confirmOpen}
          onClose={() => setConfirmOpen(false)}
          title={t("billClubsConfirmTitle")}
          description={t("billClubsPreviewSummary", {
            invoices: preview.invoice_count,
            total: preview.total,
            currency: preview.currency,
            skipped: preview.skipped.length,
            emails: preview.email_count,
          })}
        >
          {preview.void_count > 0 ? (
            <p className="rounded-[var(--radius-card)] border border-[var(--warning)] bg-[var(--badge-warning-bg)] px-3 py-2 text-sm text-foreground">
              {t("billClubsVoidWarning", { count: preview.void_count })}
            </p>
          ) : null}
          <div className="mt-6 flex flex-wrap justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setConfirmOpen(false)}>
              {t("billClubsCancel")}
            </Button>
            <Button type="button" variant="primary" onClick={() => void submitBilling()} disabled={isBilling}>
              {t("clubFeeBillingSubmit")}
            </Button>
          </div>
        </Modal>
      ) : null}
    </>
  );
}
