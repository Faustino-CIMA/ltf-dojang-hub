"use client";

import { Plus, Printer, Trash2, Undo2 } from "lucide-react";
import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { usePathname, useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";

import { PrintLicenceCardsPanel } from "@/components/club-admin/print-licence-cards-panel";
import { LicenseCancellationModal } from "@/components/licenses/license-cancellation-modal";
import { LicenseStatusMark } from "@/components/licenses/license-status-mark";
import { StatusBadge } from "@/components/ui/status-badge";
import { LtfAdminLayout } from "@/components/ltf-admin/ltf-admin-layout";
import { LtfLicenseRowActions } from "@/components/ltf-admin/ltf-license-row-actions";
import { EmptyState } from "@/components/club-admin/empty-state";
import { EntityTable } from "@/components/club-admin/entity-table";
import { ActionMenu } from "@/components/ui/action-menu";
import { DeleteConfirmModal } from "@/components/ui/delete-confirm-modal";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { FilterPills } from "@/components/ui/filter-pills";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PopoverSelect } from "@/components/ui/popover-select";
import { SidePanel } from "@/components/ui/side-panel";
import {
  ListActionsRow,
  ListPagination,
  ListToolbarPanel,
  PageSizeSelect,
  SelectionMeta,
  ActionNotices
} from "@/components/ui/list-page-chrome";
import { useListPage } from "@/components/ui/use-list-page";
import { useStaleWhileLoading } from "@/components/ui/use-stale-list";
import { useDeskLiveRefresh } from "@/lib/desk-live-refresh";
import { displayPageSize, readListPage } from "@/lib/list-page";
import { useClubSelection } from "@/components/club-selection-provider";
import { AuthApiError } from "@/lib/auth-errors";
import {
  Club,
  License,
  LicenseType,
  Member,
  createLicense,
  deleteLicense,
  getClubs,
  getLicenseTypes,
  getLicensesList,
  getLicensesPage,
  getMembersList,
  updateLicense,
} from "@/lib/ltf-admin-api";
import { useConsumeSearchParam } from "@/lib/consume-search-param";
import { formatDisplayDate } from "@/lib/date-display";
import { formatLicenseExpiry, licenseExpiryClass, licenseExpiryHint } from "@/lib/license-expiry";
import { displayClubName } from "@/lib/club-label";
import { formatFullName } from "@/lib/person-name";
import { toOrderingParam, type TableSort } from "@/lib/table-sort";
import { offPageSelectedCount, togglePageSelection, visibleHeaderCheck } from "@/lib/row-selection";

const licenseSchema = z.object({
  club: z.string().min(1, "Club is required"),
  member: z.string().min(1, "Member is required"),
  license_type: z.string().min(1, "License type is required"),
  year: z.string().min(4, "Year is required"),
  status: z.enum(["pending", "active", "expired"]),
});

type LicenseFormValues = z.infer<typeof licenseSchema>;
type LicenseStatusFilter = "all" | "active" | "pending" | "expired";

const BATCH_DELETE_STORAGE_KEY = "ltf_licenses_batch_delete_ids";

