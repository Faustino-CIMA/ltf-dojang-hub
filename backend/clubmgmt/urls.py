from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views
from .medico_list_views import (
    MedicoListCancelView,
    MedicoListConfirmView,
    MedicoListPreviewView,
    MedicoListSubjectsView,
)
from .medico_reminder_views import MedicoReminderView
from .publication import (
    PublicationConsentColumnView,
    PublicationConsentCsvView,
    PublicationConsentPdfView,
    PublicationConsentView,
    PublicationConsentXlsxView,
)
from .billing_reminder_views import BillingReminderDetailView, BillingReminderListView
from .billing import (
    ClubBillingAssignFeeView,
    ClubBillingConfirmView,
    ClubBillingHouseholdView,
    ClubBillingMemberLicenseFeeView,
    ClubBillingPrintPackView,
    ClubBillingView,
    ClubLicenseFeePriceView,
    ClubLicenseFeeView,
    MembershipBillingDetailView,
    MembershipBillingListView,
)
from .subsidy_views import (
    ExtraordinarySubsidyDetailView,
    ExtraordinarySubsidyPdfView,
    ExtraordinarySubsidyView,
    SubsidyCoachView,
    SubsidyDiplomaView,
    SubsidyDossierView,
    SubsidyRibView,
    SubsidyTrainersListPdfView,
    SubsidyTrainingListPdfView,
    SubsidyYouthCsvView,
    SubsidyYouthIdView,
    SubsidyYouthXlsxView,
)
from .promotion_views import (
    BeltTestDetailView,
    BeltTestResultView,
    BeltTestView,
    PromotionRuleDetailView,
    PromotionRuleView,
)
from .clothing_views import ClubClothingDetailView, ClubClothingListView, ClubClothingReorderView
from .egear_views import EgearBrandsView
from .gear_views import MemberGearView
from .measurement_views import BodyMeasurementDetailView, BodyMeasurementListView
from .team_views import (
    ClubTeamDetailView,
    ClubTeamDuplicateView,
    ClubTeamHistoryView,
    ClubTeamGroupView,
    ClubTeamListView,
    ClubTeamMemberBulkView,
    ClubTeamMemberView,
    ClubTeamSheetView,
    ClubTeamWeighInView,
)
from .training_views import (
    TrainingAttendanceView,
    TrainingGenerateView,
    TrainingHolidayDetailView,
    TrainingHolidayView,
    CoachOutingDetailView,
    CoachOutingView,
    CoachPayRateDetailView,
    CoachPayRateView,
    TrainingPayView,
    TrainingSeriesDetailView,
    TrainingSeriesView,
    TrainingSessionDetailView,
    TrainingSessionView,
)
from .onboarding_views import (
    EnrolmentApproveView,
    EnrolmentListView,
    EnrolmentPdfDownloadView,
    EnrolmentWithdrawView,
    ClubOnboardingInviteView,
    ClubOnboardingLinkView,
    ClubOnboardingQrView,
    ClubOnboardingView,
    ClubRulesFileView,
    ClubRulesVersionView,
    PublicAdultJoinView,
    PublicChildJoinView,
    PublicJoinAddressView,
    PublicJoinCodeCheckView,
    PublicSignatureHandoffCreateView,
    PublicSignatureHandoffPhoneView,
    PublicSignatureHandoffPollView,
    PublicJoinCodeView,
    PublicJoinInviteConfirmView,
    PublicOnboardingRulesFileView,
    PublicOnboardingView,
)
from .shop_views import (
    ShopCataloguePdfView,
    ShopItemViewSet,
    ShopOverviewView,
    ShopSaleViewSet,
    ShopScanView,
    ShopSnapshotViewSet,
)

router = DefaultRouter()
router.register(r"records", views.MemberRecordViewSet, basename="clubmgmt-record")
router.register(r"people", views.PersonViewSet, basename="clubmgmt-person")
router.register(r"contacts", views.MemberContactViewSet, basename="clubmgmt-contact")
router.register(r"families", views.FamilyViewSet, basename="clubmgmt-family")
router.register(r"rebate-rules", views.FamilyRebateRuleViewSet, basename="clubmgmt-rebate")
router.register(r"membership-fees", views.MembershipFeeViewSet, basename="clubmgmt-fee")
router.register(r"committees", views.CommitteeViewSet, basename="clubmgmt-committee")
router.register(r"mandates", views.CommitteeMandateViewSet, basename="clubmgmt-mandate")
router.register(r"shop/items", ShopItemViewSet, basename="clubmgmt-shop-item")
router.register(r"shop/sales", ShopSaleViewSet, basename="clubmgmt-shop-sale")
router.register(r"shop/snapshots", ShopSnapshotViewSet, basename="clubmgmt-shop-snapshot")

