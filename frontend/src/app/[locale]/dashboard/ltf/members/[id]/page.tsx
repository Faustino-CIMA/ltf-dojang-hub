"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useParams, usePathname, useRouter, useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import {
  ArrowLeftRight,
  Award,
  Copy,
  History,
  IdCard,
  Landmark,
  Pencil,
  User,
  UserPlus,
} from "lucide-react";

import { EmptyState } from "@/components/club-admin/empty-state";
import { MemberHistoryTimeline } from "@/components/history/member-history-timeline";
import { CurrentLicensesPanel } from "@/components/member/current-licenses-panel";
import { ProfilePhotoManager } from "@/components/profile-photo/profile-photo-manager";
import { faceCheckEditorLabels } from "@/lib/face-check";
import { LtfAdminLayout } from "@/components/ltf-admin/ltf-admin-layout";
import { staffFunctionLabel as staffFunctionText } from "@/lib/ltf-staff-label";
import { LtfStaffPanel, type StaffPanelMode } from "@/components/ltf-admin/ltf-staff-panel";
import { MemberAccountBadge } from "@/components/members/member-account-badge";
import { CompetingBadge } from "@/components/members/competing-badge";
import { VerifiedBadge } from "@/components/members/verified-badge";
import { MemberAccountPanel } from "@/components/members/member-account-panel";
import { Button } from "@/components/ui/button";
import { RowActionMenu } from "@/components/ui/row-action-menu";
import { StatusBadge } from "@/components/ui/status-badge";
import { MedicoBadge } from "@/components/members/medico-badge";
import { MedicoSportifPanel } from "@/components/members/medico-sportif-panel";
import {
  FormPanel,
  PageNotice,
  ActionNotices
} from "@/components/ui/list-page-chrome";
import { MemberClubMovementPanel } from "@/components/member/member-club-movement-panel";
import { MemberCommitteePanel } from "@/components/member/member-committee-panel";
import { apiRequest } from "@/lib/api";
import { staffActionErrorMessage } from "@/lib/staff-action-error";
import { UnderlineTabs } from "@/components/ui/underline-tabs";
import {
  Club,
  LicenseType,
  LtfStaffInput,
  Member,
  MemberHistoryResponse,
  createLtfStaff,
  deleteLtfStaff,
  downloadMemberProfilePicture,
  getClubs,
  getLicenseTypes,
  getMember,
  getMemberHistory,
  issueLtfStaffLicense,
  revokeLtfStaffLicense,
  updateLtfStaff,
} from "@/lib/ltf-admin-api";
import { displayClubName } from "@/lib/club-label";
import { accountRowAction } from "@/lib/member-accounts";
import { formatFullName } from "@/lib/person-name";
import { getMemberClubTransfers, MemberClubTransferHistory } from "@/lib/club-admin-api";

const MEMBER_DETAIL_TABS = [
  "overview",
  "current-licenses",
  "license-history",
  "grades",
  "committee",
  "club-movements",
] as const;

type MemberDetailTab = (typeof MEMBER_DETAIL_TABS)[number];

function parseMemberDetailTab(value: string | null): MemberDetailTab {
  if (value && (MEMBER_DETAIL_TABS as readonly string[]).includes(value)) {
    return value as MemberDetailTab;
  }
  return "overview";
}