export default function LtfAdminLicensesPage() {
  const t = useTranslations("LtfAdmin");
  const common = useTranslations("Common");
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const displayScheduled = searchParams.get("display") === "scheduled";
  const locale = pathname?.split("/")[1] || "en";
  const [clubs, setClubs] = useState<Club[]>([]);
  const [members, setMembers] = useState<Member[]>([]);
  const [clubMembers, setClubMembers] = useState<Member[]>([]);
  const [licenses, setLicenses] = useState<License[]>([]);
  const [licenseTypes, setLicenseTypes] = useState<LicenseType[]>([]);
  const [editingLicense, setEditingLicense] = useState<License | null>(null);
  const [isFormOpen, setIsFormOpen] = useState(false);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [pendingDelete, setPendingDelete] = useState<License | null>(null);
  const [batchLicenses, setBatchLicenses] = useState<License[]>([]);
  const [batchDeleteOpen, setBatchDeleteOpen] = useState(false);
  const [cancellationIds, setCancellationIds] = useState<number[]>([]);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [printOpen, setPrintOpen] = useState(false);
  const [printIntent, setPrintIntent] = useState<"print" | "download">("print");
  const [printLicenseIds, setPrintLicenseIds] = useState<number[]>([]);
  const [searchInput, setSearchInput] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [licenseStatusFilter, setLicenseStatusFilter] = useState<LicenseStatusFilter>("all");
  const [pageSize, setPageSize] = useState("50");
  const [totalCount, setTotalCount] = useState(0);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const licenseList = useStaleWhileLoading("ltf-licenses", licenses, isLoading);
  const [tableSort, setTableSort] = useState<TableSort | null>(null);
  const ordering = toOrderingParam(tableSort);
  const [licenseFacetCounts, setLicenseFacetCounts] = useState({
    all: 0,
    active: 0,
    pending: 0,
    expired: 0,
  });
  const lastSelectedLicenseIdRef = useRef<number | null>(null);
  const rowSelectModifierRef = useRef({ shiftKey: false });
  const { selectedClubId: headerClubId } = useClubSelection();

  const licensesListPageSize = displayPageSize(pageSize, totalCount);
  const statusFilterParam = licenseStatusFilter === "all" || displayScheduled ? undefined : licenseStatusFilter;
  const displayStatus = displayScheduled ? "scheduled" : undefined;
  const [currentPage, setCurrentPage] = useListPage(
    [headerClubId ?? "", searchQuery, pageSize, statusFilterParam ?? "", displayStatus ?? "", tableSort?.key ?? "", tableSort?.direction ?? ""].join("|"),
  );

  const {
    control,
    getValues,
    handleSubmit,
    reset,
    setValue,
    register,
    formState: { errors, isSubmitting },
  } = useForm<LicenseFormValues>({
    resolver: zodResolver(licenseSchema),
    defaultValues: {
      club: "",
      member: "",
      license_type: "",
      year: new Date().getFullYear().toString(),
      status: "pending",
    },
  });

  const loadData = useCallback(async (options?: { silent?: boolean }) => {
    const silent = options?.silent ?? false;
    if (!silent) {
      setIsLoading(true);
      setErrorMessage(null);
    }
    try {
      const q = searchQuery || undefined;
      const clubId = headerClubId ?? undefined;
      const [
        clubsResponse,
        licensesResponse,
        licenseTypesResponse,
        allCountRes,
        activeCountRes,
        pendingCountRes,
        expiredCountRes,
      ] = await Promise.all([
        getClubs(),
        readListPage(pageSize, currentPage, (page, size) =>
          getLicensesPage({
            page,
            pageSize: size,
            q,
            clubId,
            status: statusFilterParam,
            displayStatus,
            ordering,
          }),
        ),
        getLicenseTypes(),
        getLicensesPage({ page: 1, pageSize: 1, q, clubId }),
        getLicensesPage({ page: 1, pageSize: 1, q, clubId, status: "active" }),
        getLicensesPage({ page: 1, pageSize: 1, q, clubId, status: "pending" }),
        getLicensesPage({ page: 1, pageSize: 1, q, clubId, status: "expired" }),
      ]);
      setLicenseFacetCounts({
        all: allCountRes.count,
        active: activeCountRes.count,
        pending: pendingCountRes.count,
        expired: expiredCountRes.count,
      });

      const visibleMemberIds = Array.from(
        new Set(licensesResponse.results.map((license) => license.member))
      );
      const membersResponse =
        visibleMemberIds.length > 0 ? await getMembersList({ ids: visibleMemberIds }) : [];
      setClubs(clubsResponse);
      setMembers(membersResponse);
      setLicenses(licensesResponse.results);
      setTotalCount(licensesResponse.count);
      setLicenseTypes(licenseTypesResponse);
      if (headerClubId) {
        setValue("club", String(headerClubId));
      } else if (clubsResponse.length > 0 && !getValues("club")) {
        setValue("club", String(clubsResponse[0].id));
      }
      if (licenseTypesResponse.length > 0 && !getValues("license_type")) {
        setValue("license_type", String(licenseTypesResponse[0].id));
      }
    } catch (error) {
      if (!silent) {
        setErrorMessage(error instanceof Error ? error.message : "Failed to load licenses.");
      }
    } finally {
      if (!silent) {
        setIsLoading(false);
      }
    }
  }, [currentPage, displayStatus, getValues, headerClubId, ordering, pageSize, searchQuery, setValue, statusFilterParam]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  useDeskLiveRefresh(() => {
    void loadData({ silent: true });
  });

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      setSearchQuery(searchInput.trim());
    }, 250);
    return () => {
      window.clearTimeout(timeoutId);
    };
  }, [searchInput]);

  const watchedClub = useWatch({ control, name: "club" });
  const watchedMember = useWatch({ control, name: "member" });
  const watchedLicenseType = useWatch({ control, name: "license_type" });
  const watchedStatus = useWatch({ control, name: "status" });
  const selectedClubId = Number(watchedClub) || null;

  useEffect(() => {
    if (!selectedClubId) {
      setClubMembers([]);
      return;
    }

    let cancelled = false;
    void getMembersList({ clubId: selectedClubId })
      .then((response) => {
        if (!cancelled) {
          setClubMembers(response);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setClubMembers([]);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [selectedClubId]);

  const memberById = useMemo(() => new Map(members.map((member) => [member.id, member])), [members]);
  const clubById = useMemo(() => new Map(clubs.map((club) => [club.id, club])), [clubs]);
  const licenseTypeById = useMemo(
    () => new Map(licenseTypes.map((licenseType) => [licenseType.id, licenseType])),
    [licenseTypes]
  );

  const totalPages = Math.max(1, Math.ceil(totalCount / licensesListPageSize));

  const allFilteredIds = useMemo(() => licenses.map((license) => license.id), [licenses]);
  const headerCheck = visibleHeaderCheck(selectedIds, allFilteredIds);
  const otherPageCount = offPageSelectedCount(selectedIds, allFilteredIds);

  const toggleSelectAll = () => {
    setSelectedIds((current) => togglePageSelection(current, allFilteredIds));
    lastSelectedLicenseIdRef.current = null;
  };

  useEffect(() => {
    if (
      lastSelectedLicenseIdRef.current !== null &&
      !allFilteredIds.includes(lastSelectedLicenseIdRef.current)
    ) {
      lastSelectedLicenseIdRef.current = null;
    }
  }, [allFilteredIds]);

  const toggleSelectRow = (id: number, options?: { shiftKey?: boolean }) => {
    const shiftKey = options?.shiftKey ?? false;
    setSelectedIds((previous) => {
      if (shiftKey && lastSelectedLicenseIdRef.current !== null) {
        const anchorId = lastSelectedLicenseIdRef.current;
        const startIndex = allFilteredIds.indexOf(anchorId);
        const endIndex = allFilteredIds.indexOf(id);
        if (startIndex !== -1 && endIndex !== -1) {
          const [fromIndex, toIndex] =
            startIndex < endIndex ? [startIndex, endIndex] : [endIndex, startIndex];
          const rangeIds = allFilteredIds.slice(fromIndex, toIndex + 1);
          const rangeSet = new Set(rangeIds);
          const allRangeSelected = rangeIds.every((rangeId) => previous.includes(rangeId));
          if (allRangeSelected) {
            return previous.filter((existingId) => !rangeSet.has(existingId));
          }
          const merged = new Set(previous);
          for (const rangeId of rangeIds) {
            merged.add(rangeId);
          }
          return Array.from(merged);
        }
      }
      return previous.includes(id) ? previous.filter((item) => item !== id) : [...previous, id];
    });
    lastSelectedLicenseIdRef.current = id;
  };

  const onSubmit = async (values: LicenseFormValues) => {
    setErrorMessage(null);
    const payload = {
      club: Number(values.club),
      member: Number(values.member),
      license_type: Number(values.license_type),
      year: Number(values.year),
      status: values.status,
    };
    try {
      if (editingLicense) {
        await updateLicense(editingLicense.id, payload);
      } else {
        await createLicense(payload);
      }
      setEditingLicense(null);
      setIsFormOpen(false);
      reset({
        club: values.club,
        member: "",
        license_type: values.license_type,
        year: new Date().getFullYear().toString(),
        status: "pending",
      });
      await loadData();
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : "Failed to save license.");
    }
  };

  const startEdit = (license: License) => {
    const editableStatus = license.status === "revoked" || license.status === "suspended" ? "expired" : license.status;
    setEditingLicense(license);
    setIsFormOpen(true);
    reset({
      club: String(license.club),
      member: String(license.member),
      license_type: String(license.license_type),
      year: String(license.year),
      status: editableStatus,
    });
  };

  const openPrint = (ids: number[], intent: "print" | "download" = "print") => {
    if (ids.length === 0) {
      return;
    }
    setPrintLicenseIds(ids);
    setPrintIntent(intent);
    setPrintOpen(true);
  };

  const startCreate = () => {
    setEditingLicense(null);
    setIsFormOpen(true);
    reset({
      club: clubs[0] ? String(clubs[0].id) : "",
      member: "",
      license_type: licenseTypes[0] ? String(licenseTypes[0].id) : "",
      year: new Date().getFullYear().toString(),
      status: "pending",
    });
  };

  const rememberMembers = async (memberIds: number[]) => {
    const missing = memberIds.filter((id) => !memberById.has(id));
    if (missing.length === 0) {
      return;
    }
    const extra = await getMembersList({ ids: missing });
    setMembers((current) => {
      const seen = new Set(current.map((member) => member.id));
      return [...current, ...extra.filter((member) => !seen.has(member.id))];
    });
  };

  const openLicenseDelete = async (licenseOrId: License | number) => {
    const license =
      typeof licenseOrId === "number"
        ? licenses.find((item) => item.id === licenseOrId) ??
          (await getLicensesList({ ids: [licenseOrId] }))[0]
        : licenseOrId;
    if (!license) {
      return;
    }
    await rememberMembers([license.member]);
    setPendingDelete(license);
  };

  const openBatchDelete = async (ids: number[]) => {
    if (ids.length === 0) {
      return;
    }
    const rows = (await getLicensesList({ ids })).filter((license) => license.can_delete !== false);
    if (rows.length === 0) {
      return;
    }
    await rememberMembers(rows.map((license) => license.member));
    setBatchLicenses(rows);
    setBatchDeleteOpen(true);
  };

  useConsumeSearchParam("delete", (value) => {
    const id = Number(value);
    if (Number.isInteger(id) && id > 0) {
      void openLicenseDelete(id);
    }
  });
  useConsumeSearchParam("batchDelete", () => {
    let ids = selectedIds;
    if (typeof window !== "undefined") {
      try {
        const rawValue = window.sessionStorage.getItem(BATCH_DELETE_STORAGE_KEY);
        const parsed = rawValue ? JSON.parse(rawValue) : [];
        if (Array.isArray(parsed) && parsed.length > 0) {
          ids = parsed.map((value) => Number(value)).filter((value) => Number.isInteger(value) && value > 0);
          setSelectedIds(ids);
        }
      } catch {
        ids = selectedIds;
      }
      window.sessionStorage.removeItem(BATCH_DELETE_STORAGE_KEY);
    }
    void openBatchDelete(ids);
  });

  const licenseImpactLine = (license: License) => {
    const member = memberById.get(license.member);
    const memberLabel = member ? formatFullName(member) : t("unknownMember");
    const clubLabel = displayClubName(license.club, license.club ? clubById.get(license.club)?.name : "", {
      noClub: t("noClub"),
      unknownClub: t("unknownClub"),
    });
    const typeLabel = license.license_type_name || licenseTypeById.get(license.license_type)?.name || t("unknownLicenseType");
    return `${memberLabel} · ${clubLabel} · ${typeLabel} · ${license.year} · ${getStatusLabel(license.status)} · ${formatIssuedAt(license.issued_at)}`;
  };

  const confirmLicenseDelete = async () => {
    if (!pendingDelete) {
      return;
    }
    try {
      await deleteLicense(pendingDelete.id);
      setSelectedIds((current) => current.filter((id) => id !== pendingDelete.id));
      setPendingDelete(null);
      await loadData();
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("singleDeleteLicenseDeleteError"));
    }
  };

  const confirmBatchLicenseDelete = async () => {
    let deleted = 0;
    let failed = 0;
    let keptOnly = true;
    let keptNotice: string | null = null;
    for (const license of batchLicenses) {
      try {
        await deleteLicense(license.id);
        deleted += 1;
      } catch (error) {
        failed += 1;
        if (error instanceof AuthApiError && error.code === "license_in_use") {
          keptNotice = error.message;
        } else {
          keptOnly = false;
        }
      }
    }
    setBatchDeleteOpen(false);
    setBatchLicenses([]);
    setSelectedIds([]);
    if (failed > 0 && deleted === 0 && keptOnly && keptNotice) {
      setErrorMessage(keptNotice);
    } else if (failed > 0) {
      setErrorMessage(t("batchDeleteLicensesResultLabel", { deleted, failed }));
    }
    await loadData();
  };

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

  const getStatusTone = (status: License["status"]): "success" | "warning" | "neutral" | "danger" => {
    if (status === "active") {
      return "success";
    }
    if (status === "pending") {
      return "warning";
    }
    if (status === "expired") {
      return "neutral";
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
        <span
          className="inline-flex"
          onClick={(event) => event.stopPropagation()}
          onKeyDown={(event) => event.stopPropagation()}
        >
          <Checkbox
            aria-label={common("selectRowLabel")}
            checked={selectedIds.includes(license.id)}
            onPointerDown={(event) => {
              rowSelectModifierRef.current = {
                shiftKey: event.shiftKey,
              };
            }}
            onCheckedChange={() =>
              toggleSelectRow(license.id, {
                shiftKey: rowSelectModifierRef.current.shiftKey,
              })
            }
          />
        </span>
      ),
    },
    {
      key: "member",
      header: common("fullNameLabel"),
      sortable: true,
      render: (license: License) => {
        const member = memberById.get(license.member);
        return member ? formatFullName(member) : t("unknownMember");
      },
    },
    {
      key: "club",
      header: t("clubLabel"),
      sortable: true,
      render: (license: License) =>
        displayClubName(license.club, license.club ? clubById.get(license.club)?.name : "", {
          noClub: t("noClub"),
          unknownClub: t("unknownClub"),
        }),
    },
    {
      key: "license_type",
      header: t("licenseTypeLabel"),
      sortable: true,
      render: (license: License) =>
        license.license_type_name || licenseTypeById.get(license.license_type)?.name || t("unknownLicenseType"),
    },
    { key: "year", header: t("yearLabel"), sortable: true },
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
    {
      key: "actions",
      header: t("actionsLabel"),
      render: (license: License) => (
        <LtfLicenseRowActions
          menuLabel={common("rowActionsLabel")}
          editLabel={t("editAction")}
          printLabel={t("printLicenseCardsAction")}
          downloadLabel={t("downloadLicenseCardAction")}
          deleteLabel={t("deleteAction")}
          cancelLabel={common("cancellationRequestAction")}
          canDelete={license.can_delete !== false}
          canRequestCancellation={Boolean(license.can_request_cancellation)}
          onEdit={() => startEdit(license)}
          onPrint={() => openPrint([license.id])}
          onDownload={() => openPrint([license.id], "download")}
          onDelete={() => void openLicenseDelete(license)}
          onRequestCancellation={() => setCancellationIds([license.id])}
        />
      ),
    },
  ];

  return (
    <LtfAdminLayout title={t("licensesTitle")} subtitle={t("licensesSubtitle")} hintSubtitle>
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
          <ListToolbarPanel
            search={
              <Input
                className="w-full max-w-xs"
                placeholder={t("searchLicensesPlaceholder")}
                aria-label={t("searchLicensesPlaceholder")}
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
              />
            }
            pageSize={
              <PageSizeSelect
                value={pageSize}
                onChange={setPageSize}
                ariaLabel={common("rowsPerPageLabel")}
                allLabel={common("rowsPerPageAll")}
              />
            }
            filters={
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
            }
          />

          <ListActionsRow
            actions={
              <>
                <ActionMenu
                  label={t("licensesMenuLabel")}
                  actions={[
                    { key: "create", icon: <Plus aria-hidden />, label: t("createLicense"), onSelect: startCreate },
                  ]}
                />
                <ActionMenu
                  label={common("batchActionsLabel")}
                  disabled={selectedIds.length === 0}
                  actions={[
                    {
                      key: "print",
                      icon: <Printer aria-hidden />,
                      label: t("printLicenseCardsAction"),
                      onSelect: () => openPrint(selectedIds),
                    },
                    ...(licenses.some(
                      (license) => selectedIds.includes(license.id) && license.can_request_cancellation,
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
                                    selectedIds.includes(license.id) && license.can_request_cancellation,
                                )
                                .map((license) => license.id);
                              if (eligible.length > 0) {
                                setCancellationIds(eligible);
                              }
                            },
                          },
                        ]
                      : []),
                    ...(licenses.some((license) => selectedIds.includes(license.id) && license.can_delete !== false)
                      ? [
                          {
                            key: "delete",
                            icon: <Trash2 aria-hidden />,
                            label: common("batchDeleteLabel"),
                            destructive: true,
                            onSelect: () => void openBatchDelete(selectedIds),
                          },
                        ]
                      : []),
                  ]}
                />
                <SelectionMeta
                  count={selectedIds.length}
                  countLabel={t("selectedCountLabel", { count: selectedIds.length })}
                  offPageCount={otherPageCount}
                  offPageLabel={t("selectedOnOtherPagesLabel", { count: otherPageCount })}
                  clearLabel={t("clearSelection")}
                  onClear={() => {
                    setSelectedIds([]);
                    lastSelectedLicenseIdRef.current = null;
                  }}
                />
              </>
            }
            pagination={
              <ListPagination
                currentPage={currentPage}
                totalPages={totalPages}
                onPrevious={() => setCurrentPage((prev) => Math.max(1, prev - 1))}
                onNext={() => setCurrentPage((prev) => Math.min(totalPages, prev + 1))}
                pageLabel={t("pageLabel", { current: currentPage, total: totalPages })}
                previousLabel={t("previousPage")}
                nextLabel={t("nextPage")}
              />
            }
          />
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
          />
        )}
      </div>

      <SidePanel
        open={isFormOpen}
        title={editingLicense ? t("updateLicense") : t("createLicense")}
        description={t("licenseFormSubtitle")}
        closeLabel={common("modalClose")}
        onClose={() => {
          setEditingLicense(null);
          setIsFormOpen(false);
          reset({
            club: getValues("club"),
            member: "",
            license_type: getValues("license_type"),
            year: new Date().getFullYear().toString(),
            status: "pending",
          });
        }}
        footer={
          <Button type="submit" form="ltf-license-form" disabled={isSubmitting}>
            {editingLicense ? t("updateLicense") : t("createLicense")}
          </Button>
        }
      >
        <form id="ltf-license-form" className="space-y-3" onSubmit={handleSubmit(onSubmit)}>
          <div className="space-y-2">
            <Label required>{t("clubLabel")}</Label>
            <PopoverSelect
              ariaLabel={t("clubLabel")}
              className="w-full"
              value={watchedClub}
              onValueChange={(value) => setValue("club", value, { shouldValidate: true })}
              placeholder={t("selectClubPlaceholder")}
              searchable
              searchPlaceholder={t("selectClubPlaceholder")}
              options={clubs.map((club) => ({ value: String(club.id), label: club.name }))}
            />
            {errors.club ? <p className="text-sm text-destructive">{errors.club.message}</p> : null}
          </div>
          <div className="space-y-2">
            <Label required>{t("memberLabel")}</Label>
            <PopoverSelect
              ariaLabel={t("memberLabel")}
              className="w-full"
              value={watchedMember}
              onValueChange={(value) => setValue("member", value, { shouldValidate: true })}
              placeholder={t("selectMemberPlaceholder")}
              searchable
              searchPlaceholder={t("selectMemberPlaceholder")}
              options={clubMembers.map((member) => ({ value: String(member.id), label: formatFullName(member) }))}
            />
            {errors.member ? <p className="text-sm text-destructive">{errors.member.message}</p> : null}
          </div>
          <div className="space-y-2">
            <Label required>{t("licenseTypeLabel")}</Label>
            <PopoverSelect
              ariaLabel={t("licenseTypeLabel")}
              className="w-full"
              value={watchedLicenseType}
              onValueChange={(value) => setValue("license_type", value, { shouldValidate: true })}
              placeholder={t("selectLicenseTypePlaceholder")}
              options={licenseTypes.map((licenseType) => ({ value: String(licenseType.id), label: licenseType.name }))}
            />
            {errors.license_type ? <p className="text-sm text-destructive">{errors.license_type.message}</p> : null}
          </div>
          <div className="space-y-2">
            <Label htmlFor="ltf-license-year" required>{t("yearLabel")}</Label>
            <Input id="ltf-license-year" type="number" min="2000" {...register("year")} />
            {errors.year ? <p className="text-sm text-destructive">{errors.year.message}</p> : null}
          </div>
          <div className="space-y-2">
            <Label required>{t("statusLabel")}</Label>
            <PopoverSelect
              ariaLabel={t("statusLabel")}
              className="w-full"
              value={watchedStatus}
              onValueChange={(value) =>
                setValue("status", value as "pending" | "active" | "expired", { shouldValidate: true })
              }
              placeholder={t("selectStatusPlaceholder")}
              options={[
                { value: "pending", label: t("statusPending") },
                { value: "active", label: t("statusActive") },
                { value: "expired", label: t("statusExpired") },
              ]}
            />
          </div>
        </form>
      </SidePanel>
      <DeleteConfirmModal
        isOpen={pendingDelete !== null}
        title={t("singleDeleteLicenseTitle")}
        description={t("singleDeleteLicenseWarning")}
        confirmLabel={t("deleteAction")}
        cancelLabel={common("deleteCancelButton")}
        listTitle={t("singleDeleteLicensePreviewTitle")}
        listItems={pendingDelete ? [licenseImpactLine(pendingDelete)] : []}
        onConfirm={() => void confirmLicenseDelete()}
        onCancel={() => setPendingDelete(null)}
      />
      <DeleteConfirmModal
        isOpen={batchDeleteOpen}
        title={t("batchDeleteLicensesTitle")}
        description={t("batchDeleteLicensesWarning")}
        confirmLabel={common("batchDeleteLabel")}
        cancelLabel={common("deleteCancelButton")}
        listTitle={t("singleDeleteLicensePreviewTitle")}
        listItems={batchLicenses.map((license) => licenseImpactLine(license))}
        onConfirm={() => void confirmBatchLicenseDelete()}
        onCancel={() => {
          setBatchDeleteOpen(false);
          setBatchLicenses([]);
        }}
      />
      <LicenseCancellationModal
        isOpen={cancellationIds.length > 0}
        licenseIds={cancellationIds}
        onClose={() => setCancellationIds([])}
        onCompleted={(message) => {
          setSuccessMessage(message);
          setSelectedIds([]);
          void loadData();
        }}
      />
      <PrintLicenceCardsPanel
        open={printOpen}
        onClose={() => setPrintOpen(false)}
        locale={locale}
        clubId={null}
        source="licenses"
        scope="federation"
        intent={printIntent}
        title={printIntent === "download" ? t("downloadLicenseCardAction") : undefined}
        submitLabel={printIntent === "download" ? t("downloadLicenseCardAction") : undefined}
        licenseIds={printLicenseIds}
      />
    </LtfAdminLayout>
  );
}
