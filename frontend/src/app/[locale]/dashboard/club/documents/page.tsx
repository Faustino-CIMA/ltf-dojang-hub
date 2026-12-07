"use client";

import { useTranslations } from "next-intl";

import { ClubAdminLayout } from "@/components/club-admin/club-admin-layout";
import { useClubSelection } from "@/components/club-selection-provider";
import { EnrolmentDocuments } from "@/components/clubmgmt/enrolment-documents";
import { LoadingCard } from "@/components/ui/loading-card";

export default function ClubDocumentsPage() {
  const t = useTranslations("ClubAdmin");
  const { selectedClubId, isLoading } = useClubSelection();

  return (
    <ClubAdminLayout title={t("documentsTitle")} subtitle={t("documentsSubtitle")}>
      {isLoading || selectedClubId == null ? (
        <LoadingCard title={t("documentsTitle")} description={t("documentsSubtitle")} />
      ) : (
        <EnrolmentDocuments key={selectedClubId} clubId={selectedClubId} />
      )}
    </ClubAdminLayout>
  );
}
