from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from django.views.generic.base import RedirectView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from accounts.mfa_views import (
    EmailMfaView,
    MfaConfirmView,
    MfaStatusView,
    RecoveryCodeView,
    TotpEnrolView,
    WebAuthnLoginView,
    WebAuthnRegisterView,
)
from accounts.email_view import EmailWebView
from accounts.views import (
    AccountSetupView,
    ConsentView,
    DataDeleteView,
    DataExportView,
    DeskSelectView,
    LoginView,
    LogoutView,
    MeView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    ResendStatusView,
    ResendVerificationView,
    VerifyEmailView,
)
from config.help_manual import HelpManualView
from licenses.module_monitor import (
    ModuleMonitorCancelView,
    ModuleMonitorGrantView,
    ModuleMonitorMarkPaidView,
    ModuleMonitorView,
)
from licenses.module_renewals import ModuleRenewalLinkView
from ops.views import PublicI18nView
from removal.views import ServerCutoutView
from config.views import root_entry
from imports.views import (
    ClubImportConfirmView,
    ClubImportPreviewView,
    MemberImportConfirmView,
    MemberImportPreviewView,
)
from members.club_data_import_views import (
    ClubDataImportBatchView,
    ClubDataImportCheckView,
    ClubDataImportDescribeView,
    ClubDataImportCommitView,
    ClubDataImportDryRunView,
    ClubDataImportMappingView,
    ClubDataImportResultView,
    ClubDataImportTemplateView,
    ClubDataImportUndoView,
    ClubDataImportUploadView,
)
from members.club_data_views import (
    ClubDataExportFileView,
    ClubDataExportJobView,
    ClubDataExportView,
    MemberOwnDataView,
)
from members.parked_views import (
    ParkedMemberBulkAssignView,
    ParkedMemberBulkDeleteView,
    ParkedMemberDeleteView,
    ParkedMemberListView,
    ParkedMemberResolveView,
)
from clubs.access_links import ClubAdminAccessLinkView, ClubAdminAccessLinksCsvView
from clubs.public_stats import PublicStatsView
from disciplinary.verify import PublicLicenseVerifyView
from setup.views import (
    SetupAdminLinkView,
    SetupAdminLinksCsvView,
    SetupAdminsConfirmView,
    SetupAdminsListView,
    SetupAdminsPreviewView,
    SetupClubsConfirmView,
    SetupClubsPreviewView,
    SetupFinishView,
    SetupMembersConfirmView,
    SetupMembersPreviewView,
    SetupStartView,
    SetupStatusView,
)
from clubs.venue_views import (
    LuxembourgAddressLookupView,
    TrainingVenueDetailView,
    TrainingVenueListCreateView,
)
from clubs.payment_reception_views import (
    ClubPaymentReceptionDetailView,
    ClubPaymentReceptionListView,
    ClubPaymentReceptionReorderView,
    FederationPaymentReceptionDetailView,
    FederationPaymentReceptionListView,
    FederationPaymentReceptionReorderView,
)
from clubs.views import (
    ClubViewSet,
    FederationProfileLogoContentView,
    FederationProfileLogoDetailView,
    FederationProfileLogoListView,
    FederationProfileView,
    LicensePhotoBackgroundView,
)
from licenses.bank_recon import (
    ClubBankStatementViewSet,
    ClubFinanceBudgetView,
    FederationBankStatementViewSet,
    FederationFinanceBudgetView,
)
from licenses.club_books import (
    ClubExpenseCategoryViewSet,
    ClubExpenseViewSet,
    ClubFinanceReportExportView,
    ClubFinanceReportView,
    ClubFinanceYearOpeningView,
    ClubIncomeCategoryViewSet,
    ClubIncomeViewSet,
    ClubStatementView,
)
from licenses.bundle_catalog import ModuleBundleViewSet, ModuleSubscriptionSettingsView
from licenses.module_overrides import ModulePurchaseAdminViewSet, ModulePurchaseOverrideViewSet
from licenses.views import (
    ClubInvoiceViewSet,
    ClubPaymentViewSet,
    ClubOrderViewSet,
    FinanceAuditLogViewSet,
    InvoiceViewSet,
    ExpenseCategoryViewSet,
    ExpenseViewSet,
    IncomeCategoryViewSet,
    IncomeViewSet,
    FinanceReportExportView,
    FinanceReportView,
    FinanceYearOpeningView,
    CreditNotePdfView,
    InvoicePdfView,
    MyInvoicesView,
    ClubFeeBillingScheduleViewSet,
    ClubFeeBillingPreviewView,
    ClubFeeBillingView,
    ClubFeePriceViewSet,
    ClubFeeTypeViewSet,
    LicensePriceViewSet,
    LicenseTypeViewSet,
    LicenseViewSet,
    LtfAdminOverviewView,
    LtfFinanceOverviewView,
    OrderViewSet,
    PaymentViewSet,
    StripeConfirmCheckoutView,
    StripeWebhookView,
)
from licenses.cancellation_views import LicenseCancellationViewSet
from licenses.credit_note_views import ClubCreditNoteViewSet, FinanceCreditNoteViewSet
from licenses.card_views import (
    CardFormatPresetViewSet,
    CardFontAssetViewSet,
    CardImageAssetViewSet,
    CardDesignerClubsLookupView,
    CardDesignerLicensesLookupView,
    CardDesignerMembersLookupView,
    CardTemplateViewSet,
    CardTemplateVersionViewSet,
    MergeFieldRegistryView,
    PaperProfileViewSet,
    PrinterProfileViewSet,
    PrintJobViewSet,
)
from members.transfer_views import MemberTransferViewSet
from events.views import EventViewSet
from members.user_account_views import MemberUserAccountsView
from members.verification_views import VerificationChallengeView
from members.views import AdminNoticeListView, MemberViewSet, RewriteLtfLicensePrefixView
from nationalteam.views import (
    AthleteNationalTeamBadgeView,
    AthleteNationalTeamView,
    AthleteStatusViewSet,
    CadreLevelViewSet,
    NationalTeamSettingsView,
    SeasonViewSet,
    SelectionViewSet,
    SquadViewSet,
    StaffViewSet,
)