export default function LtfMemberDetailPage() {
  const t = useTranslations("LtfAdmin");
  const verifyT = useTranslations("Verification");
  const commonT = useTranslations("Common");
  const params = useParams();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const rawLocale = params?.locale;
  const rawId = params?.id;
  const locale = typeof rawLocale === "string" ? rawLocale : "en";
  const memberId = typeof rawId === "string" ? Number(rawId) : Number(rawId?.[0]);
  const urlTab = parseMemberDetailTab(searchParams.get("tab"));
  const [activeTab, setActiveTabState] = useState<MemberDetailTab>(urlTab);

  const [member, setMember] = useState<Member | null>(null);
  const [history, setHistory] = useState<MemberHistoryResponse | null>(null);
  const [clubMoves, setClubMoves] = useState<MemberClubTransferHistory | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [currentRole, setCurrentRole] = useState<string | null>(null);
  const [currentUserId, setCurrentUserId] = useState<number | null>(null);
  const [accountPanel, setAccountPanel] = useState<"create" | "copy" | null>(null);
  const [clubs, setClubs] = useState<Club[]>([]);
  const [licenseTypes, setLicenseTypes] = useState<LicenseType[]>([]);
  const [panelMode, setPanelMode] = useState<StaffPanelMode | null>(null);
  const [panelBusy, setPanelBusy] = useState(false);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  useEffect(() => {
    setActiveTabState(urlTab);
  }, [urlTab]);

  const setActiveTab = useCallback(
    (tab: MemberDetailTab) => {
      setActiveTabState(tab);
      const nextParams = new URLSearchParams(searchParams.toString());
      if (tab === "overview") {
        nextParams.delete("tab");
      } else {
        nextParams.set("tab", tab);
      }
      const nextQuery = nextParams.toString();
      const currentQuery = searchParams.toString();
      if (nextQuery === currentQuery) {
        return;
      }
      router.replace(`${pathname}${nextQuery ? `?${nextQuery}` : ""}`, { scroll: false });
    },
    [pathname, router, searchParams]
  );

  const loadMember = useCallback(async () => {
    if (!memberId) {
      setErrorMessage(t("memberNotFound"));
      setIsLoading(false);
      return;
    }
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const [memberResponse, historyResponse, movementResponse, me, clubRows, typeRows] = await Promise.all([
        getMember(memberId),
        getMemberHistory(memberId),
        getMemberClubTransfers(memberId),
        apiRequest<{ role: string; id: number }>("/api/auth/me/"),
        getClubs().catch(() => [] as Club[]),
        getLicenseTypes().catch(() => [] as LicenseType[]),
      ]);
      setCurrentRole(me.role);
      setCurrentUserId(me.id);
      setClubs(clubRows);
      setLicenseTypes(typeRows);
      setMember(memberResponse);
      setHistory(historyResponse);
      setClubMoves(movementResponse);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : "Failed to load member.");
    } finally {
      setIsLoading(false);
    }
  }, [memberId, t]);

  const handlePhotoDownload = useCallback(async () => {
    if (!member) {
      return;
    }
    const photoBlob = await downloadMemberProfilePicture(member.id);
    const objectUrl = URL.createObjectURL(photoBlob);
    const anchor = document.createElement("a");
    anchor.href = objectUrl;
    anchor.download = `${member.first_name}-${member.last_name}-profile-picture.jpg`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(objectUrl);
  }, [member]);

  useEffect(() => {
    loadMember();
  }, [loadMember]);

  const licenseHistoryCount = useMemo(() => {
    const licenses = new Set((history?.license_history ?? []).map((entry) => entry.license));
    return licenses.size;
  }, [history]);
  const gradeHistoryCount = history?.grade_history.length ?? 0;
  const committeeCount = history?.committee_history?.length ?? 0;
  const showCommittee = currentRole !== "ltf_finance";
  const clubMovementCount = clubMoves?.completed_transfer_count ?? 0;

  const title = member
    ? t("memberDetailTitle", { name: formatFullName(member) })
    : t("memberDetailTitleFallback");
  const canManageStaff = currentRole === "ltf_admin";
  const staffFunctionLabel = staffFunctionText(t, member?.ltf_staff?.function);

  const submitPanel = async (mode: StaffPanelMode, input: LtfStaffInput) => {
    if (!member) return;
    setPanelBusy(true);
    setErrorMessage(null);
    setSuccessMessage(null);
    try {
      if (mode === "create") {
        await createLtfStaff({ ...input, member_id: member.id, locale });
      } else if (mode === "edit") {
        await updateLtfStaff(member.id, { ...input, locale });
      } else if (mode === "issue" && input.license_type && input.license_year) {
        await issueLtfStaffLicense(member.id, input.license_type, input.license_year);
      } else if (mode === "revoke") {
        await revokeLtfStaffLicense(member.id);
      } else if (mode === "delete") {
        const result = await deleteLtfStaff(member.id);
        if (result.deleted_member) {
          router.push(`/${locale}/dashboard/ltf/members`);
          return;
        }
      }
      setSuccessMessage(
        mode === "issue"
          ? t("staffLicenseIssued")
          : mode === "revoke"
            ? t("staffLicenseRevoked")
            : mode === "delete"
              ? t("staffDeleted")
              : t("staffSaved")
      );
      setPanelMode(null);
      await loadMember();
    } catch (error) {
      setErrorMessage(staffActionErrorMessage(error, t, t("staffSaved")));
    } finally {
      setPanelBusy(false);
    }
  };

  const historyTimelineShared = {
    licenseTitle: t("licenseHistoryTitle"),
    gradeTitle: t("gradeHistoryTitle"),
    emptyLabel: t("historyEmpty"),
    licenseYearLabel: t("historyLicenseYearColumn"),
    licenseTypeLabel: t("historyLicenseTypeColumn"),
    licenseStatusLabel: t("historyLicenseStatusColumn"),
    licenseStartLabel: t("historyLicenseStartColumn"),
    licenseExpiresLabel: t("historyLicenseExpiresColumn"),
    licenseIssuedLabel: t("historyLicenseIssuedColumn"),
    gradeDateLabel: t("historyGradeDateColumn"),
    gradeLabel: t("historyGradeColumn"),
    gradeIssuedByLabel: t("historyGradeIssuedByColumn"),
    previousPageLabel: commonT("paginationPrevious"),
    nextPageLabel: commonT("paginationNext"),
    pageLabel: (current: number, total: number) => commonT("paginationPage", { current, total }),
    licenseHistory: history?.license_history ?? [],
    gradeHistory: history?.grade_history ?? [],
  };

  return (
    <LtfAdminLayout title={title} subtitle={t("memberDetailSubtitle")}>
      <div className="space-y-3">
        <Button variant="outline" asChild>
          <Link href={`/${locale}/dashboard/ltf/members`}>{t("backToMembers")}</Link>
        </Button>

        <ActionNotices
          error={errorMessage}
          success={successMessage}
          onDismiss={() => {
            setErrorMessage(null);
            setSuccessMessage(null);
          }}
        />

        {isLoading ? (
          <EmptyState title={t("loadingTitle")} description={t("loadingSubtitle")} loading />
        ) : !member ? (
          <EmptyState title={t("noResultsTitle")} description={t("memberNotFound")} />
        ) : (
          <div className="space-y-3">
            {member.is_club_tourist ? (
              <PageNotice tone="warning">{t("clubTouristMemberHint")}</PageNotice>
            ) : null}

            <UnderlineTabs
              idPrefix="member-detail"
              ariaLabel={t("memberDetailTabsAriaLabel")}
              value={activeTab}
              onChange={setActiveTab}
              options={[
                { value: "overview", label: t("memberOverviewTab"), icon: User },
                {
                  value: "current-licenses",
                  label: t("memberCurrentLicensesTab"),
                  icon: IdCard,
                },
                {
                  value: "license-history",
                  label: t("memberLicenseHistoryTab"),
                  icon: History,
                  count: licenseHistoryCount,
                },
                {
                  value: "grades",
                  label: t("memberGradesTab"),
                  icon: Award,
                  count: gradeHistoryCount,
                },
                ...(showCommittee
                  ? [
                      {
                        value: "committee" as const,
                        label: t("memberCommitteeTab"),
                        icon: Landmark,
                        count: committeeCount,
                      },
                    ]
                  : []),
                {
                  value: "club-movements",
                  label: t("memberClubMovementsTab"),
                  icon: ArrowLeftRight,
                  count: clubMovementCount,
                },
              ]}
            />

            <div
              role="tabpanel"
              id="member-detail-panel"
              aria-labelledby={`member-detail-${activeTab}`}
              className="space-y-3"
            >
              {activeTab === "overview" ? (
                <>
                <FormPanel>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex min-w-0 flex-wrap items-center gap-2">
                      <h2 className="text-section text-foreground">{t("memberOverviewTab")}</h2>
                      <MemberAccountBadge
                        state={member.account_state ?? "none"}
                        label={
                          member.account_state === "pending"
                            ? t("accountBadgePending")
                            : member.account_state === "active"
                              ? t("accountBadgeActive")
                              : member.account_state === "disabled"
                                ? t("accountBadgeDisabled")
                                : t("accountBadgeNone")
                        }
                      />
                      {member.card_verified ? <VerifiedBadge label={verifyT("badge")} /> : null}
                      {member.is_competing ? <CompetingBadge label={commonT("competingBadge")} /> : null}
                      {member.competing_badge ? (
                        <MedicoBadge
                          colour={member.competing_badge}
                          examinedOn={member.examined_on}
                          reexamYear={member.reexam_year}
                        />
                      ) : null}
                    </div>
                    {canManageStaff ? (
                      <div className="flex items-center gap-2">
                      <Button variant="outline" size="sm" asChild>
                        <Link href={`/${locale}/dashboard/ltf/members/${member.id}/verify`}>{verifyT("verify")}</Link>
                      </Button>
                      <RowActionMenu
                        label={commonT("rowActionsLabel")}
                        actions={[
                          {
                            key: "edit",
                            label: t("staffEditAction"),
                            icon: <Pencil aria-hidden />,
                            onSelect: () => setPanelMode(member.is_ltf_staff ? "edit" : "create"),
                          },
                          ...(accountRowAction(member.account_state, member.user != null && member.user === currentUserId) ===
                          "create"
                            ? [{ key: "create", label: t("createUserAccount"), icon: <UserPlus aria-hidden />, onSelect: () => setAccountPanel("create") }]
                            : []),
                          ...(accountRowAction(member.account_state, member.user != null && member.user === currentUserId) ===
                          "copy"
                            ? [{ key: "copy", label: t("copyFirstLoginLink"), icon: <Copy aria-hidden />, onSelect: () => setAccountPanel("copy") }]
                            : []),
                        ]}
                      />
                      </div>
                    ) : null}
                  </div>
                  <p className="mt-1 text-sm text-muted">{t("membersReadOnlyHint")}</p>
                  <div className="mt-4">
                    <ProfilePhotoManager
                      imageUrl={member.profile_picture_url}
                      thumbnailUrl={member.profile_picture_thumbnail_url}
                      labels={{
                        sectionTitle: t("photoSectionTitle"),
                        sectionSubtitle: t("photoSectionSubtitle"),
                        changeButton: t("photoChangeButton"),
                        removeButton: t("photoRemoveButton"),
                        downloadButton: t("photoDownloadButton"),
                        modalTitle: t("photoModalTitle"),
                        modalDescription: t("photoModalDescription"),
                        dragDropLabel: t("photoDragDropLabel"),
                        selectFileButton: t("photoSelectFileButton"),
                        cameraButton: t("photoCameraButton"),
                        cameraCaptureButton: t("photoCameraCaptureButton"),
                        cameraCancelButton: t("photoCameraCancelButton"),
                        cameraStarting: t("photoCameraStarting"),
                        cameraUnavailable: t("photoCameraUnavailable"),
                        cameraPermissionDenied: t("photoCameraPermissionDenied"),
                        cameraStartError: t("photoCameraStartError"),
                        cameraSwitchButton: t("photoCameraSwitch"),
                        cameraSwitchError: t("photoCameraSwitchFailed"),
                        zoomLabel: t("photoZoomLabel"),
                        backgroundColorLabel: t("photoBackgroundColorLabel"),
                        removeBackgroundButton: t("photoRemoveBackgroundButton"),
                        removeBackgroundBusy: t("photoRemoveBackgroundBusy"),
                        removeBackgroundDownload: t("photoRemoveBackgroundDownload", { percent: "{percent}" }),
                        removeBackgroundPrepare: t("photoRemoveBackgroundPrepare"),
                        removeBackgroundPerson: t("photoRemoveBackgroundPerson"),
                        removeBackgroundEdges: t("photoRemoveBackgroundEdges"),
                        removeBackgroundColour: t("photoRemoveBackgroundColour"),
                        removeBackgroundFailed: t("photoRemoveBackgroundFailed"),
                        removeBackgroundRetry: t("photoRemoveBackgroundRetry"),
                        removeBackgroundWeak: t("photoRemoveBackgroundWeak"),
                        removeBackgroundRetrying: t("photoRemoveBackgroundRetrying"),
                        removeBackgroundOffline: t("photoRemoveBackgroundOffline"),
                        removeBackgroundShields: t("photoRemoveBackgroundShields"),
                        removeBackgroundFallback: t("photoRemoveBackgroundFallback"),
                        removeBackgroundServer: t("photoRemoveBackgroundServer"),
                        removeBackgroundServerFallback: t("photoRemoveBackgroundServerFallback"),
                        removalServer: t("photoRemovalServer"),
                        removalLocal: t("photoRemovalLocal"),
                        removalServerStatus: t("photoRemovalServerStatus"),
                        removalLocalStatus: t("photoRemovalLocalStatus"),
                        removalEngineGroup: t("photoRemovalEngineGroup"),
                        ...faceCheckEditorLabels(t),
                        consentLabel: t("photoConsentLabel"),
                        saveButton: t("photoSaveButton"),
                        saveBusy: t("photoSaveBusy"),
                        cancelButton: t("photoCancelButton"),
                        previewTitle: t("photoPreviewTitle"),
                        currentPhotoAlt: t("photoCurrentAlt"),
                        emptyPhotoLabel: t("photoEmptyLabel"),
                        removeBackgroundUnsupported: t("photoUnsupportedError"),
                      }}
                      readOnly
                      onDownload={handlePhotoDownload}
                    />
                  </div>
                  <div className="mt-4 grid gap-3 text-sm text-foreground md:grid-cols-2">
                    <div className="flex flex-col gap-1">
                      <span className="text-xs text-muted">{commonT("fullNameLabel")}</span>
                      <span className="inline-flex flex-wrap items-center gap-2 font-medium">
                        {formatFullName(member)}
                        {member.is_ltf_staff ? <StatusBadge label={staffFunctionLabel} tone="info" /> : null}
                      </span>
                    </div>
                    <div className="flex flex-col gap-1">
                      <span className="text-xs text-muted">{t("clubLabel")}</span>
                      <span className="font-medium">
                        {displayClubName(
                          member.club,
                          member.club ? clubs.find((club) => club.id === member.club)?.name : "",
                          { noClub: t("noClub"), unknownClub: t("unknownClub") },
                        )}
                      </span>
                    </div>
                    <div className="flex flex-col gap-1">
                      <span className="text-xs text-muted">{t("staffDetailFunction")}</span>
                      <span className="font-medium">{staffFunctionLabel || "-"}</span>
                    </div>
                    <div className="flex flex-col gap-1">
                      <span className="text-xs text-muted">{t("staffDetailLogin")}</span>
                      <span className="font-medium">
                        {member.linked_user
                          ? `${member.linked_user.username} (${member.linked_user.role})`
                          : t("staffNoLogin")}
                      </span>
                    </div>
                    <div className="flex flex-col gap-1">
                      <span className="text-xs text-muted">{t("beltRankLabel")}</span>
                      <span className="font-medium">{member.belt_rank || "-"}</span>
                    </div>
                    <div className="flex flex-col gap-1">
                      <span className="text-xs text-muted">{t("ltfLicenseLabel")}</span>
                      <span className="font-medium">{member.ltf_licenseid || "-"}</span>
                    </div>
                    <div className="flex flex-col gap-1">
                      <span className="text-xs text-muted">{t("wtLicenseLabel")}</span>
                      <span className="font-medium">{member.wt_licenseid || "-"}</span>
                    </div>
                  </div>
                  {canManageStaff ? (
                    <div className="mt-4 flex flex-wrap gap-2">
                      <Button
                        type="button"
                        variant="outline"
                        onClick={() => setPanelMode(member.is_ltf_staff ? "edit" : "create")}
                      >
                        {member.is_ltf_staff ? t("staffEditAction") : t("staffAddAction")}
                      </Button>
                      {!member.club && !member.current_licenses?.some((item) => item.status === "active" || item.status === "pending") ? (
                        <Button type="button" onClick={() => setPanelMode("issue")}>
                          {t("staffIssueAction")}
                        </Button>
                      ) : null}
                      {!member.club && member.current_licenses?.some((item) => item.status === "active" || item.status === "pending") ? (
                        <Button type="button" variant="outline" onClick={() => setPanelMode("revoke")}>
                          {t("staffRevokeAction")}
                        </Button>
                      ) : null}
                    </div>
                  ) : null}
                </FormPanel>
                <MedicoSportifPanel member={member} onChange={setMember} />
                </>
              ) : null}

              {activeTab === "current-licenses" ? (
                <CurrentLicensesPanel
                  memberId={member.id}
                  licenses={member.current_licenses ?? []}
                  title={t("currentLicensesTitle")}
                  subtitle={t("currentLicensesSubtitle")}
                  emptyLabel={t("currentLicensesEmpty")}
                  pendingHint={t("currentLicensesPendingHint")}
                  yearLabel={t("yearLabel")}
                  typeLabel={t("licenseTypeLabel")}
                  statusLabel={t("statusLabel")}
                  pendingLabel={t("statusPending")}
                  activeLabel={t("statusActive")}
                  expiredLabel={t("statusExpired")}
                  revokedLabel={t("statusRevoked")}
                  suspendedLabel={t("statusSuspended")}
                  cardPreviewTitle={t("cardPreviewTitle")}
                  cardPreviewFrontLabel={t("cardPreviewFrontLabel")}
                  cardPreviewBackLabel={t("cardPreviewBackLabel")}
                  cardPreviewUnavailable={t("cardPreviewUnavailable")}
                />
              ) : null}

              {activeTab === "license-history" ? (
                <FormPanel>
                  <h2 className="text-section text-foreground">{t("memberLicenseHistoryTab")}</h2>
                  <p className="mt-1 text-sm text-muted">{t("licenseHistorySubtitle")}</p>
                  <div className="mt-3">
                    <MemberHistoryTimeline {...historyTimelineShared} visibleSection="licenses" />
                  </div>
                </FormPanel>
              ) : null}

              {activeTab === "grades" ? (
                <FormPanel>
                  <h2 className="text-section text-foreground">{t("memberGradesTab")}</h2>
                  <p className="mt-1 text-sm text-muted">{t("gradeHistorySubtitle")}</p>
                  <div className="mt-3">
                    <MemberHistoryTimeline {...historyTimelineShared} visibleSection="grades" />
                  </div>
                </FormPanel>
              ) : null}

              {activeTab === "committee" && showCommittee ? (
                <MemberCommitteePanel terms={history?.committee_history ?? []} />
              ) : null}

              {activeTab === "club-movements" ? (
                <MemberClubMovementPanel
                  title={t("clubMovementHistoryTitle")}
                  subtitle={t("clubMovementHistorySubtitle")}
                  emptyLabel={t("clubMovementHistoryEmpty")}
                  fromLabel={t("clubMovementFromLabel")}
                  toLabel={t("clubMovementToLabel")}
                  dateLabel={t("clubMovementDateLabel")}
                  statusLabel={t("statusLabel")}
                  countLabel={t("clubMovementCountLabel")}
                  touristLabel={t("clubTouristBadge")}
                  touristHint={t("clubTouristMemberHint")}
                  history={clubMoves}
                />
              ) : null}
            </div>
          </div>
        )}
      </div>
      {member && accountPanel ? (
        <MemberAccountPanel
          open
          namespace="LtfAdmin"
          memberIds={[member.id]}
          intent={accountPanel}
          onClose={() => setAccountPanel(null)}
          onDone={() => {
            void loadMember();
          }}
        />
      ) : null}
      <LtfStaffPanel
        mode={panelMode}
        member={member}
        clubs={clubs}
        licenseTypes={licenseTypes}
        busy={panelBusy}
        onClose={() => setPanelMode(null)}
        onSubmit={(mode, input) => void submitPanel(mode, input)}
      />
    </LtfAdminLayout>
  );
}
