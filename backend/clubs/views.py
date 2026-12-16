from rest_framework.decorators import action
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import permissions, status, viewsets
from rest_framework.exceptions import ValidationError

import mimetypes
from pathlib import Path

from accounts.desks import holds_desk
from accounts.permissions import (
    IsLtfAdmin,
    IsLtfAdminOrClubAdmin,
    IsLtfFinanceOrLtfAdmin,
)
from rest_framework.permissions import BasePermission
from config.pagination import OptionalPaginationListMixin
from django.db import transaction
from django.db.models import Count
from django.http import FileResponse

from members.models import Member

from .access import user_can_edit_club
from .admin_assignment import (
    AdminAssignmentError,
    actor_may_assign_club,
    assign_club_admin,
    assignment_scope,
    build_assignment_board,
    remove_club_admin,
    search_assignment_members,
)

from .languages import CLUB_COMMUNICATION_LANGUAGES
from .models import BrandingAsset, Club, FederationProfile, load_federation_profile
from .serializers import (
    BrandingAssetCreateSerializer,
    BrandingAssetSerializer,
    BrandingAssetUpdateSerializer,
    ClubSerializer,
    FederationProfileSerializer,
)


def _stream_branding_asset_file(asset: BrandingAsset, *, missing_detail: str):
    if not asset.file:
        return Response({"detail": missing_detail}, status=status.HTTP_404_NOT_FOUND)
    try:
        asset.file.open("rb")
    except FileNotFoundError:
        return Response({"detail": missing_detail}, status=status.HTTP_404_NOT_FOUND)
    response_name = Path(str(asset.file.name or "")).name or f"asset-{asset.id}"
    content_type = mimetypes.guess_type(response_name)[0] or "application/octet-stream"
    return FileResponse(
        asset.file,
        as_attachment=False,
        filename=response_name,
        content_type=content_type,
    )


def _clear_other_selected_logos(selected_logo: BrandingAsset) -> None:
    filters = {
        "scope_type": selected_logo.scope_type,
        "asset_type": selected_logo.asset_type,
        "usage_type": selected_logo.usage_type,
        "is_selected": True,
    }
    if selected_logo.scope_type == BrandingAsset.ScopeType.CLUB:
        filters["club_id"] = selected_logo.club_id
    else:
        filters["federation_profile_id"] = selected_logo.federation_profile_id
    BrandingAsset.objects.filter(**filters).exclude(pk=selected_logo.pk).update(
        is_selected=False
    )


def _set_logo_selected(logo: BrandingAsset, *, selected: bool) -> None:
    if not selected:
        if logo.is_selected:
            logo.is_selected = False
            logo.save(update_fields=["is_selected", "updated_at"])
        return
    _clear_other_selected_logos(logo)
    if not logo.is_selected:
        logo.is_selected = True
        logo.save(update_fields=["is_selected", "updated_at"])


