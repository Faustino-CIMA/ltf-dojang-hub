"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { CircleAlert, Copy, ImageIcon, KeyRound, Pencil, ShieldCheck, Trash2, Upload, UserPlus } from "lucide-react";

import { MemberFilterBar, MemberIssueChip } from "@/components/members/member-filter-bar";
import { PageSizeSelect } from "@/components/ui/list-page-chrome";
import { useListPage } from "@/components/ui/use-list-page";
import { useStaleWhileLoading } from "@/components/ui/use-stale-list";
import { ActionNotices, PageNotice } from "@/components/ui/list-page-chrome";
import { ClubAdminLayout } from "@/components/club-admin/club-admin-layout";
import { useClubFeatures, useFederationFeatures } from "@/lib/feature-flags";
import { MemberFormPanel } from "@/components/club-admin/member-form-panel";
import { EmptyState } from "@/components/club-admin/empty-state";
import { LicenseStatusMark } from "@/components/licenses/license-status-mark";
import { EntityTable } from "@/components/club-admin/entity-table";
import { TeamFilter } from "@/components/club-admin/club-teams-desk";
import { resolveAssignedClubId, useClubSelection } from "@/components/club-selection-provider";
import { PrintLicenceCardsPanel } from "@/components/club-admin/print-licence-cards-panel";
import { ActionMenu } from "@/components/ui/action-menu";
import { Button } from "@/components/ui/button";
import { FilterPills } from "@/components/ui/filter-pills";
import { SexMark } from "@/components/ui/sex-mark";
import { StatusBadge } from "@/components/ui/status-badge";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { DeleteConfirmModal } from "@/components/ui/delete-confirm-modal";
import { Modal } from "@/components/ui/modal";
import { RowActionMenu } from "@/components/ui/row-action-menu";
import { MemberAccountBadge } from "@/components/members/member-account-badge";
import { memberVerifyPath, verifyMemberMenuAction } from "@/components/members/verify-member-action";
import { CompetingBadge } from "@/components/members/competing-badge";
import { VerifiedBadge } from "@/components/members/verified-badge";
import { MediaConsentBadge } from "@/components/members/media-consent-badge";
import { MemberAccountPanel } from "@/components/members/member-account-panel";
import { PhotoReviewMark, PictureReviewPanel } from "@/components/members/picture-review-panel";
import { MedicoBadge } from "@/components/members/medico-badge";
import { useDeskAccess } from "@/components/desk-access";
import { apiRequest } from "@/lib/api";
import { clubAdminGrantChoice, grantFailureKind } from "@/lib/club-admin-grant";
import { accountRowAction, canBulkCreateAccounts, postMemberAccounts, type AccountState } from "@/lib/member-accounts";
import { applyRowRangeSelection, offPageSelectedCount, togglePageSelection, visibleHeaderCheck } from "@/lib/row-selection";
import {
  Member,
  MemberIssueFilter,
  addClubAdmin,
  deleteMember,
  getClubs,
  getLicensesList,
  getMember,
  getMembersPage,
  updateMember,
} from "@/lib/club-admin-api";
import { formatDisplayDate } from "@/lib/date-display";
import {
  deleteBatchSummary,
  memberDeleteBlockedNotice,
  memberDeleteBlockPieces,
  memberDeleteFailureReason,
  readMemberDeleteBlocks,
  type MemberDeleteBlocks,
} from "@/lib/member-delete-block";
import { formatFullName } from "@/lib/person-name";
import { CLUB_MANAGEMENT_MODULE_ID, COMPETITION_MODULE_ID, getModuleStatus, isClubModuleAssigned } from "@/lib/modules-api";
import { getClubTeams, type ClubTeam } from "@/lib/club-teams-api";
import { displayPageSize, LIST_PAGE_SIZE_OPTIONS, readListPage } from "@/lib/list-page";
import { toOrderingParam, type TableSort } from "@/lib/table-sort";

type AuthMeResponse = { role: string };

type MemberStatusFilter = "all" | "active" | "inactive";

type BatchDeleteLine = {
  id: number;
  name: string;
  deleted: boolean;
  blocks: MemberDeleteBlocks | null;
  message: string;
};

function isMemberStatusFilter(value: unknown): value is MemberStatusFilter {
  return value === "all" || value === "active" || value === "inactive";
}

function parseMemberIssue(value: string | null, legacyFilter: string | null): MemberIssueFilter | null {
  if (value === "no_valid_license" || value === "missing_ltf_licenseid") {
    return value;
  }
  if (legacyFilter === "without_valid_license") {
    return "no_valid_license";
  }
  return null;
}

function memberStatusFilterFromLegacySwitches(parsed: {
  showActive?: boolean;
  showInactive?: boolean;
}): MemberStatusFilter {
  const { showActive: active, showInactive: inactive } = parsed;
  if (typeof active === "boolean" && typeof inactive === "boolean") {
    if (active && inactive) {
      return "all";
    }
    if (!active && inactive) {
      return "inactive";
    }
    return "active";
  }
  return "active";
}

const ORDER_LICENSE_STORAGE_KEY = "club_members_order_license_payload";

function memberToUpdateBody(member: Member, is_active: boolean) {
  return {
    club: member.club,
    first_name: member.first_name,
    last_name: member.last_name,
    sex: member.sex,
    email: member.email || undefined,
    wt_licenseid: member.wt_licenseid || undefined,
    ltf_licenseid: member.ltf_licenseid || undefined,
    date_of_birth: member.date_of_birth,
    belt_rank: member.belt_rank || undefined,
    is_active,
  };
}

