import hashlib
import secrets
from datetime import date
import base64
from io import BytesIO
from pathlib import Path

from django.db import transaction
from django.http import FileResponse, HttpResponse
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from clubs.document_copy import document_language
from clubs.models import Club
from licenses.fields import MissingFernetKey

from .addresses import lookup_luxembourg
from .onboarding_adult import _club_for_submit, submit_adult
from .onboarding_child import submit_child
from .onboarding_handoff import (
    cancel_signature_handoff,
    create_signature_handoff,
    poll_signature_handoff,
    read_signature_handoff,
    submit_signature_handoff,
)
from .onboarding_code import (
    JoinCodeError,
    check_join_code,
    guard_join_address,
    guard_join_submit,
    guard_public_link,
    join_url,
    send_join_code,
)
from .onboarding_invite import confirm_invite, invite_state, issue_invite
from .enrolment_pdf import (
    EnrolmentPdfError,
    approve_adult_enrolment,
    can_approve_enrolment,
    can_download_enrolment,
    list_enrolment_documents,
    withdraw_enrolment,
)
from .onboarding_models import ClubOnboardingSettings, ClubRulesVersion, OnboardingSubmission
from .onboarding_public import _fees, _license_fee
from .onboarding_public import current_rules_file, public_overview
from .onboarding_resume import attach_resume, clear_resume_cookie, read_resume
from .views import ClubMgmtPermission, _require_club

REQUIREMENTS = {choice for choice, _label in ClubOnboardingSettings.Requirement.choices}
NOTE_LIMIT = 1000
FILE_LIMIT = 8 * 1024 * 1024
ALLOWED_SUFFIXES = {".pdf", ".txt"}


def settings_for(club: Club) -> ClubOnboardingSettings:
    row, _created = ClubOnboardingSettings.objects.get_or_create(club=club)
    return row


def rules_payload(row: ClubRulesVersion) -> dict:
    name = Path(row.file.name).name if row.file else ""
    return {
        "id": row.id,
        "version": row.version,
        "effective_on": row.effective_on.isoformat(),
        "kind": "file" if row.file else "url",
        "filename": name,
        "url": row.url,
        "sha256": row.sha256,
        "is_current": row.is_current,
    }


def onboarding_payload(club: Club, locale: str = "en") -> dict:
    row = settings_for(club)
    club._onboarding_settings = row
    year = timezone.localdate().year
    versions = ClubRulesVersion.objects.filter(club=club)
    return {
        "public_link_enabled": row.public_link_enabled,
        "invites_enabled": row.invites_enabled,
        "equipment_note": row.equipment_note,
        "photo_requirement": row.photo_requirement,
        "medico_requirement": row.medico_requirement,
        "show_membership_fees": row.show_membership_fees,
        "show_license_fee": row.show_license_fee,
        "club_rules_enabled": row.club_rules_enabled,
        "fee_preview": {"fees": _fees(club, year), "license_fee": _license_fee(club, year)},
        "join_url": join_url(row.link_token, document_language(locale)),
        "rules": [rules_payload(version) for version in versions],
    }


def _requirement(value, field: str) -> str:
    choice = str(value or "").strip()
    if choice not in REQUIREMENTS:
        raise ValidationError({field: "Choose hidden, optional, or required."})
    return choice


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class ClubOnboardingView(APIView):
    permission_classes = [ClubMgmtPermission]

    def get(self, request):
        club_id = _require_club(request)
        club = Club.objects.get(pk=club_id)
        return Response(onboarding_payload(club, request.query_params.get("locale")))

    def patch(self, request):
        club_id = _require_club(request)
        club = Club.objects.get(pk=club_id)
        row = settings_for(club)
        data = request.data
        if "public_link_enabled" in data:
            row.public_link_enabled = bool(data.get("public_link_enabled"))
        if "invites_enabled" in data:
            row.invites_enabled = bool(data.get("invites_enabled"))
        if "equipment_note" in data:
            note = str(data.get("equipment_note") or "").strip()
            if len(note) > NOTE_LIMIT:
                raise ValidationError({"equipment_note": "Keep the equipment note to 1000 characters."})
            row.equipment_note = note
        if "photo_requirement" in data:
            row.photo_requirement = _requirement(data.get("photo_requirement"), "photo_requirement")
        if "medico_requirement" in data:
            row.medico_requirement = _requirement(data.get("medico_requirement"), "medico_requirement")
        if "show_membership_fees" in data:
            row.show_membership_fees = bool(data.get("show_membership_fees"))
        if "show_license_fee" in data:
            row.show_license_fee = bool(data.get("show_license_fee"))
        if "club_rules_enabled" in data:
            row.club_rules_enabled = bool(data.get("club_rules_enabled"))
        row.save()
        return Response(onboarding_payload(club, request.query_params.get("locale")))


