from __future__ import annotations

from datetime import date
from pathlib import Path

from django.db import transaction
from django.http import HttpResponse
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from licenses.fields import MissingFernetKey

from .access import case_or_none, may_read_case_documents, operates_disciplinary_desk, visible_cases
from .models import DisciplinaryRegulationVersion, DisciplinarySettings
from .serializers import (
    CaseDetailSerializer,
    CaseListSerializer,
    DisciplinarySettingsSerializer,
    RegulationVersionSerializer,
)

FILE_LIMIT = 8 * 1024 * 1024


def _require_operator(request) -> None:
    if not operates_disciplinary_desk(request.user):
        raise PermissionDenied(detail="disciplinary_desk_required")


def _pdf_bytes(upload) -> bytes:
    suffix = Path(upload.name).suffix.lower()
    if suffix != ".pdf":
        raise ValidationError({"file": "Upload a PDF."})
    if upload.size > FILE_LIMIT:
        raise ValidationError({"file": "The file is too large."})
    data = upload.read()
    if not data.startswith(b"%PDF"):
        raise ValidationError({"file": "Upload a PDF."})
    return data


class DisciplinarySettingsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        _require_operator(request)
        row = DisciplinarySettings.load()
        payload = DisciplinarySettingsSerializer(row).data
        payload["regulations"] = RegulationVersionSerializer(
            DisciplinaryRegulationVersion.objects.all(),
            many=True,
        ).data
        return Response(payload)

    def patch(self, request):
        _require_operator(request)
        row = DisciplinarySettings.load()
        serializer = DisciplinarySettingsSerializer(row, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return self.get(request)


class RegulationVersionListView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        _require_operator(request)
        raw_date = str(request.data.get("effective_on") or "").strip()
        try:
            effective_on = date.fromisoformat(raw_date)
        except ValueError as exc:
            raise ValidationError({"effective_on": "Enter the date this version is in force."}) from exc
        upload = request.FILES.get("file")
        if upload is None:
            raise ValidationError({"file": "Upload a PDF."})
        data = _pdf_bytes(upload)
        try:
            with transaction.atomic():
                DisciplinaryRegulationVersion.objects.filter(is_current=True).update(is_current=False)
                last = DisciplinaryRegulationVersion.objects.order_by("-version").first()
                version = DisciplinaryRegulationVersion(
                    version=(last.version if last else 0) + 1,
                    effective_on=effective_on,
                    is_current=True,
                    created_by=request.user,
                )
                version.store_pdf(data, Path(upload.name).name)
                version.save()
                settings_row = DisciplinarySettings.load()
                settings_row.current_regulation = version
                settings_row.save(update_fields=["current_regulation"])
        except MissingFernetKey as exc:
            raise ValidationError({"file": "Encryption key is not configured."}) from exc
        return Response(RegulationVersionSerializer(version).data, status=201)


class RegulationCurrentView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, version_id: int):
        _require_operator(request)
        version = DisciplinaryRegulationVersion.objects.filter(pk=version_id).first()
        if version is None:
            raise NotFound()
        with transaction.atomic():
            DisciplinaryRegulationVersion.objects.filter(is_current=True).exclude(pk=version.pk).update(
                is_current=False
            )
            version.is_current = True
            version.save(update_fields=["is_current"])
            settings_row = DisciplinarySettings.load()
            settings_row.current_regulation = version
            settings_row.save(update_fields=["current_regulation"])
        return Response(RegulationVersionSerializer(version).data)


class RegulationFileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, version_id: int):
        _require_operator(request)
        version = DisciplinaryRegulationVersion.objects.filter(pk=version_id).first()
        if version is None or not version.file:
            raise NotFound()
        data = version.read_pdf()
        response = HttpResponse(data, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="regulation-v{version.version}.pdf"'
        return response


class CaseListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        rows = visible_cases(request)
        return Response(CaseListSerializer(rows, many=True).data)


class CaseDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, case_id: int):
        case = case_or_none(request, case_id)
        if case is None:
            raise NotFound()
        return Response(CaseDetailSerializer(case).data)


class CaseDocumentFileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, case_id: int, document_id: int):
        case = case_or_none(request, case_id)
        if case is None or not may_read_case_documents(request, case):
            raise NotFound()
        document = case.documents.filter(pk=document_id).first()
        if document is None or not document.file:
            raise NotFound()
        data = document.read_bytes()
        filename = document.original_name or f"document-{document.id}"
        response = HttpResponse(data, content_type="application/octet-stream")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response