router = DefaultRouter()
router.register(r"clubs", ClubViewSet, basename="club")
router.register(r"events", EventViewSet, basename="event")
router.register(r"members", MemberViewSet, basename="member")
router.register(r"member-transfers", MemberTransferViewSet, basename="member-transfer")
router.register(r"licenses", LicenseViewSet, basename="license")
router.register(r"license-cancellations", LicenseCancellationViewSet, basename="license-cancellation")
router.register(r"credit-notes", FinanceCreditNoteViewSet, basename="credit-note")
router.register(r"club-credit-notes", ClubCreditNoteViewSet, basename="club-credit-note")
router.register(r"license-types", LicenseTypeViewSet, basename="license-type")
router.register(r"license-prices", LicensePriceViewSet, basename="license-price")
router.register(r"club-fee-types", ClubFeeTypeViewSet, basename="club-fee-type")
router.register(r"module-bundles", ModuleBundleViewSet, basename="module-bundle")
router.register(r"module-purchases", ModulePurchaseAdminViewSet, basename="module-purchase-admin")
router.register(r"module-purchase-overrides", ModulePurchaseOverrideViewSet, basename="module-purchase-override")
router.register(r"club-fee-prices", ClubFeePriceViewSet, basename="club-fee-price")
router.register(
    r"club-fee-billing-schedules",
    ClubFeeBillingScheduleViewSet,
    basename="club-fee-billing-schedule",
)
router.register(r"orders", OrderViewSet, basename="order")
router.register(r"invoices", InvoiceViewSet, basename="invoice")
router.register(r"payments", PaymentViewSet, basename="payment")
router.register(r"club-orders", ClubOrderViewSet, basename="club-order")
router.register(r"club-invoices", ClubInvoiceViewSet, basename="club-invoice")
router.register(r"club-payments", ClubPaymentViewSet, basename="club-payment")
router.register(r"club-expenses", ClubExpenseViewSet, basename="club-expense")
router.register(r"club-incomes", ClubIncomeViewSet, basename="club-income")
router.register(r"club-expense-categories", ClubExpenseCategoryViewSet, basename="club-expense-category")
router.register(r"club-income-categories", ClubIncomeCategoryViewSet, basename="club-income-category")
router.register(r"club-bank-statements", ClubBankStatementViewSet, basename="club-bank-statement")
router.register(r"bank-statements", FederationBankStatementViewSet, basename="bank-statement")
router.register(r"finance-audit-logs", FinanceAuditLogViewSet, basename="finance-audit-log")
router.register(r"expense-categories", ExpenseCategoryViewSet, basename="expense-category")
router.register(r"expenses", ExpenseViewSet, basename="expense")
router.register(r"income-categories", IncomeCategoryViewSet, basename="income-category")
router.register(r"incomes", IncomeViewSet, basename="income")
router.register(r"card-formats", CardFormatPresetViewSet, basename="card-format")
router.register(r"card-font-assets", CardFontAssetViewSet, basename="card-font-asset")
router.register(r"card-image-assets", CardImageAssetViewSet, basename="card-image-asset")
router.register(r"paper-profiles", PaperProfileViewSet, basename="paper-profile")
router.register(r"printer-profiles", PrinterProfileViewSet, basename="printer-profile")
router.register(r"card-templates", CardTemplateViewSet, basename="card-template")
router.register(
    r"card-template-versions",
    CardTemplateVersionViewSet,
    basename="card-template-version",
)
router.register(r"print-jobs", PrintJobViewSet, basename="print-job")
router.register(r"national-team/seasons", SeasonViewSet, basename="national-team-season")
router.register(r"national-team/squads", SquadViewSet, basename="national-team-squad")
router.register(r"national-team/levels", CadreLevelViewSet, basename="national-team-level")
router.register(r"national-team/selections", SelectionViewSet, basename="national-team-selection")
router.register(r"national-team/statuses", AthleteStatusViewSet, basename="national-team-status")
router.register(r"national-team/staff", StaffViewSet, basename="national-team-staff")

