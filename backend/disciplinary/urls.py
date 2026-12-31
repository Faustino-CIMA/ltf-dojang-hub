from django.urls import path

from .views import (
    CaseDetailView,
    CaseDocumentFileView,
    CaseListView,
    DisciplinarySettingsView,
    RegulationCurrentView,
    RegulationFileView,
    RegulationVersionListView,
)

urlpatterns = [
    path("settings/", DisciplinarySettingsView.as_view(), name="disciplinary-settings"),
    path("regulation-versions/", RegulationVersionListView.as_view(), name="disciplinary-regulation-upload"),
    path(
        "regulation-versions/<int:version_id>/current/",
        RegulationCurrentView.as_view(),
        name="disciplinary-regulation-current",
    ),
    path(
        "regulation-versions/<int:version_id>/file/",
        RegulationFileView.as_view(),
        name="disciplinary-regulation-file",
    ),
    path("cases/", CaseListView.as_view(), name="disciplinary-cases"),
    path("cases/<int:case_id>/", CaseDetailView.as_view(), name="disciplinary-case-detail"),
    path(
        "cases/<int:case_id>/documents/<int:document_id>/file/",
        CaseDocumentFileView.as_view(),
        name="disciplinary-case-document-file",
    ),
]
