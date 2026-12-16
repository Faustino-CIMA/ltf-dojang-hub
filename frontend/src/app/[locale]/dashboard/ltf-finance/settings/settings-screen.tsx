"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import {
  Boxes,
  CircleDollarSign,
  Hash,
  IdCard,
  Pencil,
  Receipt,
  Trash2,
  Wallet,
} from "lucide-react";

import { EmptyState } from "@/components/club-admin/empty-state";
import { EntityTable } from "@/components/club-admin/entity-table";
import type { TableSort } from "@/lib/table-sort";
import { LtfFinanceLayout } from "@/components/ltf-finance/ltf-finance-layout";
import { Button } from "@/components/ui/button";
import { DeleteConfirmModal } from "@/components/ui/delete-confirm-modal";
import { RowActionMenu } from "@/components/ui/row-action-menu";
import { ClubFeeFormPanel, type ClubFeeDraft } from "@/components/ltf-finance/club-fee-panel";
import { LicenseTypeFormPanel } from "@/components/ltf-finance/license-type-panels";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  ActionNotices,
  FormPanel,
  ListActionsRow,
  ListToolbarPanel,
  PageNotice,
} from "@/components/ui/list-page-chrome";
import { StatusBadge } from "@/components/ui/status-badge";
import { InfoHint } from "@/components/ui/info-hint";
import { UnderlineTabs } from "@/components/ui/underline-tabs";
import { LicenseNumberingPanel } from "@/components/ltf-admin/license-numbering-panel";
import {
  ClubFeeCadence,
  ClubFeePrice,
  ClubFeeType,
  FinanceLicenseType,
  LicensePrice,
  ModuleBundle,
  ModuleSubscriptionSettings,
  createClubFeePrice,
  createClubFeeType,
  createLicensePrice,
  deleteClubFeeType,
  deleteFinanceLicenseType,
  updateClubFeeType,
  getClubFeePrices,
  getClubFeeTypes,
  getFinanceLicenseTypes,
  getLicensePrices,
  getModuleBundles,
  getModuleSubscriptionSettings,
  createModuleBundle,
  updateModuleBundle,
  deleteModuleBundle,
  updateModuleSubscriptionSettings,
} from "@/lib/ltf-finance-api";
import { ModuleBundlesPanel, ModuleSubscriptionSettingsCard } from "@/components/ltf-finance/module-bundles-panel";
import { LicensePricesPanel } from "@/components/ltf-finance/license-prices-panel";
import { ModuleFeesPanel } from "@/components/ltf-finance/module-fees-panel";
import { PaymentReceptionsDesk } from "@/components/finance/payment-receptions-desk";
import { formatDisplayDate, formatDisplayDateTime, luxembourgTodayIso } from "@/lib/date-display";
import { normalizeLicensePriceAmount } from "@/lib/license-price-rows";
import {
  financeSettingsQuery,
  legacyLicenseSection,
  parseFinanceSettingsTab,
  visibleLicenseSection,
  type FinanceSettingsTab,
  type LicenseSettingsSection,
} from "@/lib/ltf-finance-settings-tabs";

function formatWindow(startMonth: number, startDay: number, endMonth: number, endDay: number) {
  return `${String(startDay).padStart(2, "0")}/${String(startMonth).padStart(2, "0")} - ${String(
    endDay
  ).padStart(2, "0")}/${String(endMonth).padStart(2, "0")}`;
}

type PriceDraft = {
  amount: string;
  effectiveFrom: string;
};

