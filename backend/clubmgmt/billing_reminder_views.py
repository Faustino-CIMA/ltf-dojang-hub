from django.utils.dateparse import parse_date
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from clubs.models import Club

from .billing_reminder import pending_reminders, reminder_payload
from .models import BillingReminder
from .views import _club_id, _require_club


def _club_for_read(request):
    club_id = _club_id(request)
    if club_id is None:
        raise PermissionDenied(detail="not_allowed")
    from .access import can_manage_club_records

    if not can_manage_club_records(request.user, club_id):
        raise PermissionDenied(detail="not_allowed")
    club = Club.objects.filter(pk=club_id).first()
    if club is None:
        raise NotFound(detail="not_found")
    return club


class BillingReminderListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        club = _club_for_read(request)
        return Response([reminder_payload(row) for row in pending_reminders(club)])


class BillingReminderDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, reminder_id: int):
        club_id = _require_club(request)
        row = BillingReminder.objects.filter(pk=reminder_id, club_id=club_id).first()
        if row is None:
            raise NotFound(detail="not_found")
        if row.status != BillingReminder.Status.PENDING:
            return Response({"detail": "not_pending"}, status=400)
        if request.data.get("dismiss"):
            row.status = BillingReminder.Status.DISMISSED
            row.save(update_fields=["status"])
            from .billing_reminder import sync_fee_notice

            sync_fee_notice(row.club)
            return Response(reminder_payload(row))
        raw = request.data.get("due_on")
        due = parse_date(str(raw or "")[:10])
        if due is None:
            return Response({"detail": "reminder_invalid"}, status=400)
        row.due_on = due
        row.notified_at = None
        row.save(update_fields=["due_on", "notified_at"])
        return Response(reminder_payload(row))