urlpatterns = [
    path("medico-reminders/", MedicoReminderView.as_view(), name="clubmgmt-medico-reminders"),
    path("medico-list/subjects/", MedicoListSubjectsView.as_view(), name="clubmgmt-medico-list-subjects"),
    path("medico-list/preview/", MedicoListPreviewView.as_view(), name="clubmgmt-medico-list-preview"),
    path("medico-list/confirm/", MedicoListConfirmView.as_view(), name="clubmgmt-medico-list-confirm"),
    path("medico-list/cancel/", MedicoListCancelView.as_view(), name="clubmgmt-medico-list-cancel"),
    path("onboarding/public/<str:token>/", PublicOnboardingView.as_view(), name="clubmgmt-onboarding-public"),
    path(
        "onboarding/public/<str:token>/rules/",
        PublicOnboardingRulesFileView.as_view(),
        name="clubmgmt-onboarding-public-rules",
    ),
    path("onboarding/public/<str:token>/code/", PublicJoinCodeView.as_view(), name="clubmgmt-onboarding-code"),
    path(
        "onboarding/public/<str:token>/code/check/",
        PublicJoinCodeCheckView.as_view(),
        name="clubmgmt-onboarding-code-check",
    ),
    path(
        "onboarding/public/<str:token>/adult/",
        PublicAdultJoinView.as_view(),
        name="clubmgmt-onboarding-adult",
    ),
    path(
        "onboarding/public/<str:token>/child/",
        PublicChildJoinView.as_view(),
        name="clubmgmt-onboarding-child",
    ),
    path(
        "onboarding/public/<str:token>/address/",
        PublicJoinAddressView.as_view(),
        name="clubmgmt-onboarding-address",
    ),
    path(
        "onboarding/public/<str:token>/signature-handoff/",
        PublicSignatureHandoffCreateView.as_view(),
        name="clubmgmt-onboarding-signature-handoff",
    ),
    path(
        "onboarding/public/<str:token>/signature-handoff/<str:handoff_token>/",
        PublicSignatureHandoffPollView.as_view(),
        name="clubmgmt-onboarding-signature-handoff-poll",
    ),
    path(
        "onboarding/signature-handoff/<str:handoff_token>/",
        PublicSignatureHandoffPhoneView.as_view(),
        name="clubmgmt-onboarding-signature-handoff-phone",
    ),
    path("onboarding/", ClubOnboardingView.as_view(), name="clubmgmt-onboarding"),
    path(
        "onboarding/submissions/",
        EnrolmentListView.as_view(),
        name="clubmgmt-enrolment-list",
    ),
    path(
        "onboarding/submissions/<int:submission_id>/approve/",
        EnrolmentApproveView.as_view(),
        name="clubmgmt-enrolment-approve",
    ),
    path(
        "onboarding/submissions/<int:submission_id>/withdraw/",
        EnrolmentWithdrawView.as_view(),
        name="clubmgmt-enrolment-withdraw",
    ),
    path(
        "onboarding/submissions/<int:submission_id>/pdf/",
        EnrolmentPdfDownloadView.as_view(),
        name="clubmgmt-enrolment-pdf",
    ),
    path(
        "onboarding/public/<str:token>/invite/confirm/",
        PublicJoinInviteConfirmView.as_view(),
        name="clubmgmt-onboarding-invite-confirm",
    ),
    path("onboarding/link/", ClubOnboardingLinkView.as_view(), name="clubmgmt-onboarding-link"),
    path("onboarding/invites/", ClubOnboardingInviteView.as_view(), name="clubmgmt-onboarding-invites"),
    path("onboarding/qr/", ClubOnboardingQrView.as_view(), name="clubmgmt-onboarding-qr"),
    path("onboarding/rules/", ClubRulesVersionView.as_view(), name="clubmgmt-onboarding-rules"),
    path(
        "onboarding/rules/<int:version_id>/file/",
        ClubRulesFileView.as_view(),
        name="clubmgmt-onboarding-rules-file",
    ),
    path("addresses/", views.LuxembourgAddressView.as_view(), name="clubmgmt-addresses"),
    path("finance-access/", views.ClubFinanceAccessView.as_view(), name="clubmgmt-finance-access"),
    path("billing/", ClubBillingView.as_view(), name="clubmgmt-billing"),
    path("billing/household/", ClubBillingHouseholdView.as_view(), name="clubmgmt-billing-household"),
    path("billing/confirm/", ClubBillingConfirmView.as_view(), name="clubmgmt-billing-confirm"),
    path("billing/print-pack/", ClubBillingPrintPackView.as_view(), name="clubmgmt-billing-print-pack"),
    path("billing/assign-fee/", ClubBillingAssignFeeView.as_view(), name="clubmgmt-billing-assign-fee"),
    path("billing/reminders/", BillingReminderListView.as_view(), name="clubmgmt-billing-reminders"),
    path(
        "billing/reminders/<int:reminder_id>/",
        BillingReminderDetailView.as_view(),
        name="clubmgmt-billing-reminder",
    ),
    path(
        "billing/member-license-fee/",
        ClubBillingMemberLicenseFeeView.as_view(),
        name="clubmgmt-billing-member-license-fee",
    ),
    path("billings/", MembershipBillingListView.as_view(), name="clubmgmt-billings"),
    path("billings/<int:billing_id>/", MembershipBillingDetailView.as_view(), name="clubmgmt-billing-detail"),
    path("license-fee/", ClubLicenseFeeView.as_view(), name="clubmgmt-license-fee"),
    path("publication-consent/", PublicationConsentView.as_view(), name="clubmgmt-publication-consent"),
    path("publication-consent/column/", PublicationConsentColumnView.as_view(), name="clubmgmt-publication-consent-column"),
    path("publication-consent/export.csv", PublicationConsentCsvView.as_view(), name="clubmgmt-publication-consent-csv"),
    path("publication-consent/export.xlsx", PublicationConsentXlsxView.as_view(), name="clubmgmt-publication-consent-xlsx"),
    path("publication-consent/export.pdf", PublicationConsentPdfView.as_view(), name="clubmgmt-publication-consent-pdf"),
    path("license-fee/add-price/", ClubLicenseFeePriceView.as_view(), name="clubmgmt-license-fee-price"),
    path("shop/overview/", ShopOverviewView.as_view(), name="clubmgmt-shop-overview"),
    path("shop/scan/", ShopScanView.as_view(), name="clubmgmt-shop-scan"),
    path("shop/catalogue.pdf", ShopCataloguePdfView.as_view(), name="clubmgmt-shop-catalogue"),
    path("subsidies/", SubsidyDossierView.as_view(), name="clubmgmt-subsidies"),
    path("subsidies/rib/", SubsidyRibView.as_view(), name="clubmgmt-subsidy-rib"),
    path("subsidies/coaches/", SubsidyCoachView.as_view(), name="clubmgmt-subsidy-coaches"),
    path("subsidies/coaches/<int:user_id>/diploma/", SubsidyDiplomaView.as_view(), name="clubmgmt-subsidy-diploma"),
    path("subsidies/youth-id/", SubsidyYouthIdView.as_view(), name="clubmgmt-subsidy-youth"),
    path("subsidies/youth.csv", SubsidyYouthCsvView.as_view(), name="clubmgmt-subsidy-youth-csv"),
    path("subsidies/youth.xlsx", SubsidyYouthXlsxView.as_view(), name="clubmgmt-subsidy-youth-xlsx"),
    path("subsidies/trainers.pdf", SubsidyTrainersListPdfView.as_view(), name="clubmgmt-subsidy-trainers-pdf"),
    path("subsidies/trainings.pdf", SubsidyTrainingListPdfView.as_view(), name="clubmgmt-subsidy-trainings-pdf"),
    path("subsidies/cases/", ExtraordinarySubsidyView.as_view(), name="clubmgmt-subsidy-cases"),
    path("subsidies/cases/<int:case_id>/", ExtraordinarySubsidyDetailView.as_view(), name="clubmgmt-subsidy-case"),
    path("subsidies/cases/<int:case_id>/form.pdf", ExtraordinarySubsidyPdfView.as_view(), name="clubmgmt-subsidy-pdf"),
    path("teams/", ClubTeamListView.as_view(), name="clubmgmt-teams"),
    path("teams/<int:team_id>/", ClubTeamDetailView.as_view(), name="clubmgmt-team"),
    path("teams/<int:team_id>/duplicate/", ClubTeamDuplicateView.as_view(), name="clubmgmt-team-duplicate"),
    path("teams/<int:team_id>/history/", ClubTeamHistoryView.as_view(), name="clubmgmt-team-history"),
    path("teams/<int:team_id>/members/", ClubTeamMemberView.as_view(), name="clubmgmt-team-members"),
    path("teams/<int:team_id>/members/bulk/", ClubTeamMemberBulkView.as_view(), name="clubmgmt-team-members-bulk"),
    path("teams/<int:team_id>/weigh-in/", ClubTeamWeighInView.as_view(), name="clubmgmt-team-weigh-in"),
    path("teams/<int:team_id>/groups/", ClubTeamGroupView.as_view(), name="clubmgmt-team-groups"),
    path("teams/<int:team_id>/groups/<int:group_id>/", ClubTeamGroupView.as_view(), name="clubmgmt-team-group"),
    path("teams/<int:team_id>/sheet.<str:export_format>", ClubTeamSheetView.as_view(), name="clubmgmt-team-sheet"),
    path(
        "teams/<int:team_id>/members/<int:member_id>/",
        ClubTeamMemberView.as_view(),
        name="clubmgmt-team-member",
    ),
    path("gear/", MemberGearView.as_view(), name="clubmgmt-gear"),
    path("egear-brands/", EgearBrandsView.as_view(), name="clubmgmt-egear-brands"),
    path("clothing/", ClubClothingListView.as_view(), name="clubmgmt-clothing"),
    path("clothing/reorder/", ClubClothingReorderView.as_view(), name="clubmgmt-clothing-reorder"),
    path("clothing/<int:item_id>/", ClubClothingDetailView.as_view(), name="clubmgmt-clothing-detail"),
    path("measurements/", BodyMeasurementListView.as_view(), name="clubmgmt-measurements"),
    path("measurements/<int:measurement_id>/", BodyMeasurementDetailView.as_view(), name="clubmgmt-measurement"),
    path("training/series/", TrainingSeriesView.as_view(), name="clubmgmt-training-series"),
    path("training/series/<int:series_id>/", TrainingSeriesDetailView.as_view(), name="clubmgmt-training-series-detail"),
    path("training/series/<int:series_id>/generate/", TrainingGenerateView.as_view(), name="clubmgmt-training-generate"),
    path("training/sessions/", TrainingSessionView.as_view(), name="clubmgmt-training-sessions"),
    path("training/sessions/<int:session_id>/", TrainingSessionDetailView.as_view(), name="clubmgmt-training-session"),
    path("training/sessions/<int:session_id>/attendance/", TrainingAttendanceView.as_view(), name="clubmgmt-training-attendance"),
    path("training/holidays/", TrainingHolidayView.as_view(), name="clubmgmt-training-holidays"),
    path("training/holidays/<int:holiday_id>/", TrainingHolidayDetailView.as_view(), name="clubmgmt-training-holiday"),
    path("training/coach-hours/", TrainingPayView.as_view(), name="clubmgmt-training-hours"),
    path("training/coach-pay-rates/", CoachPayRateView.as_view(), name="clubmgmt-training-pay-rates"),
    path(
        "training/coach-pay-rates/<int:user_id>/",
        CoachPayRateDetailView.as_view(),
        name="clubmgmt-training-pay-rate",
    ),
    path("training/coach-outings/", CoachOutingView.as_view(), name="clubmgmt-training-outings"),
    path(
        "training/coach-outings/<int:outing_id>/",
        CoachOutingDetailView.as_view(),
        name="clubmgmt-training-outing",
    ),
    path("training/promotion/rules/", PromotionRuleView.as_view(), name="clubmgmt-promotion-rules"),
    path("training/promotion/rules/<int:rule_id>/", PromotionRuleDetailView.as_view(), name="clubmgmt-promotion-rule"),
    path("training/promotion/tests/", BeltTestView.as_view(), name="clubmgmt-belt-tests"),
    path("training/promotion/tests/<int:test_id>/", BeltTestDetailView.as_view(), name="clubmgmt-belt-test"),
    path("training/promotion/tests/<int:test_id>/result/", BeltTestResultView.as_view(), name="clubmgmt-belt-test-result"),
    path("", include(router.urls)),
]