class IsLtfAdminOrClubAdminOrLtfFinance(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in [
            "ltf_admin",
            "club_admin",
            "ltf_finance",
        ]


class ClubViewSet(OptionalPaginationListMixin, viewsets.ModelViewSet):
    serializer_class = ClubSerializer
    permission_classes = [permissions.IsAuthenticated]

    def _can_manage_club(self, user, club: Club) -> bool:
        return user_can_edit_club(user, club)

    def _assignment_club_ids(self, user, requested_club_id=None):
        return assignment_scope(user, requested_club_id)

    def get_permissions(self):
        if self.action == "logo_content":
            return [permissions.AllowAny()]
        if self.action in ["create", "destroy"]:
            return [IsLtfAdmin()]
        if self.action in ["update", "partial_update"]:
            return [IsLtfAdminOrClubAdminOrLtfFinance()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Club.objects.none()
        user = self.request.user
        if not user or not user.is_authenticated:
            return Club.objects.none()
        # For mutations where object-level rules apply, fetch the club first
        # and authorize explicitly in the handler to return 403 (not 404).
        from accounts.desks import scope_to_active_club

        if self.action in ["update", "partial_update"]:
            return scope_to_active_club(self.request, Club.objects.all(), "pk")
        if self.action in ["logos", "logo_detail"] and self.request.method in [
            "POST",
            "PATCH",
            "DELETE",
        ]:
            return scope_to_active_club(self.request, Club.objects.all(), "pk")
        from accounts.desks import holds_desk

        if holds_desk(user, "ltf_admin") or holds_desk(user, "ltf_finance"):
            queryset = Club.objects.all()
        elif user.role == "club_admin":
            queryset = Club.objects.filter(admins=user).distinct()
        elif user.role == "coach":
            queryset = Club.objects.filter(trainers=user).distinct()
            if not queryset.exists():
                queryset = Club.objects.filter(members__user=user).distinct()
        else:
            queryset = (
                Club.objects.filter(admins=user)
                | Club.objects.filter(members__user=user)
            ).distinct()

        if self.action == "list":
            issue = (self.request.query_params.get("issue") or "").strip()
            if issue == "no_admin":
                queryset = queryset.annotate(admin_count=Count("admins")).filter(admin_count=0)
            federation = (self.request.query_params.get("federation") or "").strip().upper()
            if federation in {Club.Federation.WT, Club.Federation.ITF}:
                queryset = queryset.filter(federation=federation)
        from accounts.desks import scope_to_active_club

        return scope_to_active_club(self.request, queryset, "pk")

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def destroy(self, request, *args, **kwargs):
        club = self.get_object()
        if club.members.exists():
            return Response(
                {"detail": "Club has members and cannot be deleted."},
                status=status.HTTP_409_CONFLICT,
            )
        if club.licenses.exists():
            return Response(
                {"detail": "Club has licenses and cannot be deleted."},
                status=status.HTTP_409_CONFLICT,
            )
        return super().destroy(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        club = self.get_object()
        if not self._can_manage_club(request.user, club):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        return super().update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        club = self.get_object()
        if not self._can_manage_club(request.user, club):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        return super().partial_update(request, *args, **kwargs)

    @action(detail=True, methods=["get"], url_path="module-fees")
    def module_fees(self, request, pk=None):
        """Price list for club admins. Reachable when the club has no module switched on."""
        user = request.user
        from accounts.desks import holds_desk

        if not (
            user.is_superuser
            or holds_desk(user, "club_admin")
            or holds_desk(user, "ltf_finance")
            or holds_desk(user, "ltf_admin")
        ):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        club = self.get_object()
        from licenses.module_fees import module_fee_quote

        return Response(module_fee_quote(club))

    @action(detail=True, methods=["get"], url_path="module-order-catalog")
    def module_order_catalog(self, request, pk=None):
        user = request.user
        from accounts.desks import holds_desk

        if not (
            user.is_superuser
            or holds_desk(user, "club_admin")
            or holds_desk(user, "ltf_finance")
            or holds_desk(user, "ltf_admin")
        ):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        club = self.get_object()
        federation = user.is_superuser or holds_desk(user, "ltf_finance") or holds_desk(user, "ltf_admin")
        if not federation and not club.admins.filter(id=user.id).exists() and not holds_desk(user, "club_admin"):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        from licenses.module_orders import module_order_catalog as build_catalog

        include_unentitled = federation
        return Response(build_catalog(club, include_unentitled=include_unentitled))

    @action(detail=True, methods=["post"], url_path="module-orders")
    def module_orders(self, request, pk=None):
        user = request.user
        club = self.get_object()
        if user.role == "ltf_finance":
            allow_unentitled = True
        elif user.role == "club_admin" and club.admins.filter(id=user.id).exists():
            allow_unentitled = False
        else:
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        from licenses.module_orders import ModuleOrderError, create_module_order

        try:
            result = create_module_order(
                club,
                module_ids=request.data.get("modules") or [],
                bundle_ids=request.data.get("bundles") or [],
                actor=user,
                allow_unentitled=allow_unentitled,
            )
        except ModuleOrderError as exc:
            return Response({"detail": exc.detail}, status=status.HTTP_400_BAD_REQUEST)
        return Response(result, status=status.HTTP_201_CREATED)

    @action(
        detail=True,
        methods=["post"],
        url_path=r"module-purchases/(?P<purchase_id>[0-9]+)/choice",
    )
    def module_purchase_choice(self, request, pk=None, purchase_id=None):
        user = request.user
        club = self.get_object()
        if user.role == "club_admin":
            if not club.admins.filter(id=user.id).exists():
                return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        elif user.role != "ltf_finance":
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        from licenses.models import ModulePurchase
        from licenses.module_renewals import RenewalLinkError, record_renewal_choice

        purchase = ModulePurchase.objects.filter(pk=purchase_id, club=club).first()
        if purchase is None:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        choice = str(request.data.get("choice") or "")
        try:
            changed = record_renewal_choice(purchase, choice)
        except RenewalLinkError:
            return Response({"detail": "Choose continue or stop."}, status=status.HTTP_400_BAD_REQUEST)
        if not changed:
            return Response({"detail": "This choice can no longer be changed."}, status=status.HTTP_400_BAD_REQUEST)
        purchase.refresh_from_db()
        return Response({"purchase_id": purchase.id, "choice": purchase.renewal_choice})

    @action(
        detail=True,
        methods=["post"],
        url_path=r"module-purchases/(?P<purchase_id>[0-9]+)/renew",
    )
    def module_purchase_renew(self, request, pk=None, purchase_id=None):
        user = request.user
        club = self.get_object()
        if user.role == "club_admin":
            if not club.admins.filter(id=user.id).exists():
                return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        elif user.role != "ltf_finance":
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        from licenses.models import ModulePurchase
        from licenses.module_renewals import RenewalLinkError, issue_renewal_for_purchase

        purchase = ModulePurchase.objects.filter(pk=purchase_id, club=club).first()
        if purchase is None:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        try:
            result = issue_renewal_for_purchase(purchase, actor=user)
        except RenewalLinkError as error:
            return Response({"detail": error.detail}, status=status.HTTP_400_BAD_REQUEST)
        status_code = status.HTTP_201_CREATED if result.get("created") else status.HTTP_200_OK
        return Response(result, status=status_code)

    @action(detail=False, methods=["get"], url_path="communication-languages")
    def communication_languages(self, request):
        return Response(
            [{"code": code, "name": name} for code, name in CLUB_COMMUNICATION_LANGUAGES]
        )

    @action(detail=False, methods=["get"], permission_classes=[permissions.IsAuthenticated])
    def admin_assignment(self, request):
        scope = self._assignment_club_ids(request.user, request.query_params.get("club_id"))
        if scope is False:
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        return Response(build_assignment_board(club_ids=scope))

    @action(
        detail=False,
        methods=["get"],
        url_path="admin_assignment_members",
        permission_classes=[permissions.IsAuthenticated],
    )
    def admin_assignment_members(self, request):
        scope = self._assignment_club_ids(request.user)
        if scope is False:
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        licensed_raw = str(request.query_params.get("licensed_only", "true")).strip().lower()
        licensed_only = licensed_raw not in {"0", "false", "no"}
        return Response(
            search_assignment_members(
                query=request.query_params.get("q", ""),
                club_id=request.query_params.get("club_id"),
                licensed_only=licensed_only,
                limit=request.query_params.get("limit", 25),
                allowed_club_ids=scope,
            )
        )

    @action(detail=True, methods=["get"], permission_classes=[permissions.IsAuthenticated])
    def admins(self, request, pk=None):
        club = self.get_object()
        scope = assignment_scope(request.user)
        if scope is False or (scope is not None and club.id not in scope):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        admins = club.admins.all().values("id", "username", "email")
        return Response(
            {
                "admins": list(admins),
                "max_admins": club.max_admins,
                "current_admins": club.admins.count(),
            }
        )

    @action(detail=True, methods=["get"], permission_classes=[permissions.IsAuthenticated])
    def eligible_members(self, request, pk=None):
        club = self.get_object()
        from accounts.desks import holds_desk

        if not holds_desk(request.user, "ltf_admin"):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        queryset = (
            Member.objects.filter(user__isnull=True)
            | Member.objects.filter(user__isnull=False).exclude(user__in=club.admins.all())
        )
        queryset = queryset.select_related("user", "club").order_by("last_name", "first_name")
        data = [
            {
                "id": member.id,
                "label": (
                    f"{member.first_name} {member.last_name}"
                    + (f" · {member.club.name}" if member.club_id else "")
                ),
                "first_name": member.first_name,
                "last_name": member.last_name,
                "email": member.email or "",
                "club_name": member.club.name if member.club_id else "",
            }
            for member in queryset
        ]
        return Response({"eligible": data})

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def add_admin(self, request, pk=None):
        club = self.get_object()
        allowed, detail = actor_may_assign_club(request.user, club)
        if not allowed:
            return Response({"detail": detail}, status=status.HTTP_403_FORBIDDEN)
        privileged = request.user.is_superuser or request.user.role == "ltf_admin"
        try:
            payload = assign_club_admin(
                club,
                member_id=request.data.get("member_id"),
                user_id=request.data.get("user_id"),
                email=request.data.get("email"),
                locale=request.data.get("locale"),
                require_home_club=not privileged,
            )
        except AdminAssignmentError as error:
            return Response(error.payload, status=error.status_code)
        return Response(payload)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def remove_admin(self, request, pk=None):
        club = self.get_object()
        allowed, detail = actor_may_assign_club(request.user, club)
        if not allowed:
            return Response({"detail": detail}, status=status.HTTP_403_FORBIDDEN)
        privileged = request.user.is_superuser or request.user.role == "ltf_admin"
        try:
            payload = remove_club_admin(
                club,
                request.data.get("user_id"),
                prevent_last_admin=not privileged,
            )
        except AdminAssignmentError as error:
            return Response(error.payload, status=error.status_code)
        return Response(payload)

    @action(detail=True, methods=["patch"], permission_classes=[permissions.IsAuthenticated])
    def set_max_admins(self, request, pk=None):
        club = self.get_object()
        scope = assignment_scope(request.user)
        if request.user.role != "ltf_admin" or scope is False or (scope is not None and club.id not in scope):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        try:
            max_admins = int(request.data.get("max_admins"))
        except (TypeError, ValueError):
            return Response({"detail": "max_admins must be an integer."}, status=status.HTTP_400_BAD_REQUEST)
        if max_admins < 1:
            return Response({"detail": "max_admins must be at least 1."}, status=status.HTTP_400_BAD_REQUEST)
        if max_admins < club.admins.count():
            return Response(
                {"detail": "max_admins cannot be lower than current admin count."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        club.max_admins = max_admins
        club.save(update_fields=["max_admins"])
        return Response({"detail": "Max admins updated.", "max_admins": club.max_admins})

    def _can_manage_trainers(self, user, club) -> bool:
        if user.role == "ltf_admin":
            return True
        return user.role == "club_admin" and club.admins.filter(id=user.id).exists()

    @action(detail=True, methods=["get"], permission_classes=[permissions.IsAuthenticated])
    def trainers(self, request, pk=None):
        from .trainer_assignment import list_trainers

        club = self.get_object()
        if not self._can_manage_trainers(request.user, club):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        return Response({"trainers": list_trainers(club)})

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def add_trainer(self, request, pk=None):
        from .admin_assignment import AdminAssignmentError
        from .trainer_assignment import add_trainer

        club = self.get_object()
        if not self._can_manage_trainers(request.user, club):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        try:
            payload = add_trainer(
                club,
                member_id=request.data.get("member_id"),
                email=request.data.get("email"),
                locale=request.data.get("locale"),
            )
        except AdminAssignmentError as error:
            return Response(error.payload, status=error.status_code)
        return Response(payload)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def trainer_qualite(self, request, pk=None):
        from .admin_assignment import AdminAssignmentError
        from .trainer_assignment import set_trainer_qualite

        club = self.get_object()
        if not self._can_manage_trainers(request.user, club):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        try:
            payload = set_trainer_qualite(club, request.data.get("user_id"), bool(request.data.get("include_in_qualite")))
        except AdminAssignmentError as error:
            return Response(error.payload, status=error.status_code)
        return Response(payload)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def remove_trainer(self, request, pk=None):
        from .admin_assignment import AdminAssignmentError
        from .trainer_assignment import remove_trainer

        club = self.get_object()
        if not self._can_manage_trainers(request.user, club):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        try:
            payload = remove_trainer(club, request.data.get("user_id"))
        except AdminAssignmentError as error:
            return Response(error.payload, status=error.status_code)
        return Response(payload)

    @action(
        detail=True,
        methods=["get", "post"],
        permission_classes=[permissions.IsAuthenticated],
        parser_classes=[MultiPartParser, FormParser],
    )
    def logos(self, request, pk=None):
        club = self.get_object()
        queryset = BrandingAsset.objects.filter(
            scope_type=BrandingAsset.ScopeType.CLUB,
            club=club,
            asset_type=BrandingAsset.AssetType.LOGO,
        ).order_by("usage_type", "-is_selected", "-created_at")
        if request.method == "GET":
            serializer = BrandingAssetSerializer(
                queryset,
                many=True,
                context={"request": request},
            )
            return Response({"logos": serializer.data}, status=status.HTTP_200_OK)

        if not self._can_manage_club(request.user, club):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)

        create_serializer = BrandingAssetCreateSerializer(data=request.data)
        create_serializer.is_valid(raise_exception=True)
        requested_selected = bool(create_serializer.validated_data.get("is_selected", False))
        try:
            with transaction.atomic():
                logo = BrandingAsset.objects.create(
                    scope_type=BrandingAsset.ScopeType.CLUB,
                    club=club,
                    asset_type=BrandingAsset.AssetType.LOGO,
                    usage_type=create_serializer.validated_data["usage_type"],
                    label=create_serializer.validated_data.get("label", ""),
                    file=create_serializer.validated_data["file"],
                    uploaded_by=request.user,
                    is_selected=False,
                )
                already_selected = queryset.filter(
                    usage_type=logo.usage_type,
                    is_selected=True,
                ).exists()
                if requested_selected or not already_selected:
                    _set_logo_selected(logo, selected=True)
        except OSError as exc:
            raise ValidationError(
                {"detail": "Unable to store logo file in server media storage."}
            ) from exc

        response_serializer = BrandingAssetSerializer(
            logo,
            context={"request": request},
        )
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)

    @action(
        detail=True,
        methods=["patch", "delete"],
        permission_classes=[permissions.IsAuthenticated],
        url_path=r"logos/(?P<logo_id>\d+)",
    )
    def logo_detail(self, request, pk=None, logo_id=None):
        club = self.get_object()
        logo = BrandingAsset.objects.filter(
            pk=logo_id,
            scope_type=BrandingAsset.ScopeType.CLUB,
            club=club,
            asset_type=BrandingAsset.AssetType.LOGO,
        ).first()
        if not logo:
            return Response({"detail": "Logo not found."}, status=status.HTTP_404_NOT_FOUND)

        if not self._can_manage_club(request.user, club):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)

        if request.method == "DELETE":
            try:
                logo.file.delete(save=False)
            except Exception:
                pass
            logo.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)

        update_serializer = BrandingAssetUpdateSerializer(data=request.data, partial=True)
        update_serializer.is_valid(raise_exception=True)
        validated = dict(update_serializer.validated_data)
        requested_selected = validated.pop("is_selected", None)
        with transaction.atomic():
            if "usage_type" in validated and logo.is_selected:
                logo.is_selected = False
            for field, value in validated.items():
                setattr(logo, field, value)
            logo.save()
            if requested_selected is True:
                _set_logo_selected(logo, selected=True)
            elif requested_selected is False:
                _set_logo_selected(logo, selected=False)
            else:
                has_other_selected = BrandingAsset.objects.filter(
                    scope_type=BrandingAsset.ScopeType.CLUB,
                    club=club,
                    asset_type=BrandingAsset.AssetType.LOGO,
                    usage_type=logo.usage_type,
                    is_selected=True,
                ).exclude(pk=logo.pk).exists()
                if logo.is_selected:
                    _set_logo_selected(logo, selected=True)
                elif not has_other_selected:
                    _set_logo_selected(logo, selected=True)
        response_serializer = BrandingAssetSerializer(
            logo,
            context={"request": request},
        )
        return Response(response_serializer.data, status=status.HTTP_200_OK)

    @action(
        detail=True,
        methods=["get"],
        permission_classes=[permissions.AllowAny],
        url_path=r"logos/(?P<logo_id>\d+)/content",
    )
    def logo_content(self, request, pk=None, logo_id=None):
        logo = BrandingAsset.objects.filter(
            pk=logo_id,
            scope_type=BrandingAsset.ScopeType.CLUB,
            club_id=pk,
            asset_type=BrandingAsset.AssetType.LOGO,
        ).first()
        if not logo:
            return Response({"detail": "Logo not found."}, status=status.HTTP_404_NOT_FOUND)
        return _stream_branding_asset_file(logo, missing_detail="Logo file is missing.")


class FederationProfileView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsLtfFinanceOrLtfAdmin]

    def _get_profile(self) -> FederationProfile:
        return load_federation_profile()

    def get(self, request):
        serializer = FederationProfileSerializer(self._get_profile())
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request):
        admin = holds_desk(request.user, "ltf_admin")
        finance = holds_desk(request.user, "ltf_finance")
        if not admin and not finance:
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        channel_keys = {
            "channel_bank_transfer",
            "channel_wero",
            "channel_payconiq",
            "channel_card",
        }
        if not admin and set(request.data.keys()) - ({"rewrite_lux_prefix_on_member_import"} | channel_keys):
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        profile = self._get_profile()
        serializer = FederationProfileSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)


