"use client";

import { Undo2 } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useTranslations } from "next-intl";

import { ClubAdminLayout } from "@/components/club-admin/club-admin-layout";
import { useFederationFeatures } from "@/lib/feature-flags";
import { LicenseCancellationModal } from "@/components/licenses/license-cancellation-modal";
import { LicenseStatusMark } from "@/components/licenses/license-status-mark";
import { StatusBadge } from "@/components/ui/status-badge";
import { RowActionMenu } from "@/components/ui/row-action-menu";
import { PrintLicenceCardsPanel } from "@/components/club-admin/print-licence-cards-panel";
import { EmptyState } from "@/components/club-admin/empty-state";
import { EntityTable } from "@/components/club-admin/entity-table";
import { ActionMenu } from "@/components/ui/action-menu";
import { Checkbox } from "@/components/ui/checkbox";
import { ActionNotices, PageSizeSelect, SelectionMeta } from "@/components/ui/list-page-chrome";
import { useListPage } from "@/components/ui/use-list-page";
import { useStaleWhileLoading } from "@/components/ui/use-stale-list";
import { useDeskLiveRefresh } from "@/lib/desk-live-refresh";
import { displayPageSize, readListPage } from "@/lib/list-page";
import { resolveAssignedClubId, useClubSelection } from "@/components/club-selection-provider";
import {
  License,
  LicenseType,
  Member,
  getClubs,
  getLicenseTypes,
  getLicensesPage,
  getMembersList,
} from "@/lib/club-admin-api";
import { apiRequest } from "@/lib/api";
import { formatDisplayDate } from "@/lib/date-display";
import { formatLicenseExpiry, licenseExpiryClass, licenseExpiryHint } from "@/lib/license-expiry";
import { formatFullName } from "@/lib/person-name";
import { toOrderingParam, type TableSort } from "@/lib/table-sort";
import { offPageSelectedCount, togglePageSelection, visibleHeaderCheck } from "@/lib/row-selection";
import { Button } from "@/components/ui/button";
import { FilterPills } from "@/components/ui/filter-pills";
import { Input } from "@/components/ui/input";

type LicenseStatusFilter = "all" | "active" | "pending" | "expired";

