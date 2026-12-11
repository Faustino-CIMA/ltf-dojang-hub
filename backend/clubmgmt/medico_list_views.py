"""Upload a club médico-sportif list. The file is read in memory and then dropped."""

from django.utils import timezone
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from clubs.models import Club
from members.competing import badge_colour, is_guardian_of
from members.models import Member

from .medico_list import ListRefused, confirm, forget, read_list, remember

_LIMIT = 8 * 1024 * 1024


def _read_only(request) -> bool:
    if getattr(request, "desk_read_only", False):
        return True
    django_request = getattr(request, "_request", None)
    return bool(django_request is not None and getattr(django_request, "desk_read_only", False))


def _club_for(user, club_id, request) -> Club | None:
    if _read_only(request):
        return None
    club = Club.objects.filter(pk=club_id).first()
    if club is None:
        return None
    role = getattr(user, "role", "")
    if role == "ltf_admin":
        return club
    if role == "club_admin" and club.admins.filter(pk=user.pk).exists():
        return club
    return None


def _member_for(user, member_id) -> Member | None:
    member = Member.objects.select_related("club").filter(pk=member_id).first()
    if member is None or member.club_id is None:
        return None
    if member.user_id == user.id or is_guardian_of(user, member):
        return member
    return None


def _preview_body(scope: str, rows: list[dict], unmatched: int, token: str) -> dict:
    today = timezone.localdate()
    people = {
        member.id: member
        for member in Member.objects.filter(pk__in=[row["member_id"] for row in rows]).only(
            "id", "last_name", "first_name"
        )
    }
    shown = []
    for row in rows:
        person = people.get(row["member_id"])
        shown.append(
            {
                "member_id": row["member_id"],
                "last_name": person.last_name if person is not None else "",
                "first_name": person.first_name if person is not None else "",
                "colour": badge_colour(row["digit"], row["reexam_year"], today),
            }
        )
    if scope == "member":
        if shown:
            return {"token": token, "applied": True, "colour": shown[0]["colour"]}
        return {"token": token, "applied": False}
    return {"token": token, "matched": len(shown), "unmatched": unmatched, "rows": shown}


class MedicoListSubjectsView(APIView):
    """People this account may upload a list for. Names come from the member record."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        own = list(Member.objects.filter(user_id=request.user.id).values_list("id", flat=True))
        from clubmgmt.models import MemberContact
        from clubmgmt.onboarding_models import OnboardingApplicant

        guarded = set(
            MemberContact.objects.filter(
                relation__in=("mother", "father", "guardian"),
                person__user_id=request.user.id,
            ).values_list("member_id", flat=True)
        )
        guarded.update(
            MemberContact.objects.filter(
                relation__in=("mother", "father", "guardian"),
                person__converted_member__user_id=request.user.id,
            ).values_list("member_id", flat=True)
        )
        guarded.update(
            OnboardingApplicant.objects.filter(
                role=OnboardingApplicant.Role.CHILD,
                member_id__isnull=False,
                submission_id__in=OnboardingApplicant.objects.filter(
                    role=OnboardingApplicant.Role.GUARDIAN,
                    member__user_id=request.user.id,
                ).values("submission_id"),
            ).values_list("member_id", flat=True)
        )
        ids = []
        for member_id in [*own, *sorted(guarded)]:
            if member_id not in ids:
                ids.append(member_id)
        people = {
            member.id: member
            for member in Member.objects.filter(pk__in=ids).only("id", "last_name", "first_name")
        }
        return Response(
            {
                "members": [
                    {
                        "id": member_id,
                        "last_name": people[member_id].last_name if member_id in people else "",
                        "first_name": people[member_id].first_name if member_id in people else "",
                    }
                    for member_id in ids
                    if member_id in people
                ]
            }
        )


class MedicoListPreviewView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        upload = request.FILES.get("file")
        if upload is None or getattr(upload, "size", 0) > _LIMIT:
            return Response({"detail": "list_unreadable"}, status=400)
        data = upload.read()
        member_id = request.query_params.get("member")
        club_id = request.query_params.get("club")
        if member_id:
            member = _member_for(request.user, member_id)
            if member is None:
                return Response({"detail": "not_allowed"}, status=403)
            club = member.club
            scope = "member"
            only = member.id
        else:
            club = _club_for(request.user, club_id, request)
            if club is None:
                return Response({"detail": "not_allowed"}, status=403)
            scope = "club"
            only = None
        try:
            found = read_list(data, club)
        except ListRefused as exc:
            return Response({"detail": exc.code}, status=400)
        rows = found["matched"]
        unmatched = found["unmatched"]
        if only is not None:
            rows = [row for row in rows if row["member_id"] == only]
            unmatched = 0
        token = remember(request.user.id, club.id, scope, only, rows)
        return Response(_preview_body(scope, rows, unmatched, token))


class MedicoListConfirmView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser]

    def post(self, request):
        result = confirm(str(request.data.get("token") or ""), request.user.id)
        if result is None:
            return Response({"detail": "list_unreadable"}, status=400)
        if result["scope"] == "member":
            if result["rows"]:
                return Response({"applied": True, "colour": result["rows"][0]["colour"]})
            return Response({"applied": False})
        return Response({"matched": len(result["rows"]), "rows": result["rows"]})


class MedicoListCancelView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser]

    def post(self, request):
        forget(str(request.data.get("token") or ""), request.user.id)
        return Response({"detail": "cancelled"})
