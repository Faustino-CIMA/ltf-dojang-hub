"use client";

import { useCallback, useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useTranslations } from "next-intl";

import { ActionNotices } from "@/components/ui/list-page-chrome";
import { EmptyState } from "@/components/club-admin/empty-state";
import { MemberLayout } from "@/components/member/member-layout";
import { MemberHistoryTimeline } from "@/components/history/member-history-timeline";
import { CurrentLicensesPanel } from "@/components/member/current-licenses-panel";
import { MemberCommitteePanel } from "@/components/member/member-committee-panel";
import { DownloadMyData } from "@/components/members/download-my-data";
import { MemberInvoices } from "@/components/member/member-invoices";
import { OwnSocialSecurity } from "@/components/members/own-social-security";
import { CommunicationLanguagePanel } from "@/components/members/communication-language-panel";
import { CompetingBadge } from "@/components/members/competing-badge";
import { MedicoBadge } from "@/components/members/medico-badge";
import { MedicoListPanel } from "@/components/members/medico-list-panel";
import { ProfilePhotoManager } from "@/components/profile-photo/profile-photo-manager";
import { faceCheckEditorLabels } from "@/lib/face-check";
import { apiRequest } from "@/lib/api";
import {
  deleteMemberProfilePicture,
  downloadMemberProfilePicture,
  Member,
  MemberHistoryResponse,
  getMember,
  getMemberHistory,
  getMembers,
} from "@/lib/ltf-admin-api";

type MeResponse = {
  id: number;
  username: string;
  role: string;
  minor_account?: boolean;
};

export default function MemberDashboardPage() {
  const t = useTranslations("Member");
  const licenseT = useTranslations("ClubAdmin");
  const commonT = useTranslations("Common");
  const router = useRouter();
  const params = useParams();
  const rawLocale = params?.locale;
  const locale = typeof rawLocale === "string" ? rawLocale : "en";
  const [member, setMember] = useState<Member | null>(null);
  const [history, setHistory] = useState<MemberHistoryResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [minorAccount, setMinorAccount] = useState(false);
  const [ownNumber, setOwnNumber] = useState("");

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const me = await apiRequest<MeResponse>("/api/auth/me/");
      setMinorAccount(Boolean(me.minor_account));
      if (me.role !== "member") {
        setErrorMessage(t("roleNotAllowed"));
        return;
      }
      const members = await getMembers();
      const ownMember = members[0] ?? null;
      if (!ownMember) {
        setMember(null);
        setHistory(null);
        return;
      }
      const historyResponse = await getMemberHistory(ownMember.id);
      const detail = await getMember(ownMember.id);
      setMember(ownMember);
      setOwnNumber(detail.social_security_number ?? "");
      setHistory(historyResponse);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : "Failed to load member history.");
    } finally {
      setIsLoading(false);
    }
  }, [t]);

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
    loadData();
  }, [loadData]);

  return (
    <MemberLayout title={t("title")} subtitle={t("subtitle")} hintSubtitle>
      <div className="space-y-3">
        <ActionNotices error={errorMessage} onDismiss={() => setErrorMessage(null)} />

        {isLoading ? (
          <EmptyState title={t("loadingTitle")} description={t("loadingSubtitle")} loading />
        ) : !member ? (
          <EmptyState title={t("emptyTitle")} description={t("emptySubtitle")} />
        ) : (
          <div className="space-y-3">
            <ProfilePhotoManager
              cameraFacing="user"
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
              onDelete={async () => {
                await deleteMemberProfilePicture(member.id);
                await loadData();
              }}
              onDownload={handlePhotoDownload}
              onEdit={() => router.push(`/${locale}/dashboard/member/photo`)}
            />

            <OwnSocialSecurity memberId={member.id} value={ownNumber} />

            <CommunicationLanguagePanel />

            {member.is_competing ? <CompetingBadge label={commonT("competingBadge")} /> : null}
            {member.competing_badge ? (
              <MedicoBadge colour={member.competing_badge} examinedOn={member.examined_on} reexamYear={member.reexam_year} />
            ) : null}
            <MedicoListPanel memberId={member.id} />

            <MemberInvoices />

            <DownloadMyData memberId={member.id} locale={locale} minor={minorAccount || Boolean(member.minor_account)} />

            <CurrentLicensesPanel
              memberId={member.id}
              licenses={member.current_licenses ?? []}
              title={licenseT("currentLicensesTitle")}
              subtitle={licenseT("currentLicensesSubtitle")}
              emptyLabel={licenseT("currentLicensesEmpty")}
              pendingHint={licenseT("currentLicensesPendingHint")}
              yearLabel={licenseT("yearLabel")}
              typeLabel={licenseT("licenseTypeLabel")}
              statusLabel={licenseT("statusLabel")}
              pendingLabel={licenseT("statusPending")}
              activeLabel={licenseT("statusActive")}
              expiredLabel={licenseT("statusExpired")}
              revokedLabel={licenseT("statusRevoked")}
              suspendedLabel={licenseT("statusSuspended")}
              cardPreviewTitle={licenseT("cardPreviewTitle")}
              cardPreviewFrontLabel={licenseT("cardPreviewFrontLabel")}
              cardPreviewBackLabel={licenseT("cardPreviewBackLabel")}
              cardPreviewUnavailable={licenseT("cardPreviewUnavailable")}
              photoWaitingLabel={member.review_state === "pending" ? t("pictureReviewPendingNote") : undefined}
              photoWaitingNote={member.review_state === "pending" ? t("cardPhotoWaiting") : undefined}
              photoWaitingInfoLabel={
                member.review_state === "pending"
                  ? commonT("aboutTitle", { title: t("pictureReviewPendingNote") })
                  : undefined
              }
            />

            <MemberHistoryTimeline
              licenseTitle={t("licenseHistoryTitle")}
              gradeTitle={t("gradeHistoryTitle")}
              emptyLabel={t("historyEmpty")}
              licenseYearLabel={t("historyLicenseYearColumn")}
              licenseTypeLabel={t("historyLicenseTypeColumn")}
              licenseStatusLabel={t("historyLicenseStatusColumn")}
              licenseStartLabel={t("historyLicenseStartColumn")}
              licenseExpiresLabel={t("historyLicenseExpiresColumn")}
              licenseIssuedLabel={t("historyLicenseIssuedColumn")}
              gradeDateLabel={t("historyGradeDateColumn")}
              gradeLabel={t("historyGradeColumn")}
              gradeIssuedByLabel={t("historyGradeIssuedByColumn")}
              previousPageLabel={commonT("paginationPrevious")}
              nextPageLabel={commonT("paginationNext")}
              pageLabel={(current, total) => commonT("paginationPage", { current, total })}
              licenseHistory={history?.license_history ?? []}
              gradeHistory={history?.grade_history ?? []}
            />

            <MemberCommitteePanel terms={history?.committee_history ?? []} />
          </div>
        )}
      </div>
    </MemberLayout>
  );
}
