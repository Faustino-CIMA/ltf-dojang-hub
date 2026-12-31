from django.http import HttpResponse
from rest_framework import permissions, viewsets
from rest_framework.response import Response

from accounts.desks import scope_to_active_club
from accounts.permissions import IsClubAdmin, IsLtfFinance
from config.pagination import OptionalPageNumberPagination

from .credit_note_list import (
    apply_credit_note_filters,
    credit_note_queryset,
    credit_notes_csv,
    serialize_credit_note_row,
)
from .models import Order


class _CreditNoteListMixin:
    pagination_class = OptionalPageNumberPagination

    def _filtered(self, queryset):
        return apply_credit_note_filters(queryset, self.request.query_params)

    def _csv_response(self, queryset):
        payload = credit_notes_csv([serialize_credit_note_row(row) for row in queryset])
        response = HttpResponse(payload, content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="credit-notes.csv"'
        return response

    def list(self, request, *args, **kwargs):
        queryset = self._filtered(self.get_queryset())
        if (request.query_params.get("export") or "").strip() == "csv":
            return self._csv_response(queryset)
        if "page" in request.query_params:
            paginator = self.pagination_class()
            page = paginator.paginate_queryset(queryset, request, view=self)
            if page is not None:
                return paginator.get_paginated_response([serialize_credit_note_row(row) for row in page])
        return Response([serialize_credit_note_row(row) for row in queryset])


class FinanceCreditNoteViewSet(_CreditNoteListMixin, viewsets.ViewSet):
    permission_classes = [permissions.IsAuthenticated, IsLtfFinance]

    def get_queryset(self):
        return credit_note_queryset().filter(invoice__order__ledger=Order.Ledger.FEDERATION)


class ClubCreditNoteViewSet(_CreditNoteListMixin, viewsets.ViewSet):
    permission_classes = [permissions.IsAuthenticated, IsClubAdmin]

    def get_queryset(self):
        user = self.request.user
        queryset = credit_note_queryset().filter(
            invoice__order__ledger=Order.Ledger.CLUB,
            invoice__club__admins=user,
        )
        return scope_to_active_club(self.request, queryset, "invoice__club_id")