def health_check(request):
    return JsonResponse({"status": "ok"})


schema_view = (
    SpectacularAPIView.as_view(throttle_classes=[])
    if settings.DEBUG
    else SpectacularAPIView.as_view()
)

handler404 = "config.views.not_found"

urlpatterns = [
    path("", root_entry, name="root"),
    path("favicon.ico", RedirectView.as_view(url="/static/favicon.ico", permanent=True)),
    path("admin/", admin.site.urls),
    path("accounts/", include("allauth.urls")),
    path("_allauth/", include("allauth.headless.urls")),
    path("api/auth/login/", LoginView.as_view(), name="login"),
    path("api/auth/mfa/", MfaStatusView.as_view(), name="mfa-status"),
    path("api/auth/mfa/confirm/", MfaConfirmView.as_view(), name="mfa-confirm"),
    path("api/auth/mfa/totp/", TotpEnrolView.as_view(), name="mfa-totp"),
    path("api/auth/mfa/recovery/", RecoveryCodeView.as_view(), name="mfa-recovery"),
    path("api/auth/mfa/webauthn/", WebAuthnRegisterView.as_view(), name="mfa-webauthn"),
    path("api/auth/mfa/webauthn/login/", WebAuthnLoginView.as_view(), name="mfa-webauthn-login"),
    path("api/auth/mfa/email/", EmailMfaView.as_view(), name="mfa-email"),
    path("api/auth/logout/", LogoutView.as_view(), name="logout"),
    path("api/auth/me/", MeView.as_view(), name="me"),
    path("api/auth/desk/", DeskSelectView.as_view(), name="desk-select"),
    path("api/auth/consent/", ConsentView.as_view(), name="consent"),
    path("api/auth/data-export/", DataExportView.as_view(), name="data-export"),
    path("api/auth/data-delete/", DataDeleteView.as_view(), name="data-delete"),
    path(
        "api/auth/resend-verification/",
        ResendVerificationView.as_view(),
        name="resend-verification",
    ),
    path("api/auth/verify-email/", VerifyEmailView.as_view(), name="verify-email"),
    path("api/auth/resend-status/", ResendStatusView.as_view(), name="resend-status"),
    path("api/module-renewals/", ModuleRenewalLinkView.as_view(), name="module-renewals"),
    path("api/auth/account-setup/", AccountSetupView.as_view(), name="account-setup"),
    path("api/auth/password-reset/", PasswordResetRequestView.as_view(), name="password-reset"),
    path(
        "api/auth/password-reset/confirm/",
        PasswordResetConfirmView.as_view(),
        name="password-reset-confirm",
    ),
    path("api/mail/<str:token>/", EmailWebView.as_view(), name="email-web-view"),
    path("api/addresses/lu/", LuxembourgAddressLookupView.as_view(), name="lu-address-lookup"),
    path("api/setup/status/", SetupStatusView.as_view(), name="setup-status"),
    path("api/setup/start/", SetupStartView.as_view(), name="setup-start"),
    path("api/setup/clubs/preview/", SetupClubsPreviewView.as_view(), name="setup-clubs-preview"),
    path("api/setup/clubs/confirm/", SetupClubsConfirmView.as_view(), name="setup-clubs-confirm"),
    path("api/setup/members/preview/", SetupMembersPreviewView.as_view(), name="setup-members-preview"),
    path("api/setup/members/confirm/", SetupMembersConfirmView.as_view(), name="setup-members-confirm"),
    path("api/setup/admins/preview/", SetupAdminsPreviewView.as_view(), name="setup-admins-preview"),
    path("api/setup/admins/confirm/", SetupAdminsConfirmView.as_view(), name="setup-admins-confirm"),
    path("api/setup/admins/setup-links.csv", SetupAdminLinksCsvView.as_view(), name="setup-admin-links-csv"),
    path("api/setup/admins/<int:user_id>/setup-link/", SetupAdminLinkView.as_view(), name="setup-admin-link"),
    path("api/setup/admins/", SetupAdminsListView.as_view(), name="setup-admins"),
    path("api/setup/finish/", SetupFinishView.as_view(), name="setup-finish"),
    path(
        "api/clubs/<int:club_id>/training-venues/",
        TrainingVenueListCreateView.as_view(),
        name="club-training-venues",
    ),
    path(
        "api/clubs/<int:club_id>/training-venues/<int:venue_id>/",
        TrainingVenueDetailView.as_view(),
        name="club-training-venue-detail",
    ),
    path("api/imports/clubs/preview/", ClubImportPreviewView.as_view(), name="import-clubs-preview"),
    path("api/imports/clubs/confirm/", ClubImportConfirmView.as_view(), name="import-clubs-confirm"),
    path("api/imports/members/preview/", MemberImportPreviewView.as_view(), name="import-members-preview"),
    path("api/imports/members/confirm/", MemberImportConfirmView.as_view(), name="import-members-confirm"),
    path("api/parked-members/", ParkedMemberListView.as_view(), name="parked-members"),
    path("api/parked-members/bulk-assign/", ParkedMemberBulkAssignView.as_view(), name="parked-members-bulk-assign"),
    path("api/parked-members/bulk-delete/", ParkedMemberBulkDeleteView.as_view(), name="parked-members-bulk-delete"),
    path("api/parked-members/<int:pk>/", ParkedMemberDeleteView.as_view(), name="parked-member-delete"),
    path("api/parked-members/<int:pk>/resolve/", ParkedMemberResolveView.as_view(), name="parked-member-resolve"),
    path("api/federation-profile/", FederationProfileView.as_view(), name="federation-profile"),
    path(
        "api/federation-profile/payment-receptions/",
        FederationPaymentReceptionListView.as_view(),
        name="federation-payment-receptions",
    ),
    path(
        "api/federation-profile/payment-receptions/reorder/",
        FederationPaymentReceptionReorderView.as_view(),
        name="federation-payment-receptions-reorder",
    ),
    path(
        "api/federation-profile/payment-receptions/<int:method_id>/",
        FederationPaymentReceptionDetailView.as_view(),
        name="federation-payment-reception-detail",
    ),
    path(
        "api/clubs/<int:club_id>/payment-receptions/",
        ClubPaymentReceptionListView.as_view(),
        name="club-payment-receptions",
    ),
    path(
        "api/clubs/<int:club_id>/payment-receptions/reorder/",
        ClubPaymentReceptionReorderView.as_view(),
        name="club-payment-receptions-reorder",
    ),
    path(
        "api/clubs/<int:club_id>/payment-receptions/<int:method_id>/",
        ClubPaymentReceptionDetailView.as_view(),
        name="club-payment-reception-detail",
    ),
    path(
        "api/federation-profile/license-photo-background/",
        LicensePhotoBackgroundView.as_view(),
        name="license-photo-background",
    ),
    path("api/club-fee-billings/", ClubFeeBillingView.as_view(), name="club-fee-billings"),
    path("api/module-monitor/", ModuleMonitorView.as_view(), name="module-monitor"),
    path("api/module-monitor/mark-paid/", ModuleMonitorMarkPaidView.as_view(), name="module-monitor-mark-paid"),
    path("api/module-monitor/grant/", ModuleMonitorGrantView.as_view(), name="module-monitor-grant"),
    path("api/module-monitor/cancel/", ModuleMonitorCancelView.as_view(), name="module-monitor-cancel"),
    path(
        "api/club-fee-billings/preview/",
        ClubFeeBillingPreviewView.as_view(),
        name="club-fee-billings-preview",
    ),
    path(
        "api/module-subscription-settings/",
        ModuleSubscriptionSettingsView.as_view(),
        name="module-subscription-settings",
    ),
    path(
        "api/federation-profile/logos/",
        FederationProfileLogoListView.as_view(),
        name="federation-profile-logos",
    ),
    path(
        "api/federation-profile/logos/<int:logo_id>/",
        FederationProfileLogoDetailView.as_view(),
        name="federation-profile-logo-detail",
    ),
    path(
        "api/federation-profile/logos/<int:logo_id>/content/",
        FederationProfileLogoContentView.as_view(),
        name="federation-profile-logo-content",
    ),
    path("api/notices/", AdminNoticeListView.as_view(), name="admin-notices"),
    path("api/photos/cutout/", ServerCutoutView.as_view(), name="photo-cutout"),
    path("api/health/", health_check, name="health-check"),
    path("api/public/stats/", PublicStatsView.as_view(), name="public-stats"),
    path(
        "api/public/verify-license/<int:license_id>/",
        PublicLicenseVerifyView.as_view(),
        name="public-verify-license",
    ),
    path("api/i18n/<str:locale>/", PublicI18nView.as_view(), name="public-i18n"),
    path("api/ops/", include("ops.urls")),
    path("api/modules/", include("modules.urls")),
    path("api/club-management/", include("clubmgmt.urls")),
    path("api/disciplinary/", include("disciplinary.urls")),
    path(
        "api/members/ltf-license-prefix-rewrite/",
        RewriteLtfLicensePrefixView.as_view(),
        name="member-ltf-license-prefix-rewrite",
    ),
    path("api/dashboard/overview/ltf-admin/", LtfAdminOverviewView.as_view(), name="overview-ltf-admin"),
    path(
        "api/dashboard/overview/ltf-finance/",
        LtfFinanceOverviewView.as_view(),
        name="overview-ltf-finance",
    ),
    path("api/stripe/webhook/", StripeWebhookView.as_view(), name="stripe-webhook"),
    path(
        "api/stripe/confirm-checkout/",
        StripeConfirmCheckoutView.as_view(),
        name="stripe-confirm-checkout",
    ),
    path("api/invoices/<int:invoice_id>/pdf/", InvoicePdfView.as_view(), name="invoice-pdf"),
    path("api/my-invoices/", MyInvoicesView.as_view(), name="my-invoices"),
    path(
        "api/invoices/<int:invoice_id>/credit-notes/<int:note_id>/pdf/",
        CreditNotePdfView.as_view(),
        name="credit-note-pdf",
    ),
    path("api/finance-reports/", FinanceReportView.as_view(), name="finance-report"),
    path("api/finance-reports/export/", FinanceReportExportView.as_view(), name="finance-report-export"),
    path("api/finance-year-openings/", FinanceYearOpeningView.as_view(), name="finance-year-opening"),
    path("api/club-finance-reports/", ClubFinanceReportView.as_view(), name="club-finance-report"),
    path(
        "api/club-finance-reports/export/",
        ClubFinanceReportExportView.as_view(),
        name="club-finance-report-export",
    ),
    path(
        "api/club-finance-year-openings/",
        ClubFinanceYearOpeningView.as_view(),
        name="club-finance-year-opening",
    ),
    path("api/club-statements/", ClubStatementView.as_view(), name="club-statement"),
    path("api/club-finance-budgets/", ClubFinanceBudgetView.as_view(), name="club-finance-budget"),
    path("api/finance-budgets/", FederationFinanceBudgetView.as_view(), name="finance-budget"),
    path("api/merge-fields/", MergeFieldRegistryView.as_view(), name="merge-fields"),
    path(
        "api/card-designer/lookups/members/",
        CardDesignerMembersLookupView.as_view(),
        name="card-designer-lookups-members",
    ),
    path(
        "api/card-designer/lookups/licenses/",
        CardDesignerLicensesLookupView.as_view(),
        name="card-designer-lookups-licenses",
    ),
    path(
        "api/card-designer/lookups/clubs/",
        CardDesignerClubsLookupView.as_view(),
        name="card-designer-lookups-clubs",
    ),
    path("api/national-team/settings/", NationalTeamSettingsView.as_view(), name="national-team-settings"),
    path(
        "api/national-team/athletes/<int:member_id>/badge/",
        AthleteNationalTeamBadgeView.as_view(),
        name="national-team-athlete-badge",
    ),
    path(
        "api/national-team/athletes/<int:member_id>/",
        AthleteNationalTeamView.as_view(),
        name="national-team-athlete",
    ),
    path("api/clubs/admins/<int:user_id>/access-link/", ClubAdminAccessLinkView.as_view(), name="club-admin-access-link"),
    path("api/clubs/admins/access-links/", ClubAdminAccessLinksCsvView.as_view(), name="club-admin-access-links-csv"),
    path("api/members/user-accounts/", MemberUserAccountsView.as_view(), name="member-user-accounts"),
    path("api/club-data/export/", ClubDataExportView.as_view(), name="club-data-export"),
    path("api/members/<int:member_id>/my-data/", MemberOwnDataView.as_view(), name="member-own-data"),
    path("api/club-data/import/template/", ClubDataImportTemplateView.as_view(), name="club-data-import-template"),
    path("api/club-data/import/", ClubDataImportUploadView.as_view(), name="club-data-import"),
    path(
        "api/club-data/import/<int:upload_id>/describe/",
        ClubDataImportDescribeView.as_view(),
        name="club-data-import-describe",
    ),
    path(
        "api/club-data/import/<int:upload_id>/check/",
        ClubDataImportCheckView.as_view(),
        name="club-data-import-check",
    ),
    path(
        "api/club-data/import/<int:upload_id>/dry-run/",
        ClubDataImportDryRunView.as_view(),
        name="club-data-import-dry-run",
    ),
    path("api/club-data/import/mappings/", ClubDataImportMappingView.as_view(), name="club-data-import-mappings"),
    path(
        "api/club-data/import/<int:upload_id>/commit/",
        ClubDataImportCommitView.as_view(),
        name="club-data-import-commit",
    ),
    path(
        "api/club-data/import/batches/<int:batch_id>/",
        ClubDataImportBatchView.as_view(),
        name="club-data-import-batch",
    ),
    path(
        "api/club-data/import/batches/<int:batch_id>/result/",
        ClubDataImportResultView.as_view(),
        name="club-data-import-result",
    ),
    path(
        "api/club-data/import/batches/<int:batch_id>/undo/",
        ClubDataImportUndoView.as_view(),
        name="club-data-import-undo",
    ),
    path("api/club-data/export/jobs/<int:job_id>/", ClubDataExportJobView.as_view(), name="club-data-export-job"),
    path(
        "api/club-data/export/jobs/<int:job_id>/file/",
        ClubDataExportFileView.as_view(),
        name="club-data-export-file",
    ),
    path(
        "api/verification-challenges/<str:token>/",
        VerificationChallengeView.as_view(),
        name="verification-challenge",
    ),
    path("api/help/manual/", HelpManualView.as_view(), name="help-manual"),
    path("api/", include(router.urls)),
    path("api/schema/", schema_view, name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