class ClubRulesVersionView(APIView):
    permission_classes = [ClubMgmtPermission]

    def post(self, request):
        club_id = _require_club(request)
        club = Club.objects.get(pk=club_id)
        raw_date = str(request.data.get("effective_on") or "").strip()
        try:
            effective_on = date.fromisoformat(raw_date)
        except ValueError as exc:
            raise ValidationError({"effective_on": "Enter the date this version is in force."}) from exc
        upload = request.FILES.get("file")
        url = str(request.data.get("url") or "").strip()
        if bool(upload) == bool(url):
            raise ValidationError({"file": "Add a file or a link, not both."})
        if upload:
            suffix = Path(upload.name).suffix.lower()
            if suffix not in ALLOWED_SUFFIXES:
                raise ValidationError({"file": "Upload a PDF or a text file."})
            if upload.size > FILE_LIMIT:
                raise ValidationError({"file": "The file is too large."})
            digest = _sha256(upload.read())
            upload.seek(0)
            stored_url = ""
        else:
            if not url.startswith("https://") and not url.startswith("http://"):
                raise ValidationError({"url": "The link must start with http:// or https://."})
            if len(url) > 500:
                raise ValidationError({"url": "The link is too long."})
            digest = _sha256(url.encode("utf-8"))
            stored_url = url
            upload = None
        with transaction.atomic():
            ClubRulesVersion.objects.filter(club=club, is_current=True).update(is_current=False)
            last = ClubRulesVersion.objects.filter(club=club).order_by("-version").first()
            version = ClubRulesVersion(
                club=club,
                version=(last.version if last else 0) + 1,
                effective_on=effective_on,
                url=stored_url,
                sha256=digest,
                is_current=True,
                created_by=request.user if request.user.is_authenticated else None,
            )
            if upload is not None:
                version.file = upload
            version.save()
        return Response(rules_payload(version), status=201)


def _join_error(exc: JoinCodeError):
    body = {"detail": exc.code}
    if getattr(exc, "field", ""):
        body["field"] = exc.field
    return Response(body, status=exc.status)


def _join_club(token: str):
    kind, club = invite_state(token)
    if kind != "open":
        status = 404 if kind == "not_found" else 410
        return None, Response({"detail": kind}, status=status)
    return club, None


def _public_club(request, token: str):
    try:
        guard_public_link(request)
    except JoinCodeError as exc:
        return None, Response({"detail": exc.code}, status=exc.status)
    club, error = _join_club(token)
    if error is not None or club is None:
        return club, error
    from clubs.features import FEATURE_OFF, club_features

    if not club_features(club)["documents"]:
        return None, Response({"detail": FEATURE_OFF}, status=403)
    return club, None


class PublicOnboardingView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    # These routes already limit visits and codes. The shared anonymous cap
    # was answering with a throttle and the screen said the club had not opened the page.
    throttle_classes = []

    def get(self, request, token: str):
        club, error = _public_club(request, token)
        if error is not None:
            return error
        return Response(public_overview(club, read_resume(request, token)))


class PublicOnboardingRulesFileView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def get(self, request, token: str):
        club, error = _public_club(request, token)
        if error is not None:
            return error
        row = current_rules_file(club)
        if row is None:
            raise NotFound()
        return FileResponse(row.file.open("rb"), as_attachment=False, filename=Path(row.file.name).name)


class PublicJoinCodeView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def post(self, request, token: str):
        club, error = _join_club(token)
        if error is not None:
            return error
        if getattr(club, "_join_email", ""):
            return Response({"detail": "invite_bound"}, status=400)
        try:
            send_join_code(request, club, request.data.get("email"), str(request.data.get("locale") or "en"))
        except JoinCodeError as exc:
            return Response({"detail": exc.code}, status=exc.status)
        return Response({"detail": "code_sent"})


class PublicJoinCodeCheckView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def post(self, request, token: str):
        club, error = _join_club(token)
        if error is not None:
            return error
        if getattr(club, "_join_email", ""):
            return Response({"detail": "invite_bound"}, status=400)
        try:
            proof = check_join_code(request, club, request.data.get("email"), request.data.get("code"))
        except JoinCodeError as exc:
            return Response({"detail": exc.code}, status=exc.status)
        response = Response({"detail": "code_ok", "proof": proof})
        return attach_resume(response, token, proof)