export default function ClubAdminLicensesPage() {
  const t = useTranslations("ClubAdmin");
  const common = useTranslations("Common");
  const pathname = usePathname();
  const router = useRouter();
  const locale = pathname?.split("/")[1] || "en";
  const { selectedClubId, setSelectedClubId } = useClubSelection();
  const [members, setMembers] = useState<Member[]>([]);
  const [licenses, setLicenses] = useState<License[]>([]);
  const [licenseTypes, setLicenseTypes] = useState<LicenseType[]>([]);
  const [searchInput, setSearchInput] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [licenseStatusFilter, setLicenseStatusFilter] = useState<LicenseStatusFilter>("all");
  const [pageSize, setPageSize] = useState("50");
  const [totalCount, setTotalCount] = useState(0);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const licenseList = useStaleWhileLoading("club-licenses", licenses, isLoading);
  const [tableSort, setTableSort] = useState<TableSort | null>(null);
  const [currentRole, setCurrentRole] = useState<string | null>(null);
  const [selectedLicenseIds, setSelectedLicenseIds] = useState<number[]>([]);
  const [printCardsOpen, setPrintCardsOpen] = useState(false);
  const [cancellationIds, setCancellationIds] = useState<number[]>([]);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const clubsMayPrint = useFederationFeatures().allow_clubs_print_license_cards;
  const ordering = toOrderingParam(tableSort);
  const [licenseFacetCounts, setLicenseFacetCounts] = useState({
    all: 0,
    active: 0,
    pending: 0,
    expired: 0,
  });

  const statusFilterParam = licenseStatusFilter === "all" ? undefined : licenseStatusFilter;
  const licensesListPageSize = displayPageSize(pageSize, totalCount);
  const [currentPage, setCurrentPage] = useListPage(
    [
      searchQuery,
      selectedClubId ?? "",
      pageSize,
      licenseStatusFilter,
      tableSort?.key ?? "",
      tableSort?.direction ?? "",
    ].join("|"),
  );

  const loadData = useCallback(async (options?: { silent?: boolean }) => {
    const silent = options?.silent ?? false;
    if (!silent) {
      setIsLoading(true);
      setErrorMessage(null);
    }
    try {
      const clubsResponse = await getClubs();
      const effectiveClubId = resolveAssignedClubId(clubsResponse, selectedClubId);
      if (effectiveClubId !== selectedClubId) {
        setSelectedClubId(effectiveClubId);
      }

      const licenseTypesPromise = getLicenseTypes();
      if (!effectiveClubId) {
        const licenseTypesResponse = await licenseTypesPromise;
        setLicenseTypes(licenseTypesResponse);
        setLicenses([]);
        setMembers([]);
        setTotalCount(0);
        setLicenseFacetCounts({ all: 0, active: 0, pending: 0, expired: 0 });
        return;
      }

      const q = searchQuery || undefined;
      const [licensesResponse, allCountRes, activeCountRes, pendingCountRes, expiredCountRes] =
        await Promise.all([
          readListPage(pageSize, currentPage, (page, size) =>
            getLicensesPage({
              page,
              pageSize: size,
              clubId: effectiveClubId,
              q,
              status: statusFilterParam,
              ordering,
            }),
          ),
          getLicensesPage({
            page: 1,
            pageSize: 1,
            clubId: effectiveClubId,
            q,
          }),
          getLicensesPage({
            page: 1,
            pageSize: 1,
            clubId: effectiveClubId,
            q,
            status: "active",
          }),
          getLicensesPage({
            page: 1,
            pageSize: 1,
            clubId: effectiveClubId,
            q,
            status: "pending",
          }),
          getLicensesPage({
            page: 1,
            pageSize: 1,
            clubId: effectiveClubId,
            q,
            status: "expired",
          }),
        ]);
      setLicenses(licensesResponse.results);
      setTotalCount(licensesResponse.count);
      setLicenseFacetCounts({
        all: allCountRes.count,
        active: activeCountRes.count,
        pending: pendingCountRes.count,
        expired: expiredCountRes.count,
      });

      const memberIds = Array.from(new Set(licensesResponse.results.map((license) => license.member)));
      if (memberIds.length > 0) {
        const membersResponse = await getMembersList({
          clubId: effectiveClubId,
          ids: memberIds,
        });
        setMembers(membersResponse);
      } else {
        setMembers([]);
      }

      const licenseTypesResponse = await licenseTypesPromise;
      setLicenseTypes(licenseTypesResponse);
    } catch (error) {
      if (!silent) {
        setErrorMessage(error instanceof Error ? error.message : "Failed to load licenses.");
      }
    } finally {
      if (!silent) {
        setIsLoading(false);
      }
    }
  }, [
    currentPage,
    pageSize,
    searchQuery,
    selectedClubId,
    setSelectedClubId,
    statusFilterParam,
    ordering,
  ]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  useDeskLiveRefresh(() => {
    void loadData({ silent: true });
  });

  useEffect(() => {
    let isMounted = true;
    apiRequest<{ role: string }>("/api/auth/me/")
      .then((me) => {
        if (isMounted) {
          setCurrentRole(me.role);
        }
      })
      .catch(() => {
        if (isMounted) {
          setCurrentRole(null);
        }
      });
    return () => {
      isMounted = false;
    };
  }, []);

  const canManageLicenses = currentRole === "club_admin";
  const visibleLicenseIds = licenses.map((license) => license.id);
  const headerCheck = visibleHeaderCheck(selectedLicenseIds, visibleLicenseIds);
  const otherPageCount = offPageSelectedCount(selectedLicenseIds, visibleLicenseIds);

  const toggleSelectAll = () => {
    setSelectedLicenseIds((current) => togglePageSelection(current, visibleLicenseIds));
  };

  const toggleSelectRow = (licenseId: number) => {
    setSelectedLicenseIds((current) =>
      current.includes(licenseId) ? current.filter((id) => id !== licenseId) : [...current, licenseId]
    );
  };

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      setSearchQuery(searchInput.trim());
    }, 250);
    return () => {
      window.clearTimeout(timeoutId);
    };
  }, [searchInput]);

  const memberById = useMemo(() => {
    return new Map(members.map((member) => [member.id, member]));
  }, [members]);

  const licenseTypeNameById = useMemo(
    () => new Map(licenseTypes.map((licenseType) => [licenseType.id, licenseType.name])),
    [licenseTypes]
  );

  const totalPages = Math.max(1, Math.ceil(totalCount / licensesListPageSize));

  const getStatusLabel = (status: License["status"]) => {
    if (status === "active") {
      return t("statusActive");
    }
    if (status === "expired") {
      return t("statusExpired");
    }
    if (status === "pending") {
      return t("statusPending");
    }
    if (status === "revoked") {
      return t("statusRevoked");
    }
    if (status === "suspended") {
      return t("statusSuspended");
    }
    return status;
  };

  const getStatusTone = (status: License["status"]): "success" | "warning" | "danger" | "neutral" => {
    if (status === "active") {
      return "success";
    }
    if (status === "expired") {
      return "neutral";
    }
    if (status === "pending") {
      return "warning";
    }
    return "danger";
  };

  const formatIssuedAt = (value: string | null) => {
    if (!value) {
      return "—";
    }
    return formatDisplayDate(value);
  };

  const columns = [
    ...(canManageLicenses
      ? [
          {
            key: "select",
            header: (
              <Checkbox
                aria-label={common("selectAllLabel")}
                checked={headerCheck}
                onCheckedChange={() => toggleSelectAll()}
              />
            ),
            render: (license: License) => (
              <span className="inline-flex" onClick={(event) => event.stopPropagation()}>
                <Checkbox
                  aria-label={common("selectRowLabel")}
                  checked={selectedLicenseIds.includes(license.id)}
                  onCheckedChange={() => toggleSelectRow(license.id)}
                />
              </span>
            ),
          },
        ]
      : []),
    {
      key: "member",
      header: common("fullNameLabel"),
      sortable: true,
      render: (license: License) => {
        const member = memberById.get(license.member);
        return member ? formatFullName(member) : t("unknownMember");
      },
    },
    { key: "year", header: t("yearLabel"), sortable: true },
    {
      key: "license_type",
      header: t("licenseTypeLabel"),
      sortable: true,
      render: (license: License) =>
        license.license_type_name || licenseTypeNameById.get(license.license_type) || t("unknownLicenseType"),
    },
    {
      key: "status",
      header: t("statusLabel"),
      sortable: true,
      render: (license: License) => (
        <span className="inline-flex flex-wrap items-center gap-1">
          <LicenseStatusMark
            status={license.status}
            displayStatus={license.display_status}
            scheduledOn={license.scheduled_activation_date}
            label={getStatusLabel(license.status)}
            tone={getStatusTone(license.status)}
            underInvestigation={Boolean(license.under_investigation)}
            sanctionUntil={license.sanction_until}
            sanctionOpenEnded={license.sanction_open_ended}
          />
          {license.cancellation_status === "requested" ? (
            <StatusBadge label={common("cancellationRequestedBadge")} tone="warning" />
          ) : null}
          {license.cancellation_status === "credited" ? (
            <StatusBadge label={common("cancellationCreditedBadge")} tone="neutral" />
          ) : null}
        </span>
      ),
    },
    ...(canManageLicenses
      ? [
          {
            key: "actions",
            header: t("actionsLabel"),
            render: (license: License) =>
              license.can_request_cancellation ? (
                <RowActionMenu
                  label={common("rowActionsLabel")}
                  actions={[
                    {
                      key: "cancel",
                      label: common("cancellationRequestAction"),
                      onSelect: () => setCancellationIds([license.id]),
                    },
                  ]}
                />
              ) : null,
          },
        ]
      : []),
    {
      key: "issued_at",
      header: t("issuedAtLabel"),
      sortable: true,
      render: (license: License) => formatIssuedAt(license.issued_at),
    },
    {
      key: "end_date",
      header: t("expiresLabel"),
      sortable: true,
      render: (license: License) => {
        const hint = licenseExpiryHint(license.end_date);
        return <span className={licenseExpiryClass(hint)}>{formatLicenseExpiry(license.end_date)}</span>;
      },
    },
  ];

  return (
    <ClubAdminLayout title={t("licensesTitle")} subtitle={t("licensesSubtitle")} hintSubtitle>
      <ActionNotices
        error={errorMessage}
        success={successMessage}
        onDismiss={() => {
          setErrorMessage(null);
          setSuccessMessage(null);
        }}
      />

      <div className="space-y-3">
        <div className="flex flex-col gap-3">
          <div className="flex flex-wrap items-end gap-3 rounded-[var(--radius-card)] border border-[var(--border)] bg-[var(--surface)] p-3">
            <div className="flex min-w-[12rem] flex-1 flex-wrap items-end gap-3">
              <div className="min-w-[10rem] flex-1">
                <Input
                  className="w-full max-w-xs"
                  placeholder={t("searchLicensesPlaceholder")}
                  aria-label={t("searchLicensesPlaceholder")}
                  value={searchInput}
                  onChange={(event) => setSearchInput(event.target.value)}
                />
              </div>
              <PageSizeSelect
                value={pageSize}
                onChange={setPageSize}
                ariaLabel={common("rowsPerPageLabel")}
                allLabel={common("rowsPerPageAll")}
              />
            </div>

            <div className="min-w-0 flex-1 border-t border-[var(--border)] pt-3 sm:border-t-0 sm:pt-0">
              <FilterPills
                ariaLabel={t("licensesStatusFilterAriaLabel")}
                value={licenseStatusFilter}
                onChange={setLicenseStatusFilter}
                options={[
                  { value: "all", title: t("filterAllTitle"), count: licenseFacetCounts.all },
                  { value: "active", title: t("filterActiveTitle"), count: licenseFacetCounts.active },
                  { value: "pending", title: t("filterPendingTitle"), count: licenseFacetCounts.pending },
                  { value: "expired", title: t("filterExpiredTitle"), count: licenseFacetCounts.expired },
                ]}
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            {canManageLicenses ? (
              <div className="flex flex-wrap items-center gap-3">
                <ActionMenu
                  label={common("batchActionsLabel")}
                  disabled={selectedLicenseIds.length === 0}
                  actions={[
                    ...(clubsMayPrint
                      ? [
                          {
                            key: "print-cards",
                            label: t("printLicenceCardsAction"),
                            onSelect: () => {
                              if (selectedLicenseIds.length > 0) {
                                setPrintCardsOpen(true);
                              }
                            },
                          },
                        ]
                      : []),
                    ...(licenses.some(
                      (license) =>
                        selectedLicenseIds.includes(license.id) && license.can_request_cancellation,
                    )
                      ? [
                          {
                            key: "cancel",
                            icon: <Undo2 aria-hidden />,
                            label: common("cancellationRequestAction"),
                            onSelect: () => {
                              const eligible = licenses
                                .filter(
                                  (license) =>
                                    selectedLicenseIds.includes(license.id) &&
                                    license.can_request_cancellation,
                                )
                                .map((license) => license.id);
                              if (eligible.length > 0) {
                                setCancellationIds(eligible);
                              }
                            },
                          },
                        ]
                      : []),
                  ]}
                />
                <SelectionMeta
                  count={selectedLicenseIds.length}
                  countLabel={t("selectedMembersCountLabel", { count: selectedLicenseIds.length })}
                  offPageCount={otherPageCount}
                  offPageLabel={t("selectedOnOtherPagesLabel", { count: otherPageCount })}
                  clearLabel={t("clearSelection")}
                  onClear={() => setSelectedLicenseIds([])}
                />
              </div>
            ) : (
              <span />
            )}
            <div className="flex flex-wrap items-center gap-2 text-sm text-[var(--muted)]">
              <span>{t("pageLabel", { current: currentPage, total: totalPages })}</span>
              <Button
                variant="outline"
                disabled={currentPage === 1}
                onClick={() => setCurrentPage((prev) => Math.max(1, prev - 1))}
              >
                {t("previousPage")}
              </Button>
              <Button
                variant="outline"
                disabled={currentPage === totalPages}
                onClick={() => setCurrentPage((prev) => Math.min(totalPages, prev + 1))}
              >
                {t("nextPage")}
              </Button>
            </div>
          </div>
        </div>

        {licenseList.showSkeleton ? (
          <EmptyState title={t("loadingTitle")} description={t("loadingSubtitle")} loading />
        ) : licenseList.rows.length === 0 ? (
          <EmptyState title={t("noResultsTitle")} description={t("noLicensesResultsSubtitle")} />
        ) : (
          <EntityTable
            columns={columns}
            rows={licenseList.rows}
            sort={tableSort}
            onSortChange={setTableSort}
            onRowClick={(license) =>
              router.push(`/${locale}/dashboard/club/members/${license.member}`)
            }
          />
        )}
      </div>
      <LicenseCancellationModal
        isOpen={cancellationIds.length > 0}
        licenseIds={cancellationIds}
        onClose={() => setCancellationIds([])}
        onCompleted={(message) => {
          setSuccessMessage(message);
          setSelectedLicenseIds([]);
          void loadData();
        }}
      />
      <PrintLicenceCardsPanel
        open={printCardsOpen}
        onClose={() => setPrintCardsOpen(false)}
        locale={locale}
        clubId={selectedClubId}
        source="licenses"
        licenseIds={selectedLicenseIds}
      />
    </ClubAdminLayout>
  );
}
