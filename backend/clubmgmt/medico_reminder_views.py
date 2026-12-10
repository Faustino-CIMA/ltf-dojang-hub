"""The page a club admin opens after the 1 November notice."""

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from clubs.models import Club

from .medico_reminder import reminder_rows, send_reminders


def _read_only(request) -> bool:
    if getattr(request, "desk_read_only", False):
        return True
    django_request = getattr(request, "_request", None)
    return bool(django_request is not None and getattr(django_request, "desk_read_only", False))


def _club(user, club_id, request, *, write=False) -> Club | None:
    if write and _read_only(request):
        return None
    club = Club.objects.filter(pk=club_id, is_active=True).first()
    if club is None:
        return None
    role = getattr(user, "role", "")
    if role == "ltf_admin":
        return club
    if role == "club_admin" and club.admins.filter(pk=user.pk).exists():
        return club
    return None


class MedicoReminderView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        club = _club(request.user, request.query_params.get("club"), request)
        if club is None:
            return Response({"detail": "not_allowed"}, status=403)
        return Response({"members": reminder_rows(club)})

    def post(self, request):
        club = _club(request.user, request.query_params.get("club"), request, write=True)
        if club is None:
            return Response({"detail": "not_allowed"}, status=403)
        raw = request.data.get("member_ids") or []
        if not isinstance(raw, list):
            return Response({"detail": "not_allowed"}, status=400)
        ids = []
        for item in raw:
            try:
                ids.append(int(item))
            except (TypeError, ValueError):
                return Response({"detail": "not_allowed"}, status=400)
        sent = send_reminders(club, ids, request.user)
        return Response({"sent": sent})