class PublicJoinInviteConfirmView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def post(self, request, token: str):
        club, error = _join_club(token)
        if error is not None:
            return error
        invite = getattr(club, "_join_invite", None)
        if invite is None or not invite.email:
            return Response({"detail": "not_found"}, status=404)
        proof = confirm_invite(invite)
        response = Response({"detail": "invite_ok", "proof": proof})
        return attach_resume(response, token, proof)


class PublicAdultJoinView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def post(self, request, token: str):
        try:
            guard_join_submit(request)
            row = submit_adult(request, token)
        except JoinCodeError as exc:
            return _join_error(exc)
        except MissingFernetKey:
            return Response({"detail": "fernet_missing"}, status=503)
        response = Response({"detail": "application_stored", "id": row.id}, status=201)
        return clear_resume_cookie(response, token)


class PublicChildJoinView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def post(self, request, token: str):
        try:
            guard_join_submit(request)
            row = submit_child(request, token)
        except JoinCodeError as exc:
            return _join_error(exc)
        except MissingFernetKey:
            return Response({"detail": "fernet_missing"}, status=503)
        response = Response({"detail": "application_stored", "id": row.id}, status=201)
        return clear_resume_cookie(response, token)


class PublicSignatureHandoffCreateView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def post(self, request, token: str):
        try:
            payload = create_signature_handoff(
                request,
                token,
                request.data.get("proof"),
                request.data.get("first_name"),
            )
        except JoinCodeError as exc:
            return Response({"detail": exc.code}, status=exc.status)
        except MissingFernetKey:
            return Response({"detail": "fernet_missing"}, status=503)
        return Response(payload, status=201)


class PublicSignatureHandoffPhoneView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def get(self, request, handoff_token: str):
        try:
            payload = read_signature_handoff(
                request,
                handoff_token,
                str(request.query_params.get("locale") or "en"),
            )
        except JoinCodeError as exc:
            return Response({"detail": exc.code}, status=exc.status)
        return Response(payload)

    def post(self, request, handoff_token: str):
        try:
            submit_signature_handoff(request, handoff_token)
        except JoinCodeError as exc:
            return Response({"detail": exc.code}, status=exc.status)
        except MissingFernetKey:
            return Response({"detail": "fernet_missing"}, status=503)
        return Response({"detail": "signature_stored"})


class PublicSignatureHandoffPollView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def get(self, request, token: str, handoff_token: str):
        try:
            payload = poll_signature_handoff(
                request,
                token,
                handoff_token,
                request.query_params.get("proof"),
            )
        except JoinCodeError as exc:
            return Response({"detail": exc.code}, status=exc.status)
        return Response(payload)

    def delete(self, request, token: str, handoff_token: str):
        proof = request.query_params.get("proof")
        if proof in (None, ""):
            proof = request.data.get("proof")
        try:
            payload = cancel_signature_handoff(request, token, handoff_token, proof)
        except JoinCodeError as exc:
            return Response({"detail": exc.code}, status=exc.status)
        return Response(payload)


class PublicJoinAddressView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def get(self, request, token: str):
        try:
            guard_join_address(request, token)
            _club_for_submit(token)
        except JoinCodeError as exc:
            return Response({"detail": exc.code}, status=exc.status)
        postal_code = str(request.query_params.get("postal_code") or "")
        street = str(request.query_params.get("street") or "")
        return Response(lookup_luxembourg(postal_code, street))


class ClubOnboardingInviteView(APIView):
    permission_classes = [ClubMgmtPermission]

    def post(self, request):
        club_id = _require_club(request)
        club = Club.objects.get(pk=club_id)
        try:
            payload = issue_invite(
                club,
                request.user,
                str(request.data.get("email") or ""),
                str(request.query_params.get("locale") or "en"),
            )
        except JoinCodeError as exc:
            return Response({"detail": exc.code}, status=exc.status)
        return Response(payload, status=201)


class ClubOnboardingLinkView(APIView):
    permission_classes = [ClubMgmtPermission]

    def post(self, request):
        club_id = _require_club(request)
        club = Club.objects.get(pk=club_id)
        row = settings_for(club)
        row.link_token = secrets.token_urlsafe(32)
        row.save(update_fields=["link_token", "updated_at"])
        return Response(onboarding_payload(club, request.query_params.get("locale")))


class ClubOnboardingQrView(APIView):
    permission_classes = [ClubMgmtPermission]

    def get(self, request):
        club_id = _require_club(request)
        club = Club.objects.get(pk=club_id)
        row = settings_for(club)
        import qrcode

        image = qrcode.make(join_url(row.link_token, document_language(request.query_params.get("locale"))))
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
        return Response({"png": f"data:image/png;base64,{encoded}"})


