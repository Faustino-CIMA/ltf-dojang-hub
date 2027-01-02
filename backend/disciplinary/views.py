from __future__ import annotations

from datetime import date
from pathlib import Path

from django.db import transaction
from django.http import HttpResponse
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from licenses.fields import MissingFernetKey
from members.age import is_underage_member
from members.models import Member

from .access import (
    case_or_none,
    club_committee_club_ids,
    may_read_case_documents,
    may_read_subject_document,
    operates_disciplinary_desk,
    respondent_case_or_none,
    respondent_cases,
    visible_cases,
)
from .models import DisciplinaryDocument, DisciplinaryRegulationVersion, DisciplinarySettings
from .serializers import (
    CaseDetailSerializer,
    CaseListSerializer,
    DisciplinarySettingsSerializer,
    RegulationVersionSerializer,
    RespondentCaseSerializer,
    member_display_name,
)
from .workflow import (
    case_for_token,
    close_case,
    create_draft_atomic,
    early_lift,
    read_upload,
    record_appeal_decision,
    record_decision,
    send_notice,
    store_document,
    submit_appeal,
    submit_defense,
    update_draft,
    withdraw_case,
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


def _file_response(document) -> HttpResponse:
    data = document.read_bytes()
    filename = document.original_name or f"document-{document.id}"
    response = HttpResponse(data, content_type="application/octet-stream")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def _operator_case(request, case_id: int):
    _require_operator(request)
    case = case_or_none(request, case_id)
    if case is None:
        raise NotFound()
    return case


def _payload(request) -> dict:
    data = request.data
    if hasattr(data, "dict"):
        return data.dict()
    return dict(data)


def _files(request):
    if hasattr(request.FILES, "getlist"):
        files = request.FILES.getlist("files") or request.FILES.getlist("file")
        if files:
            return files
    upload = request.FILES.get("file")
    return [upload] if upload is not None else []


class ClubAccessView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        club_ids = club_committee_club_ids(request.user, request)
        return Response({"can_read_cases": bool(club_ids)})


class CaseListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        rows = visible_cases(request)
        return Response(CaseListSerializer(rows, many=True).data)

    def post(self, request):
        _require_operator(request)
        case = create_draft_atomic(actor=request.user, payload=_payload(request), files=_files(request))
        return Response(CaseDetailSerializer(case).data, status=201)


class CaseDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, case_id: int):
        case = case_or_none(request, case_id)
        if case is None:
            raise NotFound()
        return Response(CaseDetailSerializer(case).data)

    def patch(self, request, case_id: int):
        case = _operator_case(request, case_id)
        update_draft(case, _payload(request))
        case.refresh_from_db()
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
        return _file_response(document)


class CaseEvidenceView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, case_id: int):
        case = _operator_case(request, case_id)
        upload = request.FILES.get("file")
        if upload is None:
            raise ValidationError({"file": "Upload a PDF, PNG, or JPEG."})
        data, name = read_upload(upload)
        document = store_document(case, DisciplinaryDocument.Kind.EVIDENCE, data, name, request.user)
        return Response({"id": document.id, "kind": document.kind, "filename": document.original_name}, status=201)


class CaseNotifyView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, case_id: int):
        case = _operator_case(request, case_id)
        send_notice(case, request.user)
        case.refresh_from_db()
        return Response(CaseDetailSerializer(case).data)


class CaseDefenseView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, case_id: int):
        case = _operator_case(request, case_id)
        submit_defense(
            case,
            text=str(request.data.get("text") or ""),
            files=_files(request),
            actor=request.user,
            recorded_by_ltf=True,
            on_behalf_of_minor=is_underage_member(case.subject_member),
        )
        case.refresh_from_db()
        return Response(CaseDetailSerializer(case).data)


class CaseDecisionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, case_id: int):
        case = _operator_case(request, case_id)
        record_decision(case, _payload(request), request.user)
        case.refresh_from_db()
        return Response(CaseDetailSerializer(case).data)


class CaseAppealRecordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, case_id: int):
        case = _operator_case(request, case_id)
        submit_appeal(
            case,
            text=str(request.data.get("text") or ""),
            files=_files(request),
            actor=request.user,
            recorded_by_ltf=True,
            on_behalf_of_minor=is_underage_member(case.subject_member),
        )
        case.refresh_from_db()
        return Response(CaseDetailSerializer(case).data)


class CaseAppealDecisionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, case_id: int):
        case = _operator_case(request, case_id)
        record_appeal_decision(case, _payload(request))
        case.refresh_from_db()
        return Response(CaseDetailSerializer(case).data)


