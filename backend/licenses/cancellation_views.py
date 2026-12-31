from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from accounts.permissions import IsLtfAdminOrClubAdmin, IsLtfFinance

from .cancellations import (
    approve_cancellation_request,
    create_cancellation_requests,
    decline_cancellation_request,
    preview_cancellation,
    serialize_request,
)
from .models import LicenseCancellationRequest


def _license_ids(data) -> list[int]:
    raw = data.get("license_ids") or []
    if not isinstance(raw, list) or not raw:
        raise ValidationError({"detail": "license_ids_required"})
    ids = []
    for value in raw:
        try:
            ids.append(int(value))
        except (TypeError, ValueError) as exc:
            raise ValidationError({"detail": "license_ids_required"}) from exc
    return ids


class LicenseCancellationViewSet(viewsets.ViewSet):
    permission_classes = [permissions.IsAuthenticated]

    def get_permissions(self):
        if self.action in {"list", "retrieve", "approve", "decline", "counts"}:
            return [permissions.IsAuthenticated(), IsLtfFinance()]
        return [permissions.IsAuthenticated(), IsLtfAdminOrClubAdmin()]

    def list(self, request):
        status_filter = (request.query_params.get("status") or LicenseCancellationRequest.Status.PENDING).strip()
        queryset = LicenseCancellationRequest.objects.select_related(
            "invoice",
            "club",
            "requested_by",
            "resolved_by",
            "credit_note",
        ).prefetch_related("lines__license")
        if status_filter and status_filter != "all":
            queryset = queryset.filter(status=status_filter)
        return Response([serialize_request(row) for row in queryset])

    @action(detail=False, methods=["get"], url_path="counts")
    def counts(self, request):
        queryset = LicenseCancellationRequest.objects.all()
        pending = queryset.filter(status=LicenseCancellationRequest.Status.PENDING).count()
        approved = queryset.filter(status=LicenseCancellationRequest.Status.APPROVED).count()
        declined = queryset.filter(status=LicenseCancellationRequest.Status.DECLINED).count()
        return Response(
            {
                "pending": pending,
                "approved": approved,
                "declined": declined,
                "all": pending + approved + declined,
            }
        )

    def retrieve(self, request, pk=None):
        row = (
            LicenseCancellationRequest.objects.select_related(
                "invoice",
                "club",
                "requested_by",
                "resolved_by",
                "credit_note",
            )
            .prefetch_related("lines__license")
            .filter(pk=pk)
            .first()
        )
        if row is None:
            raise NotFound()
        return Response(serialize_request(row))

    def create(self, request):
        approve_now = bool(request.data.get("approve_now"))
        created = create_cancellation_requests(
            _license_ids(request.data),
            reason=str(request.data.get("reason") or ""),
            user=request.user,
            request=request,
            approve_now=approve_now,
        )
        payload = [serialize_request(row) for row in created]
        return Response({"requests": payload}, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"], url_path="preview")
    def preview(self, request):
        return Response(
            preview_cancellation(
                _license_ids(request.data),
                user=request.user,
                request=request,
            )
        )

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        row = LicenseCancellationRequest.objects.filter(pk=pk).first()
        if row is None:
            raise NotFound()
        line_ids = request.data.get("line_ids")
        if line_ids is not None:
            if not isinstance(line_ids, list):
                raise ValidationError({"detail": "cancellation_line_unknown"})
            try:
                line_ids = [int(value) for value in line_ids]
            except (TypeError, ValueError) as exc:
                raise ValidationError({"detail": "cancellation_line_unknown"}) from exc
        updated = approve_cancellation_request(row, actor=request.user, line_ids=line_ids)
        refreshed = (
            LicenseCancellationRequest.objects.select_related(
                "invoice",
                "club",
                "requested_by",
                "resolved_by",
                "credit_note",
            )
            .prefetch_related("lines__license")
            .get(pk=updated.pk)
        )
        return Response(serialize_request(refreshed))

    @action(detail=True, methods=["post"], url_path="decline")
    def decline(self, request, pk=None):
        row = LicenseCancellationRequest.objects.filter(pk=pk).first()
        if row is None:
            raise NotFound()
        updated = decline_cancellation_request(
            row,
            actor=request.user,
            reason=str(request.data.get("reason") or ""),
        )
        refreshed = (
            LicenseCancellationRequest.objects.select_related(
                "invoice",
                "club",
                "requested_by",
                "resolved_by",
                "credit_note",
            )
            .prefetch_related("lines__license")
            .get(pk=updated.pk)
        )
        return Response(serialize_request(refreshed))