class LicensePhotoBackgroundView(APIView):
    """The card colour only. Any signed-in desk can read it. Writes stay on the profile."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        profile = load_federation_profile()
        return Response(
            {"license_photo_background_color": profile.license_photo_background_color},
            status=status.HTTP_200_OK,
        )


class FederationProfileLogoListView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsLtfFinanceOrLtfAdmin]
    parser_classes = [MultiPartParser, FormParser]

    def _get_profile(self) -> FederationProfile:
        return load_federation_profile()

    def get(self, request):
        profile = self._get_profile()
        queryset = BrandingAsset.objects.filter(
            scope_type=BrandingAsset.ScopeType.FEDERATION,
            federation_profile=profile,
            asset_type=BrandingAsset.AssetType.LOGO,
        ).order_by("usage_type", "-is_selected", "-created_at")
        serializer = BrandingAssetSerializer(
            queryset,
            many=True,
            context={"request": request},
        )
        return Response({"logos": serializer.data}, status=status.HTTP_200_OK)

    def post(self, request):
        if request.user.role != "ltf_admin":
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        profile = self._get_profile()
        create_serializer = BrandingAssetCreateSerializer(data=request.data)
        create_serializer.is_valid(raise_exception=True)

        queryset = BrandingAsset.objects.filter(
            scope_type=BrandingAsset.ScopeType.FEDERATION,
            federation_profile=profile,
            asset_type=BrandingAsset.AssetType.LOGO,
        )
        requested_selected = bool(create_serializer.validated_data.get("is_selected", False))
        try:
            with transaction.atomic():
                logo = BrandingAsset.objects.create(
                    scope_type=BrandingAsset.ScopeType.FEDERATION,
                    federation_profile=profile,
                    asset_type=BrandingAsset.AssetType.LOGO,
                    usage_type=create_serializer.validated_data["usage_type"],
                    label=create_serializer.validated_data.get("label", ""),
                    file=create_serializer.validated_data["file"],
                    uploaded_by=request.user,
                    is_selected=False,
                )
                already_selected = queryset.filter(
                    usage_type=logo.usage_type,
                    is_selected=True,
                ).exists()
                if requested_selected or not already_selected:
                    _set_logo_selected(logo, selected=True)
        except OSError as exc:
            raise ValidationError(
                {"detail": "Unable to store logo file in server media storage."}
            ) from exc

        serializer = BrandingAssetSerializer(
            logo,
            context={"request": request},
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class FederationProfileLogoDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsLtfFinanceOrLtfAdmin]

    def _get_logo(self, logo_id: int | str) -> BrandingAsset | None:
        return BrandingAsset.objects.filter(
            pk=logo_id,
            scope_type=BrandingAsset.ScopeType.FEDERATION,
            asset_type=BrandingAsset.AssetType.LOGO,
        ).first()

    def patch(self, request, logo_id: int):
        logo = self._get_logo(logo_id)
        if not logo:
            return Response({"detail": "Logo not found."}, status=status.HTTP_404_NOT_FOUND)
        if request.user.role != "ltf_admin":
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        update_serializer = BrandingAssetUpdateSerializer(data=request.data, partial=True)
        update_serializer.is_valid(raise_exception=True)
        validated = dict(update_serializer.validated_data)
        requested_selected = validated.pop("is_selected", None)
        with transaction.atomic():
            if "usage_type" in validated and logo.is_selected:
                logo.is_selected = False
            for field, value in validated.items():
                setattr(logo, field, value)
            logo.save()
            if requested_selected is True:
                _set_logo_selected(logo, selected=True)
            elif requested_selected is False:
                _set_logo_selected(logo, selected=False)
            else:
                has_other_selected = BrandingAsset.objects.filter(
                    scope_type=BrandingAsset.ScopeType.FEDERATION,
                    federation_profile_id=logo.federation_profile_id,
                    asset_type=BrandingAsset.AssetType.LOGO,
                    usage_type=logo.usage_type,
                    is_selected=True,
                ).exclude(pk=logo.pk).exists()
                if logo.is_selected:
                    _set_logo_selected(logo, selected=True)
                elif not has_other_selected:
                    _set_logo_selected(logo, selected=True)
        serializer = BrandingAssetSerializer(
            logo,
            context={"request": request},
        )
        return Response(serializer.data, status=status.HTTP_200_OK)

    def delete(self, request, logo_id: int):
        logo = self._get_logo(logo_id)
        if not logo:
            return Response({"detail": "Logo not found."}, status=status.HTTP_404_NOT_FOUND)
        if request.user.role != "ltf_admin":
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)
        try:
            logo.file.delete(save=False)
        except Exception:
            pass
        logo.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class FederationProfileLogoContentView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, logo_id: int):
        logo = BrandingAsset.objects.filter(
            pk=logo_id,
            scope_type=BrandingAsset.ScopeType.FEDERATION,
            asset_type=BrandingAsset.AssetType.LOGO,
        ).first()
        if not logo:
            return Response({"detail": "Logo not found."}, status=status.HTTP_404_NOT_FOUND)
        return _stream_branding_asset_file(logo, missing_detail="Logo file is missing.")