class CaseLiftView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, case_id: int):
        case = _operator_case(request, case_id)
        early_lift(case, str(request.data.get("lift_reason") or request.data.get("reason") or ""), request.user)
        case.refresh_from_db()
        return Response(CaseDetailSerializer(case).data)


class CaseCloseView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, case_id: int):
        case = _operator_case(request, case_id)
        close_case(case)
        case.refresh_from_db()
        return Response(CaseDetailSerializer(case).data)


class CaseWithdrawView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, case_id: int):
        case = _operator_case(request, case_id)
        withdraw_case(case)
        case.refresh_from_db()
        return Response(CaseDetailSerializer(case).data)


class MemberSearchView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        _require_operator(request)
        query = str(request.query_params.get("q") or "").strip()
        rows = Member.objects.select_related("club", "club_record").order_by("last_name", "first_name")
        club_id = str(request.query_params.get("club") or "").strip()
        if club_id.isdigit():
            rows = rows.filter(club_id=int(club_id))
        if query:
            rows = rows.filter(last_name__icontains=query) | rows.filter(first_name__icontains=query)
            if club_id.isdigit():
                rows = rows.filter(club_id=int(club_id))
        payload = []
        for member in rows[:20]:
            try:
                record = member.club_record
            except Member.club_record.RelatedObjectDoesNotExist:
                record = None
            payload.append(
                {
                    "id": member.id,
                    "name": member_display_name(member),
                    "club_id": member.club_id,
                    "club_name": member.club.name if member.club_id else "",
                    "ssn_missing": not str(getattr(record, "ssn_key", "") or "").strip(),
                }
            )
        return Response(payload)


class ClubSearchView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        _require_operator(request)
        from clubs.models import Club

        rows = Club.objects.order_by("name")
        return Response([{"id": club.id, "name": club.name} for club in rows])


class RespondentCaseListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        rows = respondent_cases(request)
        return Response(RespondentCaseSerializer(rows, many=True).data)


class RespondentCaseDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, case_id: int):
        case = respondent_case_or_none(request, case_id)
        if case is None:
            raise NotFound()
        return Response(RespondentCaseSerializer(case).data)


class RespondentDocumentFileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, case_id: int, document_id: int):
        case = respondent_case_or_none(request, case_id)
        if case is None:
            raise NotFound()
        document = case.documents.filter(pk=document_id).first()
        if document is None or not document.file or not may_read_subject_document(document):
            raise NotFound()
        return _file_response(document)


class RespondentDefenseView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, case_id: int):
        case = respondent_case_or_none(request, case_id)
        if case is None:
            raise NotFound()
        submit_defense(
            case,
            text=str(request.data.get("text") or ""),
            files=_files(request),
            actor=request.user,
            recorded_by_ltf=False,
            on_behalf_of_minor=is_underage_member(case.subject_member),
        )
        case.refresh_from_db()
        return Response(RespondentCaseSerializer(case).data)


class RespondentAppealView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, case_id: int):
        case = respondent_case_or_none(request, case_id)
        if case is None:
            raise NotFound()
        submit_appeal(
            case,
            text=str(request.data.get("text") or ""),
            files=_files(request),
            actor=request.user,
            recorded_by_ltf=False,
            on_behalf_of_minor=is_underage_member(case.subject_member),
        )
        case.refresh_from_db()
        return Response(RespondentCaseSerializer(case).data)


class TokenCaseView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, token: str):
        case = case_for_token(token)
        if case is None:
            raise NotFound()
        return Response(RespondentCaseSerializer(case).data)


class TokenDocumentFileView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, token: str, document_id: int):
        case = case_for_token(token)
        if case is None:
            raise NotFound()
        document = case.documents.filter(pk=document_id).first()
        if document is None or not document.file or not may_read_subject_document(document):
            raise NotFound()
        return _file_response(document)


class TokenDefenseView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, token: str):
        case = case_for_token(token)
        if case is None:
            raise NotFound()
        submit_defense(
            case,
            text=str(request.data.get("text") or ""),
            files=_files(request),
            actor=request.user if getattr(request.user, "is_authenticated", False) else None,
            recorded_by_ltf=False,
            on_behalf_of_minor=is_underage_member(case.subject_member),
        )
        case.refresh_from_db()
        return Response(RespondentCaseSerializer(case).data)


class TokenAppealView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, token: str):
        case = case_for_token(token)
        if case is None:
            raise NotFound()
        submit_appeal(
            case,
            text=str(request.data.get("text") or ""),
            files=_files(request),
            actor=request.user if getattr(request.user, "is_authenticated", False) else None,
            recorded_by_ltf=False,
            on_behalf_of_minor=is_underage_member(case.subject_member),
        )
        case.refresh_from_db()
        return Response(RespondentCaseSerializer(case).data)
