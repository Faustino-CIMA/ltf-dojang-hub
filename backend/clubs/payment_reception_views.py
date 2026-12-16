"""Club and federation payment methods. Configuration only. No provider is called."""

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.desks import holds_desk

from .models import Club, PaymentReception
from .payment_receptions import owner_rows


class PaymentReceptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentReception
        fields = [
            "id",
            "kind",
            "name",
            "enabled",
            "show_on_invoices",
            "is_default",
            "sort_order",
            "instructions",
            "account_holder",
            "iban",
            "bic",
            "bank_name",
            "alias",
            "link",
        ]
        read_only_fields = ["id", "sort_order"]


def _validation_response(exc: DjangoValidationError) -> Response:
    if hasattr(exc, "message_dict"):
        return Response(exc.message_dict, status=status.HTTP_400_BAD_REQUEST)
    return Response({"detail": exc.messages}, status=status.HTTP_400_BAD_REQUEST)


def _may_edit_club(user, club_id: int) -> bool:
    from clubmgmt.access import club_mgmt_assigned, is_club_admin_of

    return bool(is_club_admin_of(user, club_id) and club_mgmt_assigned(club_id))


def _may_edit_federation(user) -> bool:
    return bool(holds_desk(user, "ltf_finance") or holds_desk(user, "ltf_admin"))


class ClubPaymentReceptionListView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, club_id: int):
        if not _may_edit_club(request.user, club_id):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        rows = owner_rows(club_id=club_id)
        return Response(PaymentReceptionSerializer(rows, many=True).data)

    def post(self, request, club_id: int):
        if not Club.objects.filter(pk=club_id).exists():
            return Response({"detail": "Not allowed."}, status=status.HTTP_404_NOT_FOUND)
        if not _may_edit_club(request.user, club_id):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        serializer = PaymentReceptionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        next_order = owner_rows(club_id=club_id).count()
        try:
            row = serializer.save(club_id=club_id, federation=False, sort_order=next_order)
        except DjangoValidationError as exc:
            return _validation_response(exc)
        return Response(PaymentReceptionSerializer(row).data, status=status.HTTP_201_CREATED)


class ClubPaymentReceptionDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def _row(self, club_id: int, method_id: int):
        return owner_rows(club_id=club_id).filter(pk=method_id).first()

    def patch(self, request, club_id: int, method_id: int):
        if not _may_edit_club(request.user, club_id):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        row = self._row(club_id, method_id)
        if row is None:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        serializer = PaymentReceptionSerializer(row, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            row = serializer.save()
        except DjangoValidationError as exc:
            return _validation_response(exc)
        return Response(PaymentReceptionSerializer(row).data)

    def delete(self, request, club_id: int, method_id: int):
        if not _may_edit_club(request.user, club_id):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        row = self._row(club_id, method_id)
        if row is None:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        row.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ClubPaymentReceptionReorderView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, club_id: int):
        if not _may_edit_club(request.user, club_id):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        return _reorder(owner_rows(club_id=club_id), request.data.get("ids"))


class FederationPaymentReceptionListView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        if not _may_edit_federation(request.user):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        return Response(PaymentReceptionSerializer(owner_rows(federation=True), many=True).data)

    def post(self, request):
        if not _may_edit_federation(request.user):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        serializer = PaymentReceptionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            row = serializer.save(club=None, federation=True, sort_order=owner_rows(federation=True).count())
        except DjangoValidationError as exc:
            return _validation_response(exc)
        return Response(PaymentReceptionSerializer(row).data, status=status.HTTP_201_CREATED)


class FederationPaymentReceptionDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, method_id: int):
        if not _may_edit_federation(request.user):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        row = owner_rows(federation=True).filter(pk=method_id).first()
        if row is None:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        serializer = PaymentReceptionSerializer(row, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            row = serializer.save()
        except DjangoValidationError as exc:
            return _validation_response(exc)
        return Response(PaymentReceptionSerializer(row).data)

    def delete(self, request, method_id: int):
        if not _may_edit_federation(request.user):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        row = owner_rows(federation=True).filter(pk=method_id).first()
        if row is None:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        row.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class FederationPaymentReceptionReorderView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        if not _may_edit_federation(request.user):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        return _reorder(owner_rows(federation=True), request.data.get("ids"))


def _reorder(rows, raw_ids) -> Response:
    if not isinstance(raw_ids, list):
        return Response({"detail": "ids"}, status=status.HTTP_400_BAD_REQUEST)
    try:
        ids = [int(value) for value in raw_ids]
    except (TypeError, ValueError):
        return Response({"detail": "ids"}, status=status.HTTP_400_BAD_REQUEST)
    current = list(rows.values_list("id", flat=True))
    if sorted(ids) != sorted(current):
        return Response({"detail": "ids"}, status=status.HTTP_400_BAD_REQUEST)
    for index, method_id in enumerate(ids):
        PaymentReception.objects.filter(pk=method_id).update(sort_order=index)
    return Response(PaymentReceptionSerializer(rows.order_by("sort_order", "id"), many=True).data)