class ClubRulesFileView(APIView):
    permission_classes = [ClubMgmtPermission]

    def get(self, request, version_id: int):
        club_id = _require_club(request)
        row = ClubRulesVersion.objects.filter(pk=version_id, club_id=club_id).first()
        if row is None or not row.file:
            raise NotFound()
        return FileResponse(row.file.open("rb"), as_attachment=False, filename=Path(row.file.name).name)


def _enrolment_submission(request, submission_id: int) -> OnboardingSubmission:
    from .views import _club_id

    club_id = _club_id(request)
    if club_id is None:
        raise PermissionDenied(detail="not_allowed")
    row = OnboardingSubmission.objects.select_related("club").filter(pk=submission_id, club_id=club_id).first()
    if row is None:
        raise NotFound(detail="not_found")
    return row


class EnrolmentListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from .views import _club_id

        club_id = _club_id(request)
        if not can_download_enrolment(request.user, club_id):
            raise PermissionDenied(detail="not_allowed")
        club = Club.objects.filter(pk=club_id).first()
        if club is None:
            raise NotFound(detail="not_found")
        try:
            payload = list_enrolment_documents(request.user, club)
        except MissingFernetKey:
            return Response({"detail": "fernet_missing"}, status=503)
        return Response(payload)


class EnrolmentApproveView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, submission_id: int):
        try:
            row = _enrolment_submission(request, submission_id)
            if not can_approve_enrolment(request.user, row.club_id):
                raise PermissionDenied(detail="not_allowed")
            if (row.application or {}).get("kind") == "child":
                from .onboarding_approve import approve_child_enrolment

                saved = approve_child_enrolment(
                    row,
                    fee_id=request.data.get("fee_id"),
                    family_id=request.data.get("family_id"),
                    family_name=request.data.get("family_name", None),
                    actor=request.user,
                    decide_later=bool(request.data.get("decide_later")),
                    reminder_date=request.data.get("reminder_date"),
                )
            else:
                saved = approve_adult_enrolment(
                    row,
                    fee_id=request.data.get("fee_id"),
                    decide_later=bool(request.data.get("decide_later")),
                    reminder_date=request.data.get("reminder_date"),
                    actor=request.user,
                )
        except MissingFernetKey:
            return Response({"detail": "fernet_missing"}, status=503)
        except EnrolmentPdfError as exc:
            return Response({"detail": exc.code}, status=exc.status)
        payload = {"id": saved.id, "status": saved.status, "pdf_sha256": saved.pdf_sha256}
        family_name = getattr(saved, "approved_family_name", "")
        if family_name:
            payload["family_name"] = family_name
            payload["family_created"] = bool(getattr(saved, "approved_family_created", False))
        return Response(payload)


class EnrolmentWithdrawView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, submission_id: int):
        try:
            row = _enrolment_submission(request, submission_id)
            if not can_approve_enrolment(request.user, row.club_id):
                raise PermissionDenied(detail="not_allowed")
            saved = withdraw_enrolment(row)
        except MissingFernetKey:
            return Response({"detail": "fernet_missing"}, status=503)
        except EnrolmentPdfError as exc:
            return Response({"detail": exc.code}, status=exc.status)
        return Response(
            {
                "id": saved.id,
                "status": saved.status,
                "pdf_sha256": saved.pdf_sha256,
                "has_pdf": bool(saved.pdf_file),
            }
        )


class EnrolmentPdfDownloadView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, submission_id: int):
        try:
            row = _enrolment_submission(request, submission_id)
        except MissingFernetKey:
            return Response({"detail": "fernet_missing"}, status=503)
        if not can_download_enrolment(request.user, row.club_id):
            raise PermissionDenied(detail="not_allowed")
        applicant_id = request.query_params.get("applicant")
        if applicant_id:
            applicant = row.applicants.filter(pk=applicant_id).exclude(pdf_file="").first()
            if applicant is None:
                raise NotFound(detail="not_found")
            try:
                payload = applicant.read_pdf()
            except MissingFernetKey:
                return Response({"detail": "fernet_missing"}, status=503)
        elif not row.pdf_file:
            raise NotFound(detail="not_found")
        else:
            try:
                payload = row.read_pdf()
            except MissingFernetKey:
                return Response({"detail": "fernet_missing"}, status=503)
        response = HttpResponse(payload, content_type="application/pdf")
        response["Content-Disposition"] = 'attachment; filename="enrolment.pdf"'
        return response