export default function ClubAdminMembersPage() {
  const t = useTranslations("ClubAdmin");
  const mediaT = useTranslations("ClubMgmt");
  const verifyT = useTranslations("Verification");
  const importT = useTranslations("Import");
  const common = useTranslations("Common");
  const pathname = usePathname();
  const router = useRouter();
  const searchParams = useSearchParams();
  const locale = pathname?.split("/")[1] || "en";
  const { selectedClubId, setSelectedClubId } = useClubSelection();
  const [members, setMembers] = useState<Member[]>([]);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const lastSelectedMemberIdRef = useRef<number | null>(null);
  const rowSelectModifierRef = useRef({
    shiftKey: false,
    ctrlKey: false,
    metaKey: false,
  });
  const [searchInput, setSearchInput] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [memberStatusFilter, setMemberStatusFilter] = useState<MemberStatusFilter>("active");
  const [accountFilter, setAccountFilter] = useState<"all" | AccountState>("all");
  const [currentUserId, setCurrentUserId] = useState<number | null>(null);
  const [accountPanel, setAccountPanel] = useState<{ intent: "create" | "copy" | "link"; ids: number[] } | null>(null);
  const [pageSize, setPageSize] = useState("50");
  const [pageSizeHydrated, setPageSizeHydrated] = useState(false);
  const [totalCount, setTotalCount] = useState(0);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [memberSaved, setMemberSaved] = useState(false);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [grantNote, setGrantNote] = useState<string | null>(null);
  const clubNames = useRef(new Map<number, string>());
  const [isLoading, setIsLoading] = useState(true);
  const memberList = useStaleWhileLoading("club-members", members, isLoading);
  const [tableSort, setTableSort] = useState<TableSort | null>(null);
  const ordering = toOrderingParam(tableSort);
  const [statusFilterHydrated, setStatusFilterHydrated] = useState(false);
  const [statusUpdatingIds, setStatusUpdatingIds] = useState<number[]>([]);
  const [currentRole, setCurrentRole] = useState<string | null>(null);
  const [competitionOn, setCompetitionOn] = useState(false);
  const [clubManagementOn, setClubManagementOn] = useState(false);
  const [clubTeams, setClubTeams] = useState<ClubTeam[]>([]);
  const [teamFilter, setTeamFilter] = useState<number[] | "none">([]);
  const [pendingRowStatusMember, setPendingRowStatusMember] = useState<Member | null>(null);
  const [bulkStatusOpen, setBulkStatusOpen] = useState(false);
  const [printCardsOpen, setPrintCardsOpen] = useState(false);
  const dataOn = useClubFeatures(selectedClubId).data;
  const clubsMayPrint = useFederationFeatures().allow_clubs_print_license_cards;
  const [actionsHintOpen, setActionsHintOpen] = useState(false);
  const [bulkStatusBusy, setBulkStatusBusy] = useState(false);
  const issue = parseMemberIssue(searchParams.get("issue"), searchParams.get("filter"));

  const membersListPageSize = displayPageSize(pageSize, totalCount);

  const isActiveFilter = useMemo(() => {
    if (issue) {
      return true;
    }
    if (memberStatusFilter === "all") {
      return undefined;
    }
    if (memberStatusFilter === "active") {
      return true;
    }
    return false;
  }, [issue, memberStatusFilter]);

  const [currentPage, setCurrentPage] = useListPage(
    [
      searchQuery,
      selectedClubId ?? "",
      pageSize,
      String(isActiveFilter),
      issue ?? "",
      tableSort?.key ?? "",
      tableSort?.direction ?? "",
      teamFilter === "none" ? "none" : teamFilter.join(","),
      accountFilter,
    ].join("|"),
  );

  const [memberFacetCounts, setMemberFacetCounts] = useState({
    all: 0,
    active: 0,
    inactive: 0,
  });

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setErrorMessage(null);
    const q = searchQuery || undefined;
    const clubId = selectedClubId ?? undefined;
    try {
      const [clubsResponse, membersResponse, allCountRes, activeCountRes, inactiveCountRes] =
        await Promise.all([
          getClubs(),
          readListPage(pageSize, currentPage, (page, size) =>
            getMembersPage({
              page,
              pageSize: size,
              q,
              clubId,
              isActive: isActiveFilter,
              issue: issue ?? undefined,
              ordering,
              account: accountFilter === "all" ? undefined : accountFilter,
              teamIds: teamFilter === "none" ? undefined : teamFilter,
              teamNone: teamFilter === "none",
            }),
          ),
          getMembersPage({
            page: 1,
            pageSize: 1,
            q,
            clubId,
            isActive: undefined,
          }),
          getMembersPage({
            page: 1,
            pageSize: 1,
            q,
            clubId,
            isActive: true,
          }),
          getMembersPage({
            page: 1,
            pageSize: 1,
            q,
            clubId,
            isActive: false,
          }),
        ]);
      const names = new Map<number, string>();
      for (const club of clubsResponse) {
        names.set(club.id, club.name);
      }
      clubNames.current = names;
      setMembers(membersResponse.results);
      setTotalCount(membersResponse.count);
      setMemberFacetCounts({
        all: allCountRes.count,
        active: activeCountRes.count,
        inactive: inactiveCountRes.count,
      });
      const assignedClubId = resolveAssignedClubId(clubsResponse, selectedClubId);
      if (assignedClubId !== selectedClubId) {
        setSelectedClubId(assignedClubId);
      }
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : "Failed to load members.");
    } finally {
      setIsLoading(false);
    }
  }, [
    currentPage,
    pageSize,
    searchQuery,
    selectedClubId,
    setSelectedClubId,
    isActiveFilter,
    issue,
    ordering,
    accountFilter,
    teamFilter,
  ]);

  useEffect(() => {
    if (!pageSizeHydrated) {
      return;
    }
    void loadData();
  }, [loadData, pageSizeHydrated]);

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      setSearchQuery(searchInput.trim());
    }, 250);
    return () => {
      window.clearTimeout(timeoutId);
    };
  }, [searchInput]);

  useEffect(() => {
    let isMounted = true;
    const loadCurrentUserRole = async () => {
      try {
        const me = await apiRequest<AuthMeResponse & { id: number }>("/api/auth/me/");
        if (isMounted) {
          setCurrentRole(me.role);
          setCurrentUserId(me.id);
        }
      } catch {
        if (isMounted) {
          setCurrentRole(null);
        }
      }
    };
    loadCurrentUserRole();
    return () => {
      isMounted = false;
    };
  }, []);

  const canManageMembers = currentRole === "club_admin";
  const { readOnly } = useDeskAccess();
  const [reviewMemberId, setReviewMemberId] = useState<number | null>(null);
  const canDecidePhoto = canManageMembers && !readOnly;
  const accountLabel = (state: AccountState | undefined) => {
    if (state === "pending") return t("accountBadgePending");
    if (state === "active") return t("accountBadgeActive");
    if (state === "disabled") return t("accountBadgeDisabled");
    return t("accountBadgeNone");
  };
  const openAccount = (member: Member, action: "create" | "copy") => {
    setAccountPanel({ intent: action, ids: [member.id] });
  };
  const grantClubAdmin = async (member: Member) => {
    const choice = clubAdminGrantChoice({
      canGrant: canManageMembers,
      clubId: member.club,
      accountState: member.account_state,
      isHomeClubAdmin: member.is_home_club_admin,
    });
    if (choice === "needs-account") {
      setErrorMessage(null);
      setSuccessMessage(null);
      setGrantNote(t("clubAdminNeedsAccount"));
      openAccount(member, "create");
      return;
    }
    if (choice !== "grant" || member.club == null) {
      return;
    }
    setGrantNote(null);
    setErrorMessage(null);
    setSuccessMessage(null);
    try {
      await addClubAdmin(member.club, member.id, undefined, locale);
      setSuccessMessage(
        t("clubAdminGranted", {
          name: formatFullName(member),
          club: clubNames.current.get(member.club) || "",
        }),
      );
      await loadData();
    } catch (error) {
      const message = error instanceof Error ? error.message : "";
      const kind = grantFailureKind(message);
      if (kind === "already") {
        setGrantNote(t("alreadyClubAdminAction"));
        return;
      }
      if (kind === "limit") {
        setErrorMessage(t("adminLimitReached"));
        return;
      }
      setErrorMessage(kind === "home" ? t("clubAdminNotAllowed") : message || t("clubAdminNotAllowed"));
    }
  };
  const showTeams = competitionOn && (currentRole === "club_admin" || currentRole === "coach");

  useEffect(() => {
    if (!showTeams || selectedClubId == null) {
      return;
    }
    let cancelled = false;
    getClubTeams(selectedClubId)
      .then((rows) => {
        if (cancelled) return;
        setClubTeams(rows);
        setTeamFilter((current) => (current === "none" ? current : current.filter((id) => rows.some((team) => team.id === id))));
      })
      .catch(() => {
        if (!cancelled) setClubTeams([]);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedClubId, showTeams]);

  useEffect(() => {
    let cancelled = false;
    getModuleStatus()
      .then((status) => {
        if (!cancelled) {
          setCompetitionOn(isClubModuleAssigned(status, COMPETITION_MODULE_ID, selectedClubId));
          setClubManagementOn(isClubModuleAssigned(status, CLUB_MANAGEMENT_MODULE_ID, selectedClubId));
        }
      })
      .catch(() => {
        if (!cancelled) setCompetitionOn(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedClubId]);

  const pageSizeStorageKey = useMemo(
    () => `club_members_page_size:${selectedClubId ?? "all"}`,
    [selectedClubId]
  );
  const statusSwitchesStorageKey = useMemo(
    () => `club_members_status_switches:${selectedClubId ?? "all"}`,
    [selectedClubId]
  );

  const statusUpdatingSet = useMemo(
    () => new Set(statusUpdatingIds),
    [statusUpdatingIds]
  );

  const totalPages = Math.max(1, Math.ceil(totalCount / membersListPageSize));

  const dismissIssueFilter = () => {
    router.replace(`/${locale}/dashboard/club/members`);
  };

  useEffect(() => {
    setPageSizeHydrated(false);
    if (typeof window === "undefined") {
      setPageSizeHydrated(true);
      return;
    }
    const storedPageSize = window.sessionStorage.getItem(pageSizeStorageKey);
    if (
      storedPageSize &&
      (LIST_PAGE_SIZE_OPTIONS as readonly string[]).includes(storedPageSize)
    ) {
      setPageSize(storedPageSize);
    }
    setPageSizeHydrated(true);
  }, [pageSizeStorageKey]);

  useEffect(() => {
    if (!pageSizeHydrated || typeof window === "undefined") {
      return;
    }
    window.sessionStorage.setItem(pageSizeStorageKey, pageSize);
  }, [pageSize, pageSizeHydrated, pageSizeStorageKey]);

  useEffect(() => {
    setStatusFilterHydrated(false);
    if (typeof window === "undefined") {
      setStatusFilterHydrated(true);
      return;
    }
    if (issue) {
      setMemberStatusFilter("active");
      setStatusFilterHydrated(true);
      return;
    }
    try {
      const raw = window.sessionStorage.getItem(statusSwitchesStorageKey);
      if (!raw) {
        setMemberStatusFilter("active");
        return;
      }
      try {
        const parsed = JSON.parse(raw) as unknown;
        if (parsed && typeof parsed === "object" && parsed !== null) {
          const record = parsed as { memberStatusFilter?: unknown; showActive?: unknown; showInactive?: unknown };
          if (isMemberStatusFilter(record.memberStatusFilter)) {
            setMemberStatusFilter(record.memberStatusFilter);
            return;
          }
          if (typeof record.showActive === "boolean" && typeof record.showInactive === "boolean") {
            setMemberStatusFilter(
              memberStatusFilterFromLegacySwitches({
                showActive: record.showActive,
                showInactive: record.showInactive,
              })
            );
            return;
          }
        }
      } catch {
        /* legacy string */
      }
      if (raw === "inactive") {
        setMemberStatusFilter("inactive");
      } else if (raw === "all") {
        setMemberStatusFilter("all");
      } else {
        setMemberStatusFilter("active");
      }
    } finally {
      setStatusFilterHydrated(true);
    }
  }, [issue, searchParams, statusSwitchesStorageKey]);

  useEffect(() => {
    if (!statusFilterHydrated || typeof window === "undefined") {
      return;
    }
    window.sessionStorage.setItem(
      statusSwitchesStorageKey,
      JSON.stringify({ memberStatusFilter })
    );
  }, [memberStatusFilter, statusFilterHydrated, statusSwitchesStorageKey]);

  const visibleIds = useMemo(() => members.map((member) => member.id), [members]);
  const headerCheck = visibleHeaderCheck(selectedIds, visibleIds);
  const otherPageCount = offPageSelectedCount(selectedIds, visibleIds);

  const selectedStatusBreakdown = useMemo(() => {
    const selectedOnPage = members.filter((member) => selectedIds.includes(member.id));
    const activeCount = selectedOnPage.filter((member) => member.is_active).length;
    const inactiveCount = selectedOnPage.filter((member) => !member.is_active).length;
    const hiddenCount = Math.max(0, selectedIds.length - selectedOnPage.length);
    return {
      total: selectedIds.length,
      showActivate: inactiveCount > 0 || hiddenCount > 0,
      showDeactivate: activeCount > 0 || hiddenCount > 0,
    };
  }, [members, selectedIds]);

  const toggleSelectAll = () => {
    if (!canManageMembers) {
      return;
    }
    setSelectedIds((current) => togglePageSelection(current, visibleIds));
    lastSelectedMemberIdRef.current = visibleIds.at(-1) ?? null;
  };

  const clearSelection = () => {
    setSelectedIds([]);
    lastSelectedMemberIdRef.current = null;
  };

  const toggleSelectRow = (
    id: number,
    modifierState?: { shiftKey: boolean; ctrlKey: boolean; metaKey: boolean }
  ) => {
    if (!canManageMembers) {
      return;
    }
    const hasRangeModifier = Boolean(modifierState?.shiftKey);
    setSelectedIds((prev) =>
      applyRowRangeSelection(
        prev,
        members.map((member) => member.id),
        id,
        lastSelectedMemberIdRef.current,
        hasRangeModifier,
      ),
    );
    lastSelectedMemberIdRef.current = id;
  };

  const [createOpen, setCreateOpen] = useState(false);
  const [pendingDelete, setPendingDelete] = useState<Member | null>(null);
  const [deleteImpact, setDeleteImpact] = useState<string[]>([]);
  const [batchDeleteOpen, setBatchDeleteOpen] = useState(false);
  const [batchTargets, setBatchTargets] = useState<Member[]>([]);
  const [batchImpact, setBatchImpact] = useState<string[]>([]);
  const [batchLines, setBatchLines] = useState<BatchDeleteLine[] | null>(null);
  const [deleteBusy, setDeleteBusy] = useState(false);

  const openMemberDelete = useCallback((member: Member) => {
    setPendingDelete(member);
    setDeleteImpact([]);
  }, []);

  const openBatchDelete = useCallback(async () => {
    if (!canManageMembers || selectedIds.length === 0) {
      return;
    }
    setBatchDeleteOpen(true);
    setBatchLines(null);
    setBatchTargets([]);
    setBatchImpact([]);
    try {
      const roster = [];
      for (const id of selectedIds) {
        const known = members.find((member) => member.id === id);
        roster.push(known ?? (await getMember(id)));
      }
      let licenses: Awaited<ReturnType<typeof getLicensesList>> = [];
      try {
        licenses = await getLicensesList({
          clubId: selectedClubId ?? undefined,
          memberIds: selectedIds,
        });
      } catch (error) {
        setErrorMessage(error instanceof Error ? error.message : t("batchDeleteMembersLoadError"));
      }
      const counts = new Map<number, number>();
      licenses.forEach((license) => counts.set(license.member, (counts.get(license.member) ?? 0) + 1));
      setBatchTargets(roster);
      setBatchImpact(
        roster.map((member) => {
          const count = counts.get(member.id) ?? 0;
          return `${formatFullName(member)} · ${member.ltf_licenseid || "—"} · ${t("batchDeleteMembersCascadeColumnLabel")} ${count}`;
        }),
      );
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("batchDeleteMembersLoadError"));
    }
  }, [canManageMembers, members, selectedClubId, selectedIds, t]);

  const startCreate = () => {
    if (!canManageMembers) {
      return;
    }
    setMemberSaved(false);
    setCreateOpen(true);
  };

  const dropQuery = useCallback(
    (key: string) => {
      const next = new URLSearchParams(searchParams.toString());
      if (!next.has(key)) {
        return;
      }
      next.delete(key);
      const query = next.toString();
      router.replace(`${pathname}${query ? `?${query}` : ""}`, { scroll: false });
    },
    [pathname, router, searchParams],
  );

  useEffect(() => {
    if (searchParams.get("create") === "1" && canManageMembers) {
      setCreateOpen(true);
      dropQuery("create");
    }
  }, [canManageMembers, dropQuery, searchParams]);

  useEffect(() => {
    const rawId = Number(searchParams.get("delete"));
    if (!canManageMembers || !Number.isInteger(rawId) || rawId <= 0) {
      return;
    }
    dropQuery("delete");
    const known = members.find((member) => member.id === rawId);
    if (known) {
      void openMemberDelete(known);
      return;
    }
    void getMember(rawId)
      .then((member) => openMemberDelete(member))
      .catch(() => undefined);
  }, [canManageMembers, dropQuery, members, openMemberDelete, searchParams]);

  useEffect(() => {
    if (searchParams.get("batchDelete") === "1" && canManageMembers && selectedIds.length > 0 && !batchDeleteOpen) {
      dropQuery("batchDelete");
      void openBatchDelete();
    }
  }, [batchDeleteOpen, canManageMembers, dropQuery, openBatchDelete, searchParams, selectedIds.length]);

  const openOrderPage = () => {
    if (!canManageMembers || selectedIds.length === 0) {
      return;
    }
    if (typeof window !== "undefined") {
      window.sessionStorage.setItem(
        ORDER_LICENSE_STORAGE_KEY,
        JSON.stringify({
          selectedIds,
          selectedClubId,
          year: new Date().getFullYear(),
        })
      );
    }
    router.push(`/${locale}/dashboard/club/members/order-licenses`);
  };

  const applyMemberStatus = async (member: Member, nextIsActive: boolean) => {
    if (!canManageMembers) {
      return;
    }
    if (statusUpdatingSet.has(member.id)) {
      return;
    }
    setErrorMessage(null);
    setMembers((previous) =>
      previous.map((item) => (item.id === member.id ? { ...item, is_active: nextIsActive } : item))
    );
    setStatusUpdatingIds((previous) => [...previous, member.id]);
    try {
      const updatedMember = await updateMember(member.id, memberToUpdateBody(member, nextIsActive));
      setMembers((previous) =>
        previous.map((item) => (item.id === updatedMember.id ? updatedMember : item))
      );
    } catch (error) {
      setMembers((previous) =>
        previous.map((item) => (item.id === member.id ? { ...item, is_active: member.is_active } : item))
      );
      setErrorMessage(error instanceof Error ? error.message : "Failed to update member status.");
    } finally {
      setStatusUpdatingIds((previous) => previous.filter((id) => id !== member.id));
    }
  };

  const confirmRowStatusChange = () => {
    if (!pendingRowStatusMember) {
      return;
    }
    const next = !pendingRowStatusMember.is_active;
    void applyMemberStatus(pendingRowStatusMember, next);
    setPendingRowStatusMember(null);
  };

  const runBulkStatusChange = async (targetActive: boolean) => {
    if (!canManageMembers || selectedIds.length === 0) {
      return;
    }
    setBulkStatusBusy(true);
    setErrorMessage(null);
    let ok = 0;
    let failed = 0;
    try {
      for (const id of selectedIds) {
        try {
          const cached = members.find((member) => member.id === id);
          if (cached && cached.is_active === targetActive) {
            ok += 1;
            continue;
          }
          const m = cached ?? (await getMember(id));
          if (m.is_active === targetActive) {
            ok += 1;
            continue;
          }
          await updateMember(id, memberToUpdateBody(m, targetActive));
          ok += 1;
        } catch {
          failed += 1;
        }
      }
      if (failed > 0) {
        setErrorMessage(t("bulkStatusPartialResult", { ok, failed }));
      } else {
        setSelectedIds([]);
        lastSelectedMemberIdRef.current = null;
      }
      await loadData();
    } finally {
      setBulkStatusBusy(false);
      setBulkStatusOpen(false);
    }
  };

  const batchSummary = batchLines ? deleteBatchSummary(batchLines) : null;

  return (
    <ClubAdminLayout title={t("membersTitle")} subtitle={t("membersSubtitle")} hintSubtitle>
      <ActionNotices
        error={errorMessage}
        success={successMessage}
        onDismiss={() => {
          setErrorMessage(null);
          setSuccessMessage(null);
        }}
      />
      {grantNote ? <PageNotice tone="info">{grantNote}</PageNotice> : null}
      {memberSaved ? (
        <div data-guide="member.saved">
          <PageNotice tone="info">{t("memberCreated")}</PageNotice>
        </div>
      ) : null}
      <Modal
        isOpen={Boolean(pendingRowStatusMember)}
        onClose={() => setPendingRowStatusMember(null)}
        title={t("memberRowStatusConfirmTitle")}
        description={
          pendingRowStatusMember
            ? t("memberRowStatusConfirmDescription", {
                name: formatFullName(pendingRowStatusMember),
                nextStatus: pendingRowStatusMember.is_active ? t("inactiveLabel") : t("activeLabel"),
              })
            : undefined
        }
      >
        <div className="flex flex-wrap justify-end gap-3">
          <Button variant="outline" onClick={() => setPendingRowStatusMember(null)}>
            {common("deleteCancelButton")}
          </Button>
          <Button onClick={confirmRowStatusChange}>{t("memberRowStatusConfirmAction")}</Button>
        </div>
      </Modal>

      <Modal
        isOpen={bulkStatusOpen}
        onClose={() => !bulkStatusBusy && setBulkStatusOpen(false)}
        title={t("bulkChangeStatusTitle")}
        description={
          selectedStatusBreakdown.showActivate && !selectedStatusBreakdown.showDeactivate
            ? t("bulkChangeStatusSetActiveDescription", { count: selectedStatusBreakdown.total })
            : selectedStatusBreakdown.showDeactivate && !selectedStatusBreakdown.showActivate
              ? t("bulkChangeStatusSetInactiveDescription", { count: selectedStatusBreakdown.total })
              : t("bulkChangeStatusMixedDescription", { count: selectedStatusBreakdown.total })
        }
      >
        <div className="flex flex-wrap justify-end gap-2">
          <Button
            variant="outline"
            disabled={bulkStatusBusy}
            onClick={() => setBulkStatusOpen(false)}
          >
            {common("deleteCancelButton")}
          </Button>
          {selectedStatusBreakdown.showActivate ? (
            <Button
              variant={selectedStatusBreakdown.showDeactivate ? "secondary" : "default"}
              disabled={bulkStatusBusy}
              onClick={() => void runBulkStatusChange(true)}
            >
              {t("bulkActivateSelected")}
            </Button>
          ) : null}
          {selectedStatusBreakdown.showDeactivate ? (
            <Button
              variant="destructive"
              disabled={bulkStatusBusy}
              onClick={() => void runBulkStatusChange(false)}
            >
              {t("bulkDeactivateSelected")}
            </Button>
          ) : null}
        </div>
      </Modal>

      <div className="space-y-3">
        <div className="flex flex-col gap-3">
          <div className="flex flex-col gap-3 rounded-[var(--radius-card)] border border-[var(--border)] bg-[var(--surface)] p-3">
            <div className="flex min-w-0 flex-wrap items-center gap-3">
              <div className="flex min-w-[10rem] flex-1 flex-wrap items-center gap-2">
                <Input
                  className="w-full max-w-xs"
                  placeholder={t("searchMembersPlaceholder")}
                  aria-label={t("searchMembersPlaceholder")}
                  value={searchInput}
                  onChange={(event) => setSearchInput(event.target.value)}
                />
                {issue ? (
                  <MemberIssueChip
                    label={issue === "missing_ltf_licenseid" ? common("issueChipMissingId") : common("issueChipNoLicense")}
                    detail={
                      issue === "missing_ltf_licenseid"
                        ? t("membersMissingLtfLicenseIdFilterMessage")
                        : t("membersWithoutValidLicenseFilterMessage")
                    }
                    dismissLabel={common("filterLicensesClear")}
                    onDismiss={dismissIssueFilter}
                  />
                ) : null}
              </div>
              <PageSizeSelect
                value={pageSize}
                onChange={setPageSize}
                ariaLabel={common("rowsPerPageLabel")}
                allLabel={common("rowsPerPageAll")}
              />
            </div>
            <MemberFilterBar
              resetLabel={common("resetFilters")}
              onReset={() => {
                setMemberStatusFilter("active");
                setAccountFilter("all");
                setTeamFilter([]);
                if (issue) {
                  dismissIssueFilter();
                }
              }}
              groups={[
                {
                  id: "status",
                  label: common("filterGroupStatus"),
                  count: memberStatusFilter === "all" ? 0 : 1,
                  pressedLabel: common("filterGroupCountLabel", {
                    label: common("filterGroupStatus"),
                    count: memberStatusFilter === "all" ? 0 : 1,
                  }),
                  children: (
                    <FilterPills
                      ariaLabel={t("membersStatusFilterAriaLabel")}
                      layout="wrap"
                      disabled={!statusFilterHydrated || Boolean(issue)}
                      value={memberStatusFilter}
                      onChange={setMemberStatusFilter}
                      options={[
                        { value: "all", title: t("filterAllTitle"), count: memberFacetCounts.all },
                        { value: "active", title: t("filterActiveTitle"), count: memberFacetCounts.active },
                        { value: "inactive", title: t("filterInactiveTitle"), count: memberFacetCounts.inactive },
                      ]}
                    />
                  ),
                },
                {
                  id: "user",
                  label: common("filterGroupUser"),
                  count: accountFilter === "all" ? 0 : 1,
                  pressedLabel: common("filterGroupCountLabel", {
                    label: common("filterGroupUser"),
                    count: accountFilter === "all" ? 0 : 1,
                  }),
                  children: (
                    <FilterPills
                      ariaLabel={t("accountFilterAria")}
                      layout="wrap"
                      value={accountFilter}
                      onChange={setAccountFilter}
                      options={[
                        { value: "all", title: t("accountFilterAll") },
                        { value: "none", title: t("accountFilterNone") },
                        { value: "pending", title: t("accountFilterPending") },
                        { value: "active", title: t("accountFilterActive") },
                        { value: "disabled", title: t("accountFilterDisabled") },
                      ]}
                    />
                  ),
                },
                ...(showTeams
                  ? [
                      {
                        id: "person",
                        label: common("filterGroupPerson"),
                        count: teamFilter === "none" || teamFilter.length > 0 ? 1 : 0,
                        pressedLabel: common("filterGroupCountLabel", {
                          label: common("filterGroupPerson"),
                          count: teamFilter === "none" || teamFilter.length > 0 ? 1 : 0,
                        }),
                        children: <TeamFilter teams={clubTeams} value={teamFilter} onChange={setTeamFilter} />,
                      },
                    ]
                  : []),
              ]}
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            {canManageMembers ? (
              <div className="flex min-h-[var(--control-height)] flex-wrap items-center gap-3">
                <ActionMenu
                  label={t("membersMenuLabel")}
                  guide="members.menu"
                  actions={[
                    { key: "create", guide: "members.create", icon: <UserPlus aria-hidden />, label: t("createMember"), onSelect: startCreate },
                    ...(dataOn
                      ? [
                          {
                            key: "import",
                            guide: "members.import" as const,
                            icon: <Upload aria-hidden />,
                            label: importT("importMembers"),
                            onSelect: () => router.push(`/${locale}/dashboard/club/members/import`),
                          },
                        ]
                      : []),
                  ]}
                />

                <ActionMenu
                  label={common("batchActionsLabel")}
                  disabled={selectedIds.length === 0}
                  guide="members.batch-actions"
                  actions={[
                    { key: "delete", label: common("batchDeleteLabel"), onSelect: () => void openBatchDelete() },
                    {
                      key: "accounts",
                      label: t("createUserAccounts"),
                      disabled: !canBulkCreateAccounts(selectedIds, members),
                      onSelect: () => setAccountPanel({ intent: "create", ids: selectedIds }),
                    },
                    {
                      key: "order-license",
                      guide: "members.order-license",
                      label: t("actionOrderLicense"),
                      onSelect: openOrderPage,
                    },
                    ...(clubsMayPrint
                      ? [
                          {
                            key: "print-cards",
                            label: t("printLicenceCardsAction"),
                            onSelect: () => {
                              if (selectedIds.length > 0) {
                                setPrintCardsOpen(true);
                              }
                            },
                          },
                        ]
                      : []),
                    {
                      key: "change-status",
                      label: t("actionChangeStatus"),
                      onSelect: () => {
                        if (selectedIds.length > 0) {
                          setBulkStatusOpen(true);
                        }
                      },
                    },
                  ]}
                />

                {selectedIds.length > 0 ? (
                  <div className="flex flex-wrap items-center gap-3 text-sm text-[var(--muted)]">
                    <span className="font-medium text-[var(--foreground)]">
                      {t("selectedMembersCountLabel", { count: selectedIds.length })}
                    </span>
                    {otherPageCount > 0 ? (
                      <span className="text-muted">
                        {t("selectedOnOtherPagesLabel", { count: otherPageCount })}
                      </span>
                    ) : null}
                    <button
                      type="button"
                      className="min-h-[var(--control-height)] rounded-[var(--radius-form)] px-2 text-sm font-medium text-[var(--accent)] underline-offset-4 hover:underline"
                      onClick={clearSelection}
                    >
                      {t("clearSelection")}
                    </button>
                  </div>
                ) : (
                  <div className="group relative">
                    <button
                      type="button"
                      className="inline-flex h-[var(--control-height)] min-h-[var(--control-height)] w-[var(--control-height)] items-center justify-center rounded-[var(--radius-form)] text-muted transition-colors hover:bg-secondary hover:text-foreground"
                      aria-label={t("membersSelectionHintAriaLabel")}
                      aria-expanded={actionsHintOpen}
                      onClick={() => setActionsHintOpen((open) => !open)}
                      onBlur={() => setActionsHintOpen(false)}
                    >
                      <CircleAlert className="h-4 w-4" />
                    </button>
                    <span
                      role="tooltip"
                      className={`absolute left-0 top-full z-20 mt-2 w-max max-w-xs rounded-[var(--radius-form)] border border-border bg-surface px-3 py-2 text-sm text-muted shadow-[var(--shadow-card)] ${
                        actionsHintOpen ? "visible" : "invisible group-hover:visible group-focus-within:visible"
                      }`}
                    >
                      {t("membersSelectionHintShort")}
                    </span>
                  </div>
                )}
              </div>
            ) : (
              <div />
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

        {memberList.showSkeleton ? (
          <EmptyState title={t("loadingTitle")} description={t("loadingSubtitle")} loading />
        ) : memberList.rows.length === 0 ? (
          <EmptyState title={t("noResultsTitle")} description={t("noMembersResultsSubtitle")} />
        ) : (
          <EntityTable
            columns={[
              ...(canManageMembers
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
                      render: (member: Member) => (
                        <span
                          className="inline-flex"
                          onClick={(e) => e.stopPropagation()}
                          onKeyDown={(e) => e.stopPropagation()}
                        >
                          <Checkbox
                            aria-label={common("selectRowLabel")}
                            data-guide="members.select-row"
                            checked={selectedIds.includes(member.id)}
                            onPointerDown={(event) => {
                              rowSelectModifierRef.current = {
                                shiftKey: event.shiftKey,
                                ctrlKey: event.ctrlKey,
                                metaKey: event.metaKey,
                              };
                            }}
                            onCheckedChange={() =>
                              toggleSelectRow(member.id, rowSelectModifierRef.current)
                            }
                          />
                        </span>
                      ),
                    },
                  ]
                : []),
              {
                key: "name",
                header: common("fullNameLabel"),
                sortable: true,
                render: (member: Member) => (
                  <span className="inline-flex flex-wrap items-center gap-2">
                    <span>{formatFullName(member)}</span>
                    {member.card_verified ? (
                      <VerifiedBadge
                        iconOnly
                        label={
                          member.card_verified_at
                            ? verifyT("verifiedOn", { date: formatDisplayDate(member.card_verified_at) })
                            : verifyT("badge")
                        }
                      />
                    ) : null}
                    {member.is_competing ? <CompetingBadge iconOnly label={common("competingBadge")} /> : null}
                    {member.competing_badge ? (
                      <MedicoBadge
                        compact
                        colour={member.competing_badge}
                        examinedOn={member.examined_on}
                        reexamYear={member.reexam_year}
                      />
                    ) : null}
                  </span>
                ),
              },
              {
                key: "media",
                header: mediaT("mediaBadge"),
                render: (member: Member) => (
                  <MediaConsentBadge
                    social={Boolean(member.media_social)}
                    web={Boolean(member.media_web)}
                    print={Boolean(member.media_print)}
                  />
                ),
              },
              {
                key: "account",
                header: t("accountColumn"),
                sortable: true,
                render: (member: Member) => (
                  <span className="inline-flex flex-wrap items-center gap-2">
                    <MemberAccountBadge
                      state={member.account_state ?? "none"}
                      label={accountLabel(member.account_state)}
                    />
                    {member.picture_review === "pending" && !readOnly ? (
                      <PhotoReviewMark
                        label={t("pictureReviewBadge")}
                        onOpen={canDecidePhoto ? () => setReviewMemberId(member.id) : undefined}
                      />
                    ) : null}
                  </span>
                ),
              },
              {
                key: "sex",
                header: t("sexLabel"),
                sortable: true,
                render: (member) => (
                  <SexMark sex={member.sex} label={member.sex === "F" ? "Female" : "Male"} />
                ),
              },
              { key: "belt_rank", header: t("beltRankLabel"), sortable: true },
              { key: "ltf_licenseid", header: t("ltfLicenseLabel"), sortable: true },
              {
                key: "current_licenses",
                header: t("licensesColumnLabel"),
                render: (member: Member) => {
                  const licenses = member.current_licenses ?? [];
                  if (licenses.length === 0) {
                    return <span className="text-muted">—</span>;
                  }
                  return (
                    <div className="flex flex-wrap gap-1">
                      {licenses.map((license) => (
                        <LicenseStatusMark
                          key={license.id}
                          status={license.status}
                          displayStatus={license.display_status}
                          scheduledOn={license.scheduled_activation_date}
                          label={`${license.license_type_name} ${license.year}`}
                          tone={license.status === "active" ? "success" : license.status === "suspended" || license.status === "revoked" ? "danger" : "warning"}
                          underInvestigation={Boolean(license.under_investigation)}
                          sanctionUntil={license.sanction_until}
                          sanctionOpenEnded={license.sanction_open_ended}
                        />
                      ))}
                    </div>
                  );
                },
              },
              {
                key: "date_of_birth",
                header: t("dobLabel"),
                sortable: true,
                render: (member) => formatDisplayDate(member.date_of_birth),
              },
              {
                key: "is_active",
                header: t("isActiveLabel"),
                sortable: true,
                render: (member) => {
                  const isUpdating = statusUpdatingSet.has(member.id);
                  if (!canManageMembers) {
                    return (
                      <StatusBadge
                        label={member.is_active ? t("activeLabel") : t("inactiveLabel")}
                        tone={member.is_active ? "success" : "neutral"}
                      />
                    );
                  }
                  return (
                    <button
                      type="button"
                      disabled={isUpdating}
                      aria-label={t("actionChangeStatus")}
                      className={`inline-flex h-5 items-center justify-center rounded-[var(--radius-chip)] border border-[var(--border)] px-1.5 text-xs font-medium hover:opacity-80 ${
                        member.is_active ? "badge-success" : "bg-secondary text-[var(--default-foreground)]"
                      } ${isUpdating ? "cursor-wait opacity-70" : ""}`}
                      onClick={(e) => {
                        e.stopPropagation();
                        setPendingRowStatusMember(member);
                      }}
                    >
                      {member.is_active ? t("activeLabel") : t("inactiveLabel")}
                    </button>
                  );
                },
              },
              ...(canManageMembers
                ? [
                    {
                      key: "actions",
                      header: t("actionsLabel"),
                      render: (member: Member) => (
                        <div onClick={(event) => event.stopPropagation()}>
                          <RowActionMenu
                            label={common("rowActionsLabel")}
                            actions={[
                              {
                                key: "edit",
                        icon: <Pencil aria-hidden />,
                                label: t("editAction"),
                                onSelect: () => router.push(`/${locale}/dashboard/club/members/${member.id}?edit=1`),
                              },
                              ...verifyMemberMenuAction({
                                verified: Boolean(member.card_verified),
                                label: verifyT("verifyMember"),
                                onSelect: () => router.push(memberVerifyPath(locale, "club", member.id)),
                                canUnlock: true,
                                unlockLabel: verifyT("unlockCardCheck"),
                                onUnlock: () => router.push(memberVerifyPath(locale, "club", member.id)),
                              }),
                              ...(accountRowAction(
                                member.account_state,
                                member.user != null && member.user === currentUserId,
                              ) === "create"
                                ? [
                                    {
                                      key: "create",
                        icon: <UserPlus aria-hidden />,
                                      label: t("createUserAccount"),
                                      onSelect: () => openAccount(member, "create"),
                                    },
                                  ]
                                : []),
                              ...(accountRowAction(
                                member.account_state,
                                member.user != null && member.user === currentUserId,
                              ) === "copy"
                                ? [
                                    {
                                      key: "copy",
                        icon: <Copy aria-hidden />,
                                      label: t("copyFirstLoginLink"),
                                      onSelect: () => openAccount(member, "copy"),
                                    },
                                  ]
                                : []),
                              ...(member.minor_account
                                ? [
                                    {
                                      key: "reset",
                                      icon: <KeyRound aria-hidden />,
                                      label: t("accountSendReset"),
                                      onSelect: () => {
                                        void postMemberAccounts({
                                          action: "send_reset",
                                          member_ids: [member.id],
                                          locale,
                                        })
                                          .then((result) => {
                                            const skipped = result.skipped?.find((row) => row.member_id === member.id);
                                            if (skipped?.reason === "reset_stopped") {
                                              setGrantNote(t("accountResetStopped"));
                                              return;
                                            }
                                            if ((result.sent ?? 0) > 0) {
                                              setSuccessMessage(t("accountResetSent"));
                                            }
                                          })
                                          .catch(() => setErrorMessage(t("accountNothingToCreate")));
                                      },
                                    },
                                  ]
                                : []),
                              ...(() => {
                                const choice = clubAdminGrantChoice({
                                  canGrant: canManageMembers,
                                  clubId: member.club,
                                  accountState: member.account_state,
                                  isHomeClubAdmin: member.is_home_club_admin,
                                });
                                if (choice === "hidden") {
                                  return [];
                                }
                                if (choice === "already") {
                                  return [
                                    {
                                      key: "club-admin",
                                      icon: <ShieldCheck aria-hidden />,
                                      label: t("alreadyClubAdminAction"),
                                      disabled: true,
                                      onSelect: () => undefined,
                                    },
                                  ];
                                }
                                return [
                                  {
                                    key: "club-admin",
                                    icon: <ShieldCheck aria-hidden />,
                                    label: t("addClubAdminAction"),
                                    onSelect: () => void grantClubAdmin(member),
                                  },
                                ];
                              })(),
                              ...(member.picture_review === "pending" && canDecidePhoto
                                ? [
                                    {
                                      key: "review-photo",
                                      icon: <ImageIcon aria-hidden />,
                                      label: t("pictureReviewAction"),
                                      onSelect: () => setReviewMemberId(member.id),
                                    },
                                  ]
                                : []),
                              {
                                key: "delete",
                                icon: <Trash2 aria-hidden />,
                                label: t("deleteAction"),
                                destructive: true,
                                onSelect: () => void openMemberDelete(member),
                              },
                            ]}
                          />
                        </div>
                      ),
                    },
                  ]
                : []),
            ]}
            rows={memberList.rows}
            sort={tableSort}
            onSortChange={setTableSort}
            onRowClick={(member) => router.push(`/${locale}/dashboard/club/members/${member.id}`)}
          />
        )}
      </div>
      <PictureReviewPanel
        open={reviewMemberId != null}
        memberId={reviewMemberId}
        namespace="ClubAdmin"
        onClose={() => setReviewMemberId(null)}
        onDecided={() => {
          setReviewMemberId(null);
          void loadData();
        }}
      />
      <MemberAccountPanel
        open={accountPanel !== null}
        namespace="ClubAdmin"
        memberIds={accountPanel?.ids ?? []}
        intent={accountPanel?.intent ?? "create"}
        onClose={() => setAccountPanel(null)}
        onDone={() => {
          setSelectedIds([]);
          lastSelectedMemberIdRef.current = null;
          void loadData();
        }}
      />
      <MemberFormPanel
        open={createOpen}
        mode="create"
        clubs={[]}
        selectedClubId={selectedClubId}
        requireSsn={clubManagementOn}
        onClose={() => setCreateOpen(false)}
        onSaved={async () => {
          setCreateOpen(false);
          setMemberSaved(true);
          await loadData();
        }}
      />
      <DeleteConfirmModal
        isOpen={pendingDelete !== null}
        title={t("singleDeleteMemberTitle")}
        description={
          pendingDelete
            ? `${formatFullName(pendingDelete)} · ${pendingDelete.ltf_licenseid || "—"} · ${pendingDelete.is_active ? t("activeLabel") : t("inactiveLabel")}. ${t("singleDeleteMemberWarning")}`
            : t("singleDeleteMemberWarning")
        }
        listTitle={deleteImpact.length > 0 ? t("singleDeleteMemberCascadeTitle") : undefined}
        listItems={deleteImpact}
        confirmLabel={t("singleDeleteMemberConfirmAction")}
        cancelLabel={t("singleDeleteMemberBackAction")}
        onCancel={() => {
          if (!deleteBusy) {
            setPendingDelete(null);
          }
        }}
        onConfirm={() => {
          if (!pendingDelete) {
            return;
          }
          setDeleteBusy(true);
          void deleteMember(pendingDelete.id)
            .then(async () => {
              setPendingDelete(null);
              setSelectedIds((current) => current.filter((id) => id !== pendingDelete.id));
              await loadData();
            })
            .catch((error) => {
              if (!pendingDelete) {
                return;
              }
              const reason = memberDeleteFailureReason(error, t);
              setErrorMessage(
                memberDeleteBlockedNotice(
                  formatFullName(pendingDelete),
                  reason || t("singleDeleteMemberDeleteError"),
                ),
              );
            })
            .finally(() => setDeleteBusy(false));
        }}
      />
      <Modal
        isOpen={batchDeleteOpen}
        onClose={() => {
          if (!deleteBusy) {
            setBatchDeleteOpen(false);
            setBatchLines(null);
          }
        }}
        title={batchLines ? t("batchDeleteMembersResultTitle") : t("batchDeleteMembersTitle")}
        description={
          batchLines
            ? t("batchDeleteMembersResultSummary", {
                deleted: batchSummary?.deleted ?? 0,
                failed: batchSummary?.failed ?? 0,
              })
            : t("batchDeleteMembersWarning")
        }
      >
        {batchLines ? (
          <ol className="space-y-3">
            {batchLines.map((line) => (
              <li key={line.id} className="flex flex-wrap items-start gap-2 text-sm">
                <span className="font-medium text-foreground">{line.name}</span>
                <StatusBadge
                  label={line.deleted ? t("batchDeleteMemberDeleted") : t("batchDeleteMemberNotDeleted")}
                  tone={line.deleted ? "success" : "danger"}
                />
                {line.deleted ? null : (
                  <BatchDeleteReason blocks={line.blocks} message={line.message} locale={locale} />
                )}
              </li>
            ))}
          </ol>
        ) : batchImpact.length > 0 ? (
          <div className="rounded-[var(--radius-card)] border border-border bg-secondary/40 p-3 text-sm text-muted">
            <p className="font-medium text-foreground">{t("batchDeleteMembersPreviewTitle")}</p>
            <ol className="mt-2 list-decimal space-y-2 pl-5">
              {batchImpact.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ol>
          </div>
        ) : null}
        <div className="mt-3 flex flex-wrap justify-end gap-2">
          {batchLines ? (
            <Button
              type="button"
              variant="outline"
              onClick={() => {
                setBatchDeleteOpen(false);
                setBatchLines(null);
              }}
            >
              {common("modalClose")}
            </Button>
          ) : (
            <>
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  if (!deleteBusy) {
                    setBatchDeleteOpen(false);
                  }
                }}
              >
                {t("batchDeleteMembersBackAction")}
              </Button>
              {deleteBusy ? null : (
                <Button
                  type="button"
                  variant="destructive"
                  onClick={() => {
                    const targets =
                      batchTargets.length > 0
                        ? batchTargets
                        : members.filter((member) => selectedIds.includes(member.id));
                    setDeleteBusy(true);
                    void (async () => {
                      const lines: BatchDeleteLine[] = [];
                      for (const member of targets) {
                        const name = formatFullName(member);
                        try {
                          await deleteMember(member.id);
                          lines.push({ id: member.id, name, deleted: true, blocks: null, message: "" });
                        } catch (error) {
                          const blocks = readMemberDeleteBlocks(error);
                          lines.push({
                            id: member.id,
                            name,
                            deleted: false,
                            blocks,
                            message: memberDeleteFailureReason(error, t),
                          });
                        }
                      }
                      setBatchLines(lines);
                      setSelectedIds(deleteBatchSummary(lines).failedIds);
                      await loadData();
                    })().finally(() => setDeleteBusy(false));
                  }}
                >
                  {t("batchDeleteMembersConfirmAction")}
                </Button>
              )}
            </>
          )}
        </div>
      </Modal>
      <PrintLicenceCardsPanel
        open={printCardsOpen}
        onClose={() => setPrintCardsOpen(false)}
        locale={locale}
        clubId={selectedClubId}
        source="members"
        memberIds={selectedIds}
      />
    </ClubAdminLayout>
  );
}

function BatchDeleteReason({
  blocks,
  message,
  locale,
}: {
  blocks: MemberDeleteBlocks | null;
  message: string;
  locale: string;
}) {
  const t = useTranslations("ClubAdmin");
  if (!blocks) {
    return <span className="text-muted">{message}</span>;
  }
  const pieces = memberDeleteBlockPieces(t, blocks);
  return (
    <span className="text-muted">
      {pieces.map((piece, index) => {
        const separator = index === 0 ? "" : piece.kind === "hint" ? ". " : ", ";
        if (piece.kind === "invoice") {
          return (
            <span key={`${piece.kind}-${piece.id}`}>
              {separator}
              <Link
                href={`/${locale}/dashboard/club/invoices/${piece.id}`}
                className="text-link underline-offset-4 hover:underline"
              >
                {piece.text}
              </Link>
            </span>
          );
        }
        return (
          <span key={`${piece.kind}-${index}`}>
            {separator}
            {piece.text}
          </span>
        );
      })}
    </span>
  );
}