export default function LtfFinanceLicenseSettingsPage() {
  const t = useTranslations("LtfFinance");
  const common = useTranslations("Common");
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const missingPriceIssue = searchParams.get("issue") === "missing_price";
  const activeTab = parseFinanceSettingsTab(searchParams.get("tab"));
  const licenseSection = visibleLicenseSection(searchParams.get("section"), searchParams.get("tab"));
  const [licenseTypes, setLicenseTypes] = useState<FinanceLicenseType[]>([]);
  const [prices, setPrices] = useState<LicensePrice[]>([]);
  const [clubFeeTypes, setClubFeeTypes] = useState<ClubFeeType[]>([]);
  const [clubFeePrices, setClubFeePrices] = useState<ClubFeePrice[]>([]);
  const [moduleBundles, setModuleBundles] = useState<ModuleBundle[]>([]);
  const [subscriptionSettings, setSubscriptionSettings] = useState<ModuleSubscriptionSettings | null>(null);
  const [bundleSettingsOpen, setBundleSettingsOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [typePanel, setTypePanel] = useState<{ mode: "create" } | { mode: "edit"; id: number } | null>(null);
  const [typeSort, setTypeSort] = useState<TableSort | null>(null);
  const [feePriceSorts, setFeePriceSorts] = useState<Record<number, TableSort | null>>({});
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const [isDeleteOpen, setIsDeleteOpen] = useState(false);
  const [licenseTypeToDelete, setLicenseTypeToDelete] = useState<FinanceLicenseType | null>(null);
  const [feeTypeToDelete, setFeeTypeToDelete] = useState<ClubFeeType | null>(null);

  const [feePriceDrafts, setFeePriceDrafts] = useState<Record<number, PriceDraft>>({});
  const [savingFeePriceByType, setSavingFeePriceByType] = useState<Record<number, boolean>>({});
  const [feeEditor, setFeeEditor] = useState<ClubFeeType | "new" | null>(null);
  const [isSavingFee, setIsSavingFee] = useState(false);

  const replaceSettingsQuery = useCallback(
    (tab: FinanceSettingsTab, section: LicenseSettingsSection) => {
      const nextQuery = financeSettingsQuery(tab, section, searchParams);
      if (nextQuery === searchParams.toString()) {
        return;
      }
      router.replace(`${pathname}${nextQuery ? `?${nextQuery}` : ""}`, { scroll: false });
    },
    [pathname, router, searchParams],
  );

  useEffect(() => {
    const legacy = legacyLicenseSection(searchParams.get("tab"));
    const create = searchParams.get("create");
    const edit = searchParams.get("edit");
    const orderingWindow = searchParams.get("window");
    if (!legacy && !create && !edit && !orderingWindow) {
      return;
    }
    if (create) {
      setTypePanel({ mode: "create" });
    }
    const linkedId = Number(edit || orderingWindow);
    if ((edit || orderingWindow) && Number.isInteger(linkedId) && linkedId > 0) {
      setTypePanel({ mode: "edit", id: linkedId });
    }
    const next = new URLSearchParams(searchParams.toString());
    next.delete("create");
    next.delete("edit");
    next.delete("window");
    const openType = Boolean(create || edit || orderingWindow);
    next.delete("tab");
    if (openType || legacy === "license-types") {
      next.delete("section");
    } else if (legacy) {
      next.set("section", legacy);
    }
    const nextQuery = next.toString();
    if (nextQuery === searchParams.toString()) {
      return;
    }
    router.replace(`${pathname}${nextQuery ? `?${nextQuery}` : ""}`, { scroll: false });
  }, [pathname, router, searchParams]);

  const setActiveTab = useCallback(
    (tab: FinanceSettingsTab) => {
      const section = visibleLicenseSection(searchParams.get("section"), null);
      replaceSettingsQuery(tab, section);
    },
    [replaceSettingsQuery, searchParams],
  );

  const setLicenseSection = useCallback(
    (section: LicenseSettingsSection) => {
      replaceSettingsQuery("licenses", section);
    },
    [replaceSettingsQuery],
  );

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const [
        licenseTypesResponse,
        pricesResponse,
        feeTypesResponse,
        feePricesResponse,
        bundlesResponse,
        subscriptionResponse,
      ] = await Promise.all([
          getFinanceLicenseTypes(),
          getLicensePrices(),
          getClubFeeTypes(),
          getClubFeePrices(),
          getModuleBundles(),
          getModuleSubscriptionSettings(),
        ]);
      setLicenseTypes(licenseTypesResponse);
      setPrices(pricesResponse);
      setClubFeeTypes(feeTypesResponse);
      setClubFeePrices(feePricesResponse);
      setModuleBundles(bundlesResponse);
      setSubscriptionSettings(subscriptionResponse);
      setFeePriceDrafts((previous) => {
        const next: Record<number, PriceDraft> = {};
        feeTypesResponse.forEach((feeType) => {
          next[feeType.id] = previous[feeType.id] ?? {
            amount: "",
            effectiveFrom: "",
          };
        });
        return next;
      });
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("licenseSettingsLoadError"));
    } finally {
      setIsLoading(false);
    }
  }, [t]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const filteredLicenseTypes = useMemo(() => {
    const today = luxembourgTodayIso();
    const pricedTypeIds = new Set(
      prices
        .filter((price) => price.effective_from <= today)
        .map((price) => price.license_type)
    );
    const normalized = searchQuery.trim().toLowerCase();
    return licenseTypes.filter((licenseType) => {
      if (missingPriceIssue && pricedTypeIds.has(licenseType.id)) {
        return false;
      }
      if (!normalized) {
        return true;
      }
      return (
        licenseType.name.toLowerCase().includes(normalized) ||
        licenseType.code.toLowerCase().includes(normalized)
      );
    });
  }, [licenseTypes, missingPriceIssue, prices, searchQuery]);

  const openDeleteTypeModal = (licenseType: FinanceLicenseType) => {
    setFeeTypeToDelete(null);
    setLicenseTypeToDelete(licenseType);
    setIsDeleteOpen(true);
  };

  const confirmDeleteType = async () => {
    if (!licenseTypeToDelete) {
      return;
    }
    setErrorMessage(null);
    setSuccessMessage(null);
    try {
      const removed = await deleteFinanceLicenseType(licenseTypeToDelete.id);
      const removedName = licenseTypeToDelete.name;
      setIsDeleteOpen(false);
      setLicenseTypeToDelete(null);
      setSuccessMessage(
        removed?.archived
          ? t("licenseTypeArchivedMessage", { name: removedName })
          : t("licenseTypeDeletedMessage"),
      );
      await loadData();
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("licenseTypeDeleteError"));
    }
  };

  const savePrice = async (
    licenseTypeId: number,
    draft: { amount: string; effectiveFrom: string; currency: string },
  ) => {
    setErrorMessage(null);
    setSuccessMessage(null);
    try {
      await createLicensePrice({
        license_type: licenseTypeId,
        amount: normalizeLicensePriceAmount(draft.amount),
        currency: draft.currency,
        effective_from: draft.effectiveFrom || undefined,
      });
      setSuccessMessage(t("priceSaved"));
      await loadData();
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("priceSaveError"));
      throw error;
    }
  };

  const pricesByFeeType = useMemo(() => {
    const grouped: Record<number, ClubFeePrice[]> = {};
    clubFeeTypes.forEach((feeType) => {
      grouped[feeType.id] = [];
    });
    clubFeePrices.forEach((price) => {
      if (!grouped[price.fee_type]) {
        grouped[price.fee_type] = [];
      }
      grouped[price.fee_type].push(price);
    });
    Object.keys(grouped).forEach((feeTypeId) => {
      grouped[Number(feeTypeId)].sort((left, right) => {
        const byEffectiveDate = right.effective_from.localeCompare(left.effective_from);
        if (byEffectiveDate !== 0) {
          return byEffectiveDate;
        }
        return right.created_at.localeCompare(left.created_at);
      });
    });
    return grouped;
  }, [clubFeePrices, clubFeeTypes]);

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

  const catalogFees = useMemo(
    () => clubFeeTypes.filter((fee) => !fee.module_id),
    [clubFeeTypes]
  );
  const moduleFees = useMemo(
    () => clubFeeTypes.filter((fee) => Boolean(fee.module_id)),
    [clubFeeTypes]
  );
  const updateFeePriceDraft = (feeTypeId: number, patch: Partial<PriceDraft>) => {
    setFeePriceDrafts((previous) => ({
      ...previous,
      [feeTypeId]: {
        amount: previous[feeTypeId]?.amount ?? "",
        effectiveFrom: previous[feeTypeId]?.effectiveFrom ?? "",
        ...patch,
      },
    }));
  };

  const saveFeeEditor = async (draft: ClubFeeDraft) => {
    setErrorMessage(null);
    setSuccessMessage(null);
    setIsSavingFee(true);
    const creating = feeEditor === "new";
    try {
      const amount = draft.amount.trim();
      if (creating) {
        await createClubFeeType({
          name: draft.name,
          description: draft.description,
          cadence: draft.cadence,
          is_active: draft.isActive,
          initial_amount: amount || undefined,
          initial_currency: "EUR",
        });
        setSuccessMessage(t("clubFeeCreatedMessage"));
      } else if (feeEditor) {
        const amountChanged = amount !== (feeEditor.current_amount ?? "");
        await updateClubFeeType(feeEditor.id, {
          name: draft.name,
          description: draft.description,
          cadence: draft.cadence,
          is_active: draft.isActive,
          ...(amountChanged && amount ? { initial_amount: amount, initial_currency: "EUR" } : {}),
        });
        setSuccessMessage(t("clubFeeUpdatedMessage"));
      }
      setFeeEditor(null);
      await loadData();
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t(creating ? "clubFeeCreateError" : "clubFeeUpdateError"));
    } finally {
      setIsSavingFee(false);
    }
  };

  const saveFeePrice = async (feeTypeId: number) => {
    const draft = feePriceDrafts[feeTypeId] ?? { amount: "", effectiveFrom: "" };
    if (!draft.amount.trim()) {
      setErrorMessage(t("priceAmountRequiredError"));
      return;
    }
    const currentPrice = pricesByFeeType[feeTypeId]?.[0] ?? null;
    setErrorMessage(null);
    setSuccessMessage(null);
    setSavingFeePriceByType((previous) => ({ ...previous, [feeTypeId]: true }));
    try {
      await createClubFeePrice({
        fee_type: feeTypeId,
        amount: draft.amount,
        currency: currentPrice?.currency ?? "EUR",
        effective_from: draft.effectiveFrom || undefined,
      });
      updateFeePriceDraft(feeTypeId, { amount: "", effectiveFrom: "" });
      setSuccessMessage(t("clubFeePriceSaved"));
      await loadData();
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("clubFeePriceSaveError"));
    } finally {
      setSavingFeePriceByType((previous) => ({ ...previous, [feeTypeId]: false }));
    }
  };

  const confirmDelete = async () => {
    if (licenseTypeToDelete) {
      await confirmDeleteType();
      return;
    }
    if (!feeTypeToDelete) {
      return;
    }
    setErrorMessage(null);
    setSuccessMessage(null);
    try {
      await deleteClubFeeType(feeTypeToDelete.id);
      setIsDeleteOpen(false);
      setFeeTypeToDelete(null);
      setSuccessMessage(t("clubFeeDeletedMessage"));
      await loadData();
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("clubFeeDeleteError"));
    }
  };

  return (
    <LtfFinanceLayout title={t("licenseSettingsTitle")} subtitle={t("licenseSettingsSubtitle")}>
      <ActionNotices error={errorMessage} success={successMessage} onDismiss={() => { setErrorMessage(null); setSuccessMessage(null); }} />
      {missingPriceIssue ? (
        <PageNotice tone="info">{t("missingActivePriceFilterMessage")}</PageNotice>
      ) : null}

      <UnderlineTabs
        idPrefix="finance-settings"
        ariaLabel={t("settingsTabsAriaLabel")}
        value={activeTab}
        onChange={setActiveTab}
        options={[
          { value: "licenses", label: t("settingsTabLicenses"), icon: IdCard },
          { value: "club-fees", label: t("settingsTabClubFees"), icon: Receipt },
          { value: "module-fees", label: t("settingsTabModuleFees"), icon: Boxes },
          { value: "payments", label: t("settingsTabPayments"), icon: Wallet },
        ]}
      />

      {activeTab === "payments" ? <PaymentReceptionsDesk /> : null}

      {activeTab === "licenses" ? (
      <div className="space-y-3">
      <UnderlineTabs
        idPrefix="finance-license-settings"
        ariaLabel={t("settingsLicensesTabsAriaLabel")}
        value={licenseSection}
        onChange={setLicenseSection}
        options={[
          { value: "license-types", label: t("settingsTabLicenseTypes"), icon: IdCard },
          { value: "license-prices", label: t("settingsTabLicensePrices"), icon: CircleDollarSign },
          { value: "license-numbering", label: t("settingsTabLicenseNumbering"), icon: Hash },
        ]}
      />

      {licenseSection === "license-numbering" ? <LicenseNumberingPanel /> : null}

      {licenseSection === "license-types" ? (
      <div className="space-y-3">
      <div className="flex flex-col gap-3">
        <ListToolbarPanel
          search={
            <Input
              className="w-full max-w-xs"
              placeholder={t("searchLicenseTypesPlaceholder")}
              aria-label={t("searchLicenseTypesPlaceholder")}
              value={searchQuery}
              onChange={(event) => setSearchQuery(event.target.value)}
            />
          }
        />
        <ListActionsRow
          actions={
            <div className="flex items-center gap-2">
              <InfoHint ariaLabel={common("aboutTitle", { title: t("settingsTabLicenseTypes") })}>
                {common("licenseTypeArchiveHint")}
              </InfoHint>
              <Button
                variant="primary"
                onClick={() => setTypePanel({ mode: "create" })}
              >
                {t("createLicenseType")}
              </Button>
            </div>
          }
        />
      </div>

      <div>
        {isLoading ? (
          <EmptyState title={t("loadingTitle")} description={t("loadingSubtitle")} loading />
        ) : filteredLicenseTypes.length === 0 ? (
          <EmptyState title={t("noLicenseTypesTitle")} description={t("noLicenseTypesSubtitle")} />
        ) : (
          <EntityTable
            clientSort
            sort={typeSort}
            onSortChange={setTypeSort}
            columns={[
              { key: "name", header: t("licenseTypeNameLabel"), sortable: true, sortValue: (row) => row.name },
              { key: "code", header: t("licenseTypeCodeLabel"), sortable: true, sortValue: (row) => row.code },
              {
                key: "validity",
                header: t("validityColumn"),
                sortable: true,
                sortValue: (licenseType: FinanceLicenseType) =>
                  licenseType.policy?.validity_mode === "duration"
                    ? (licenseType.policy.duration_years ?? 0) * 1000 + (licenseType.policy.duration_days ?? 0)
                    : 0,
                render: (licenseType: FinanceLicenseType) =>
                  licenseType.policy?.validity_mode === "duration"
                    ? t("durationSummary", {
                        years: licenseType.policy.duration_years ?? 0,
                        days: licenseType.policy.duration_days ?? 0,
                      })
                    : t("validityCalendarYearShort"),
              },
              {
                key: "current_window",
                header: t("currentYearWindowLabel"),
                sortable: true,
                sortValue: (licenseType: FinanceLicenseType) =>
                  licenseType.policy?.allow_current_year_order
                    ? formatWindow(
                        licenseType.policy.current_start_month,
                        licenseType.policy.current_start_day,
                        licenseType.policy.current_end_month,
                        licenseType.policy.current_end_day,
                      )
                    : "",
                render: (licenseType: FinanceLicenseType) =>
                  licenseType.policy?.allow_current_year_order
                    ? formatWindow(
                        licenseType.policy.current_start_month,
                        licenseType.policy.current_start_day,
                        licenseType.policy.current_end_month,
                        licenseType.policy.current_end_day
                      )
                    : t("windowDisabledLabel"),
              },
              {
                key: "next_window",
                header: t("nextYearWindowLabel"),
                render: (licenseType: FinanceLicenseType) =>
                  licenseType.policy?.allow_next_year_preorder
                    ? formatWindow(
                        licenseType.policy.next_start_month,
                        licenseType.policy.next_start_day,
                        licenseType.policy.next_end_month,
                        licenseType.policy.next_end_day
                      )
                    : t("windowDisabledLabel"),
              },
              {
                key: "actions",
                header: t("actionLabel"),
                render: (licenseType: FinanceLicenseType) => (
                  <div onClick={(event) => event.stopPropagation()}>
                    <RowActionMenu
                      label={common("rowActionsLabel")}
                      actions={[
                        {
                          key: "edit",
                        icon: <Pencil aria-hidden />,
                          label: t("editAction"),
                          onSelect: () => setTypePanel({ mode: "edit", id: licenseType.id }),
                        },
                        {
                          key: "delete",
                        icon: <Trash2 aria-hidden />,
                          label: t("deleteAction"),
                          destructive: true,
                          onSelect: () => openDeleteTypeModal(licenseType),
                        },
                      ]}
                    />
                  </div>
                ),
              },
            ]}
            rows={filteredLicenseTypes}
            onRowClick={(row) => setTypePanel({ mode: "edit", id: row.id })}
          />
        )}
      </div>
      </div>
      ) : null}

      {licenseSection === "license-prices" ? (
        <LicensePricesPanel
          licenseTypes={licenseTypes}
          prices={prices}
          today={luxembourgTodayIso()}
          onlyWithoutActivePrice={missingPriceIssue}
          onSave={savePrice}
        />
      ) : null}
      </div>
      ) : null}

      {activeTab === "club-fees" ? (
        <div className="space-y-3">
          <FormPanel>
            <div className="flex flex-wrap items-end justify-between gap-3">
              <p className="text-sm text-muted">{t("clubFeesSubtitle")}</p>
              <Button type="button" variant="primary" onClick={() => setFeeEditor("new")}>
                {t("clubFeeCreateAction")}
              </Button>
            </div>
          </FormPanel>

          {catalogFees.length === 0 ? (
            <EmptyState title={t("clubFeeEmptyTitle")} description={t("clubFeeEmptySubtitle")} />
          ) : (
            <div className="space-y-3">
              {catalogFees.map((feeType) => {
                const rows = pricesByFeeType[feeType.id] ?? [];
                const draft = feePriceDrafts[feeType.id] ?? { amount: "", effectiveFrom: "" };
                const isSavingFeePrice = Boolean(savingFeePriceByType[feeType.id]);
                const amountId = `club-fee-price-amount-${feeType.id}`;
                const effectiveFromId = `club-fee-price-from-${feeType.id}`;
                return (
                  <FormPanel key={feeType.id} className="space-y-3">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <h3 className="text-sm font-semibold text-foreground">{feeType.name}</h3>
                          {feeType.is_active ? null : (
                            <StatusBadge label={t("clubFeeInactiveLabel")} tone="neutral" />
                          )}
                        </div>
                        <p className="text-xs text-muted">
                          {cadenceLabel(feeType.cadence)}
                          {" · "}
                          {feeType.current_amount
                            ? `${feeType.current_amount} ${feeType.current_currency ?? "EUR"}`
                            : t("clubFeeNoAmountLabel")}
                        </p>
                        {feeType.description ? (
                          <p className="text-xs text-muted">{feeType.description}</p>
                        ) : null}
                      </div>
                      <div onClick={(event) => event.stopPropagation()}>
                        <RowActionMenu
                          label={common("rowActionsLabel")}
                          actions={[
                            {
                              key: "edit",
                              icon: <Pencil aria-hidden />,
                              label: t("clubFeeEditAction"),
                              onSelect: () => setFeeEditor(feeType),
                            },
                            {
                              key: "delete",
                              icon: <Trash2 aria-hidden />,
                              label: t("deleteAction"),
                              destructive: true,
                              onSelect: () => {
                                setFeeTypeToDelete(feeType);
                                setLicenseTypeToDelete(null);
                                setIsDeleteOpen(true);
                              },
                            },
                          ]}
                        />
                      </div>
                    </div>
                    {rows.length === 0 ? (
                      <p className="p-3 text-sm text-muted">{t("priceHistoryEmptySubtitle")}</p>
                    ) : (
                      <EntityTable
                        embedded
                        clientSort
                        sort={feePriceSorts[feeType.id] ?? null}
                        onSortChange={(sort) =>
                          setFeePriceSorts((current) => ({ ...current, [feeType.id]: sort }))
                        }
                        columns={[
                          {
                            key: "amount",
                            header: t("clubFeeAmountLabel"),
                            sortable: true,
                            sortValue: (row: ClubFeePrice) => Number(row.amount),
                            render: (row: ClubFeePrice) => `${row.amount} ${row.currency}`,
                          },
                          {
                            key: "effective_from",
                            header: t("priceEffectiveFromLabel"),
                            sortable: true,
                            sortValue: (row: ClubFeePrice) => row.effective_from,
                            render: (row: ClubFeePrice) => formatDisplayDate(row.effective_from),
                          },
                          {
                            key: "created_at",
                            header: t("createdAtLabel"),
                            sortable: true,
                            sortValue: (row: ClubFeePrice) => row.created_at,
                            render: (row: ClubFeePrice) => formatDisplayDateTime(row.created_at),
                          },
                        ]}
                        rows={rows}
                      />
                    )}
                    <div className="border-t border-border p-3">
                      <p className="mb-3 text-xs text-muted">{t("clubFeeNewPriceHint")}</p>
                      <div className="grid gap-3 md:grid-cols-3">
                        <div className="space-y-2">
                          <Label htmlFor={amountId}>{t("clubFeeAmountLabel")}</Label>
                          <Input
                            id={amountId}
                            value={draft.amount}
                            onChange={(event) =>
                              updateFeePriceDraft(feeType.id, { amount: event.target.value })
                            }
                            placeholder="0.00"
                            inputMode="decimal"
                          />
                        </div>
                        <div className="space-y-2">
                          <Label htmlFor={effectiveFromId}>{t("priceEffectiveFromLabel")}</Label>
                          <Input
                            id={effectiveFromId}
                            type="date"
                            value={draft.effectiveFrom}
                            onChange={(event) =>
                              updateFeePriceDraft(feeType.id, { effectiveFrom: event.target.value })
                            }
                          />
                        </div>
                        <div className="flex items-end">
                          <Button
                            type="button"
                            variant="outline"
                            onClick={() => void saveFeePrice(feeType.id)}
                            disabled={isSavingFeePrice}
                          >
                            {isSavingFeePrice ? t("priceSaving") : t("priceSaveButton")}
                          </Button>
                        </div>
                      </div>
                    </div>
                  </FormPanel>
                );
              })}
            </div>
          )}
        </div>
      ) : null}

      {activeTab === "module-fees" ? (
        <div className="space-y-3">
        <ModuleSubscriptionSettingsCard
          settings={subscriptionSettings}
          onOpen={() => setBundleSettingsOpen(true)}
        />
        <ModuleFeesPanel
          fees={moduleFees}
          prices={clubFeePrices}
          onNotice={(kind, message) => {
            if (kind === "error") {
              setErrorMessage(message);
              setSuccessMessage(null);
            } else {
              setSuccessMessage(message);
              setErrorMessage(null);
            }
          }}
          onCreate={async (draft) => {
            await createClubFeeType({
              module_id: draft.moduleId,
              cadence: "annual",
              is_active: true,
              initial_amount: draft.amount.trim(),
              initial_currency: "EUR",
              initial_effective_from: draft.effectiveFrom || undefined,
              initial_pricing_type: draft.pricingType,
              initial_minimum_amount: draft.minimum.trim() ? draft.minimum.trim() : null,
              initial_maximum_amount: draft.maximum.trim() ? draft.maximum.trim() : null,
            });
            await loadData();
          }}
          onSave={async (fee, draft) => {
            if (fee.is_active !== draft.isActive) {
              await updateClubFeeType(fee.id, { is_active: draft.isActive });
            }
            await createClubFeePrice({
              fee_type: fee.id,
              amount: draft.amount.trim(),
              currency: fee.current_currency ?? "EUR",
              effective_from: draft.effectiveFrom || undefined,
              pricing_type: draft.pricingType,
              minimum_amount: draft.minimum.trim() ? draft.minimum.trim() : null,
              maximum_amount: draft.maximum.trim() ? draft.maximum.trim() : null,
            });
            await loadData();
          }}
          onRemove={async (fee) => {
            const result = await deleteClubFeeType(fee.id);
            await loadData();
            if (result && result.is_active === false) {
              return "switched_off";
            }
            return "deleted";
          }}
        />
        <ModuleBundlesPanel
          bundles={moduleBundles}
          moduleFees={moduleFees}
          settings={subscriptionSettings}
          settingsOpen={bundleSettingsOpen}
          onSettingsOpenChange={setBundleSettingsOpen}
          onNotice={(kind, message) => {
            if (kind === "error") {
              setErrorMessage(message);
              setSuccessMessage(null);
            } else {
              setSuccessMessage(message);
              setErrorMessage(null);
            }
          }}
          onCreate={async (draft) => {
            await createModuleBundle({
              name: draft.name.trim(),
              description: draft.description.trim(),
              is_active: draft.isActive,
              modules: draft.moduleIds,
              initial_amount: draft.amount.trim(),
              initial_currency: "EUR",
              initial_effective_from: draft.effectiveFrom || undefined,
            });
            await loadData();
          }}
          onUpdate={async (bundle, draft) => {
            const amountChanged =
              draft.amount.trim() !== (bundle.current_amount ?? "") || Boolean(draft.effectiveFrom);
            await updateModuleBundle(bundle.id, {
              name: draft.name.trim(),
              description: draft.description.trim(),
              is_active: draft.isActive,
              modules: draft.moduleIds,
              ...(amountChanged
                ? {
                    initial_amount: draft.amount.trim(),
                    initial_currency: "EUR",
                    initial_effective_from: draft.effectiveFrom || undefined,
                  }
                : {}),
            });
            await loadData();
          }}
          onRemove={async (bundle) => {
            const result = await deleteModuleBundle(bundle.id);
            await loadData();
            if (result && result.is_active === false) {
              return "switched_off";
            }
            return "deleted";
          }}
          onSaveSettings={async (draft) => {
            await updateModuleSubscriptionSettings({
              subscription_months: Number(draft.subscription_months),
              renewal_notice_days: Number(draft.renewal_notice_days),
              payment_window_days: Number(draft.payment_window_days),
              payment_warning_days: Number(draft.payment_warning_days),
            });
            await loadData();
          }}
        />
        </div>
      ) : null}


      <ClubFeeFormPanel
        open={feeEditor !== null}
        fee={feeEditor && feeEditor !== "new" ? feeEditor : null}
        saving={isSavingFee}
        onClose={() => setFeeEditor(null)}
        onSubmit={saveFeeEditor}
      />
      <LicenseTypeFormPanel
        open={typePanel !== null}
        mode={typePanel?.mode ?? "create"}
        licenseTypeId={typePanel?.mode === "edit" ? typePanel.id : null}
        onClose={() => setTypePanel(null)}
        onSaved={async () => {
          setTypePanel(null);
          await loadData();
        }}
      />
      <DeleteConfirmModal
        isOpen={isDeleteOpen}
        title={common("deleteTitle", {
          item: feeTypeToDelete ? t("clubFeesTitle") : t("licenseTypeLabel"),
        })}
        description={
          licenseTypeToDelete?.in_use
            ? common("licenseTypeArchiveConfirm", { name: licenseTypeToDelete.name })
            : common("deleteDescriptionWithName", {
                name: feeTypeToDelete?.name ?? licenseTypeToDelete?.name ?? "",
              })
        }
        confirmLabel={common("deleteConfirmButton")}
        cancelLabel={common("deleteCancelButton")}
        onConfirm={() => {
          void confirmDelete();
        }}
        onCancel={() => {
          setIsDeleteOpen(false);
          setLicenseTypeToDelete(null);
          setFeeTypeToDelete(null);
        }}
      />
    </LtfFinanceLayout>
  );
}
