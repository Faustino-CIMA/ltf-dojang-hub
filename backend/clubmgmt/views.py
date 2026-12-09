from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from clubs.models import Club
from members.models import Member
from members.transfers import list_member_club_transfers
from modules.registry import CLUB_MANAGEMENT_MODULE_ID

from .access import (
    can_edit_committee,
    can_manage_club_records,
    can_record_club_payments,
    club_mgmt_entitled,
    current_bank_access_mandate,
    is_ltf_manager,
)
from .addresses import lookup_luxembourg
from .guardians import (
    PARENT_RELATIONS,
    GuardianMatches,
    _address_from_data,
    is_underage_member,
    ordered_memberships,
    save_guardian,
)
from .member_match import adopt_member, link_contact_to_named_member, member_match_payload, members_with_name
from .models import (
    Committee,
    CommitteeMandate,
    Family,
    FamilyMember,
    FamilyRebateRule,
    MedicalCheckup,
    MemberAddress,
    MemberContact,
    MemberEmail,
    MemberPhone,
    MemberRecord,
    MembershipFee,
    MembershipFeePrice,
    Person,
    PersonAddress,
    PersonEmail,
    PersonPhone,
)
from .serializers import (
    assert_single_invoice_address,
    CommitteeHolderChoiceSerializer,
    CommitteeMandateSerializer,
    CommitteeSerializer,
    FamilyRebateRuleSerializer,
    FamilySerializer,
    MedicalCheckupSerializer,
    MemberAddressSerializer,
    MemberContactSerializer,
    MemberEmailSerializer,
    MemberPhoneSerializer,
    MemberRecordSerializer,
    MembershipFeeSerializer,
    PersonSerializer,
)


class ClubMgmtPermission(permissions.BasePermission):
    message = "This module is not available."

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if not club_mgmt_entitled():
            return False
        if is_ltf_manager(user):
            return True
        from accounts.desks import current_desk

        if current_desk() == "club_admin":
            club_id = _club_id(request)
            if club_id is None:
                return True
            return can_manage_club_records(user, club_id)
        if user.role != "club_admin":
            return False
        club_id = _club_id(request)
        if club_id is None:
            return True
        return can_manage_club_records(user, club_id)


def _club_id(request):
    raw = request.query_params.get("club") or request.data.get("club") or request.data.get("club_id")
    if raw in (None, ""):
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def _require_club(request):
    club_id = _club_id(request)
    if not can_manage_club_records(request.user, club_id):
        raise PermissionDenied(detail="This module is not available.")
    return club_id


class ClubFinanceAccessView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        club_id = _club_id(request)
        mandate = current_bank_access_mandate(request.user, club_id)
        return Response(
            {
                "can_record_payments": can_record_club_payments(request.user, club_id),
                "mandate_role": mandate.role if mandate else None,
            }
        )


class LuxembourgAddressView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        if not club_mgmt_entitled():
            raise PermissionDenied(detail="This module is not available.")
        postal_code = str(request.query_params.get("postal_code") or "")
        street = str(request.query_params.get("street") or "")
        return Response(lookup_luxembourg(postal_code, street))


class MemberRecordViewSet(viewsets.ModelViewSet):
    serializer_class = MemberRecordSerializer
    permission_classes = [ClubMgmtPermission]

    def get_queryset(self):
        qs = MemberRecord.objects.select_related("member")
        club_id = _club_id(self.request)
        if club_id:
            qs = qs.filter(member__club_id=club_id)
        elif self.request.user.role == "club_admin":
            qs = qs.filter(member__club__in=self.request.user.clubs_administered.all())
        from accounts.desks import scope_to_active_club

        return scope_to_active_club(self.request, qs, "member__club_id")

    def perform_create(self, serializer):
        member = serializer.validated_data["member"]
        if not can_manage_club_records(self.request.user, member.club_id):
            raise PermissionDenied(detail="This module is not available.")
        serializer.save()

    @action(detail=False, methods=["get", "put"], url_path="for-member/(?P<member_id>[0-9]+)")
    def for_member(self, request, member_id=None):
        member = Member.objects.filter(pk=member_id).first()
        if member is None:
            return Response({"detail": "Member not found."}, status=404)
        if not can_manage_club_records(request.user, member.club_id):
            raise PermissionDenied(detail="This module is not available.")
        record, _created = MemberRecord.objects.get_or_create(member=member)
        if record.joined_at is None:
            joined = _joined_from_transfer(request.user, member)
            if joined:
                record.joined_at = joined
                record.save(update_fields=["joined_at"])
        if request.method == "GET":
            return Response(MemberRecordSerializer(record).data)
        serializer = MemberRecordSerializer(record, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        _sync_member_contacts_lists(member, request.data)
        record.refresh_from_db()
        return Response(MemberRecordSerializer(record).data)


def _joined_from_transfer(user, member):
    try:
        history = list_member_club_transfers(user=user, member_id=member.id)
    except Exception:
        return None
    rows = history if isinstance(history, list) else history.get("results") or history.get("transfers") or []
    for row in rows:
        if str(row.get("to_club") or row.get("to_club_id") or "") == str(member.club_id):
            raw = row.get("accepted_at") or row.get("completed_at") or row.get("created_at")
            if raw:
                return str(raw)[:10]
    return None


def _person_data_or_500(exc):
    from rest_framework.exceptions import ValidationError as ApiValidationError

    if hasattr(exc, "error_dict"):
        payload = {field: [error.message for error in errors] for field, errors in exc.error_dict.items()}
        raise ApiValidationError(payload) from exc
    raise ApiValidationError(exc.messages) from exc


def _sync_member_contacts_lists(member, data):
    from django.core.exceptions import ValidationError as DjangoValidationError

    try:
        _write_member_contacts(member, data)
    except DjangoValidationError as exc:
        _person_data_or_500(exc)


def _write_member_contacts(member, data):
    if "emails" in data:
        MemberEmail.objects.filter(member=member).delete()
        for row in data.get("emails") or []:
            if row.get("email"):
                MemberEmail.objects.create(
                    member=member,
                    email=row["email"],
                    use_for_invoice=bool(row.get("use_for_invoice")),
                )
    if "phones" in data:
        MemberPhone.objects.filter(member=member).delete()
        for row in data.get("phones") or []:
            if row.get("number"):
                MemberPhone.objects.create(
                    member=member,
                    number=row["number"],
                    label=row.get("label") or "",
                )
    if "addresses" in data:
        assert_single_invoice_address(data.get("addresses"))
        MemberAddress.objects.filter(member=member).delete()
        for row in data.get("addresses") or []:
            MemberAddress.objects.create(
                member=member,
                street=row.get("street") or "",
                house_number=row.get("house_number") or "",
                line2=row.get("line2") or "",
                postal_code=row.get("postal_code") or "",
                locality=row.get("locality") or "",
                country=row.get("country") or "LU",
                use_for_invoice=bool(row.get("use_for_invoice")),
            )


class PersonViewSet(viewsets.ModelViewSet):
    serializer_class = PersonSerializer
    permission_classes = [ClubMgmtPermission]

    def get_queryset(self):
        qs = Person.objects.all()
        club_id = _club_id(self.request)
        if club_id:
            qs = qs.filter(club_id=club_id)
        from accounts.desks import scope_to_active_club

        return scope_to_active_club(self.request, qs, "club_id")

    def perform_create(self, serializer):
        club_id = _require_club(self.request)
        person = serializer.save(club_id=club_id)
        _sync_person_lists(person, self.request.data)

    def perform_update(self, serializer):
        person = serializer.save()
        _sync_person_lists(person, self.request.data)

    @action(detail=False, methods=["get"], url_path="matches")
    def matches(self, request):
        club_id = _require_club(request)
        exclude = request.query_params.get("exclude_member")
        exclude_ids = [int(exclude)] if str(exclude or "").isdigit() else []
        found = members_with_name(
            club_id,
            request.query_params.get("first_name") or "",
            request.query_params.get("last_name") or "",
            exclude_ids=exclude_ids,
        )
        return Response({"matches": [member_match_payload(member) for member in found]})

    @action(detail=True, methods=["post"], url_path="convert-to-member")
    def convert_to_member(self, request, pk=None):
        from django.db import transaction
        from members.services import ensure_ltf_license_id

        person = self.get_object()
        if not can_manage_club_records(request.user, person.club_id):
            raise PermissionDenied(detail="This module is not available.")
        if not person.club_id:
            raise ValidationError({"club": "This person is not linked to a club."})
        with transaction.atomic():
            person = Person.objects.select_for_update().get(pk=person.pk)
            if person.converted_member_id:
                member = person.converted_member
                ensure_ltf_license_id(member)
                return Response({"member_id": member.id, "ltf_licenseid": member.ltf_licenseid})
            owner_ids = list(MemberContact.objects.filter(person=person).values_list("member_id", flat=True))
            matches = members_with_name(person.club_id, person.first_name, person.last_name, exclude_ids=owner_ids)
            if len(matches) == 1:
                chosen = adopt_member(person, matches[0])
                if chosen.id != person.id:
                    MemberContact.objects.filter(person=person).update(person=chosen)
                    person.delete()
                ensure_ltf_license_id(matches[0])
                return Response({"member_id": matches[0].id, "ltf_licenseid": matches[0].ltf_licenseid})
            member = self._create_member_from_person(person)
        return Response({"member_id": member.id, "record_id": member.club_record.id, "ltf_licenseid": member.ltf_licenseid}, status=201)

    def _create_member_from_person(self, person):
        from members.services import ensure_ltf_license_id

        member = Member.objects.create(
            club_id=person.club_id,
            first_name=person.first_name,
            last_name=person.last_name,
            sex=person.sex,
            email=person.emails.filter(use_for_invoice=True).values_list("email", flat=True).first()
            or person.emails.values_list("email", flat=True).first()
            or "",
        )
        MemberRecord.objects.create(member=member, joined_at=timezone.localdate())
        for row in person.emails.all():
            MemberEmail.objects.create(member=member, email=row.email, use_for_invoice=row.use_for_invoice)
        for row in person.phones.all():
            MemberPhone.objects.create(member=member, number=row.number, label=row.label)
        for row in person.addresses.all():
            MemberAddress.objects.create(
                member=member,
                street=row.street,
                house_number=row.house_number,
                line2=row.line2,
                postal_code=row.postal_code,
                locality=row.locality,
                country=row.country,
                use_for_invoice=row.use_for_invoice,
            )
        person.converted_member = member
        person.save(update_fields=["converted_member"])
        ensure_ltf_license_id(member)
        return member


def _sync_person_lists(person, data):
    from django.core.exceptions import ValidationError as DjangoValidationError

    try:
        _write_person_contacts(person, data)
    except DjangoValidationError as exc:
        _person_data_or_500(exc)


def _write_person_contacts(person, data):
    if "emails" in data:
        PersonEmail.objects.filter(person=person).delete()
        for row in data.get("emails") or []:
            if row.get("email"):
                PersonEmail.objects.create(
                    person=person, email=row["email"], use_for_invoice=bool(row.get("use_for_invoice"))
                )
    if "phones" in data:
        PersonPhone.objects.filter(person=person).delete()
        for row in data.get("phones") or []:
            if row.get("number"):
                PersonPhone.objects.create(person=person, number=row["number"], label=row.get("label") or "")
    if "addresses" in data:
        assert_single_invoice_address(data.get("addresses"))
        PersonAddress.objects.filter(person=person).delete()
        for row in data.get("addresses") or []:
            PersonAddress.objects.create(
                person=person,
                street=row.get("street") or "",
                house_number=row.get("house_number") or "",
                line2=row.get("line2") or "",
                postal_code=row.get("postal_code") or "",
                locality=row.get("locality") or "",
                country=row.get("country") or "LU",
                use_for_invoice=bool(row.get("use_for_invoice")),
            )


class MemberContactViewSet(viewsets.ModelViewSet):
    serializer_class = MemberContactSerializer
    permission_classes = [ClubMgmtPermission]

    def get_queryset(self):
        qs = MemberContact.objects.select_related("person", "member")
        member_id = self.request.query_params.get("member")
        if member_id:
            qs = qs.filter(member_id=member_id)
        from accounts.desks import scope_to_active_club

        return scope_to_active_club(self.request, qs, "member__club_id")

    def list(self, request, *args, **kwargs):
        contacts = list(self.filter_queryset(self.get_queryset()))
        for contact in contacts:
            link_contact_to_named_member(contact)
        contacts = list(self.filter_queryset(self.get_queryset()))
        return Response(self.get_serializer(contacts, many=True).data)

    def perform_update(self, serializer):
        contact = serializer.save()
        data = self.request.data
        detail_keys = ("email", "phone", "street", "house_number", "line2", "postal_code", "locality", "country")
        if not any(key in data for key in detail_keys):
            return
        from .guardians import remember_member_invoice_details, remember_person_invoice_details

        address = _address_from_data(data)
        remember_person_invoice_details(
            contact.person,
            email=data.get("email") or "",
            phone=data.get("phone") or "",
            address=address,
        )
        if contact.person.converted_member_id:
            remember_member_invoice_details(
                contact.person.converted_member,
                email=data.get("email") or "",
                phone=data.get("phone") or "",
                address=address,
                replace=True,
            )

    @action(detail=False, methods=["post"], url_path="link")
    def link(self, request):
        member = Member.objects.filter(pk=request.data.get("member")).first()
        if member is None or not can_manage_club_records(request.user, member.club_id):
            raise PermissionDenied(detail="This module is not available.")
        relation = request.data.get("relation") or MemberContact.Relation.OTHER
        also_family = bool(request.data.get("also_family"))
        targets = [member]
        if also_family:
            seen = {member.id}
            for family in Family.objects.filter(club_id=member.club_id, memberships__member=member).distinct():
                for link in ordered_memberships(family):
                    if link.member_id in seen or not is_underage_member(link.member):
                        continue
                    targets.append(link.member)
                    seen.add(link.member_id)
        try:
            result = save_guardian(
                club=member.club,
                targets=targets,
                first_name=request.data.get("first_name") or "",
                last_name=request.data.get("last_name") or "",
                relation=relation,
                email=request.data.get("email") or "",
                phone=request.data.get("phone") or "",
                address=_address_from_data(request.data),
                is_emergency=bool(request.data.get("is_emergency")),
                different_person=bool(request.data.get("different_person")),
                chosen_member_id=request.data.get("member_id"),
                force_primary=False,
                bill_when_family_has_no_recipient=relation in PARENT_RELATIONS,
            )
        except GuardianMatches as exc:
            return Response({"matches": exc.matches}, status=409)
        linked_member = result["linked_member"]
        payload = MemberContactSerializer(result["contact"]).data
        payload["already_member"] = linked_member is not None
        payload["linked_member_id"] = linked_member.id if linked_member else None
        payload["linked_member_name"] = f"{linked_member.first_name} {linked_member.last_name}".strip() if linked_member else ""
        return Response(payload, status=201)


class MedicalCheckupViewSet(viewsets.ModelViewSet):
    serializer_class = MedicalCheckupSerializer
    permission_classes = [ClubMgmtPermission]

    def get_queryset(self):
        qs = MedicalCheckup.objects.all()
        member_id = self.request.query_params.get("member")
        if member_id:
            qs = qs.filter(member_id=member_id)
        from accounts.desks import scope_to_active_club

        return scope_to_active_club(self.request, qs, "member__club_id")


class FamilyViewSet(viewsets.ModelViewSet):
    serializer_class = FamilySerializer
    permission_classes = [ClubMgmtPermission]

    def get_queryset(self):
        qs = Family.objects.select_related("bill_to_person", "invoice_member").prefetch_related(
            "memberships__member",
            "memberships__member__club_contacts__person__emails",
            "memberships__member__club_contacts__person__phones",
            "bill_to_person__emails",
        )
        club_id = _club_id(self.request)
        if club_id:
            qs = qs.filter(club_id=club_id)
        from accounts.desks import scope_to_active_club

        return scope_to_active_club(self.request, qs, "club_id")

    def perform_create(self, serializer):
        club_id = _require_club(self.request)
        serializer.save(club_id=club_id)

    @action(detail=True, methods=["post"], url_path="add-member")
    def add_member(self, request, pk=None):
        family = self.get_object()
        if not can_manage_club_records(request.user, family.club_id):
            raise PermissionDenied(detail="This module is not available.")
        member_id = request.data.get("member")
        member = Member.objects.filter(pk=member_id, club_id=family.club_id).first()
        if member is None:
            raise ValidationError({"member": "Member not found in this club."})
        count = family.memberships.count()
        FamilyMember.objects.get_or_create(
            family=family, member=member, defaults={"sort_order": count + 1}
        )
        return Response(FamilySerializer(family).data)

    @action(detail=True, methods=["post"], url_path="remove-member")
    def remove_member(self, request, pk=None):
        family = self.get_object()
        if not can_manage_club_records(request.user, family.club_id):
            raise PermissionDenied(detail="This module is not available.")
        removed_id = request.data.get("member")
        FamilyMember.objects.filter(family=family, member_id=removed_id).delete()
        if family.invoice_member_id and str(family.invoice_member_id) == str(removed_id):
            family.invoice_member = None
            family.save(update_fields=["invoice_member"])
        remaining = list(family.memberships.order_by("sort_order", "id"))
        for index, link in enumerate(remaining, start=1):
            if link.sort_order != index:
                link.sort_order = index
                link.save(update_fields=["sort_order"])
        family = self.get_object()
        return Response(FamilySerializer(family).data)

    @action(detail=True, methods=["post"], url_path="add-parent")
    def add_parent(self, request, pk=None):
        family = self.get_object()
        if not can_manage_club_records(request.user, family.club_id):
            raise PermissionDenied(detail="This module is not available.")
        links = ordered_memberships(family)
        if not links:
            raise ValidationError({"family": "Add members to the family first."})
        minors = [link.member for link in links if is_underage_member(link.member)]
        targets = minors or [link.member for link in links]
        relation = request.data.get("relation") or MemberContact.Relation.FATHER
        try:
            save_guardian(
                club=family.club,
                targets=targets,
                first_name=request.data.get("first_name") or "",
                last_name=request.data.get("last_name") or "",
                relation=relation,
                email=request.data.get("email") or "",
                phone=request.data.get("phone") or "",
                address=_address_from_data(request.data),
                is_emergency=bool(request.data.get("is_emergency", True)),
                different_person=bool(request.data.get("different_person")),
                chosen_member_id=request.data.get("member_id"),
                force_primary=True,
                bill_families=[family],
            )
        except GuardianMatches as exc:
            return Response({"matches": exc.matches}, status=409)
        family = self.get_object()
        return Response(FamilySerializer(family).data, status=201)

    @action(detail=True, methods=["get"], url_path="invoice-preview")
    def invoice_preview(self, request, pk=None):
        family = self.get_object()
        if not can_manage_club_records(request.user, family.club_id):
            raise PermissionDenied(detail="This module is not available.")
        try:
            year = int(request.query_params.get("year") or timezone.now().year)
        except (TypeError, ValueError):
            year = timezone.now().year
        from .billing import preview_household, resolve_installment

        installment = resolve_installment(family.club, year, request.query_params.get("installment"))
        payload = preview_household(
            club=family.club,
            year=year,
            household_id=f"family-{family.id}",
            installment=installment,
        )
        if payload is None:
            return Response({"detail": "Family not found."}, status=404)
        return Response(payload)

    @action(detail=True, methods=["post"], url_path="create-invoice")
    def create_invoice(self, request, pk=None):
        family = self.get_object()
        if not can_manage_club_records(request.user, family.club_id):
            raise PermissionDenied(detail="This module is not available.")
        try:
            year = int(request.data.get("year") or timezone.now().year)
        except (TypeError, ValueError):
            return Response({"detail": "Enter a valid year."}, status=400)
        from .billing import issue_households, resolve_installment

        installment = resolve_installment(family.club, year, request.data.get("installment"))
        result = issue_households(
            club=family.club,
            year=year,
            household_ids=[f"family-{family.id}"],
            actor=request.user,
            installment=installment,
        )
        if result["created"]:
            created = result["created"][0]
            return Response(
                {
                    "order_id": created["order_id"],
                    "invoice_id": created["invoice_id"],
                    "invoice_number": created["invoice_number"],
                    "total": created["total"],
                },
                status=201,
            )
        reason = result["skipped"][0]["reason"] if result["skipped"] else "Could not create the invoice."
        return Response({"detail": reason}, status=400)


class FamilyRebateRuleViewSet(viewsets.ModelViewSet):
    serializer_class = FamilyRebateRuleSerializer
    permission_classes = [ClubMgmtPermission]

    def get_queryset(self):
        qs = FamilyRebateRule.objects.all()
        club_id = _club_id(self.request)
        if club_id:
            qs = qs.filter(club_id=club_id)
        from accounts.desks import scope_to_active_club

        return scope_to_active_club(self.request, qs, "club_id")


class MembershipFeeViewSet(viewsets.ModelViewSet):
    serializer_class = MembershipFeeSerializer
    permission_classes = [ClubMgmtPermission]

    def get_queryset(self):
        qs = MembershipFee.objects.prefetch_related("prices")
        club_id = _club_id(self.request)
        if club_id:
            qs = qs.filter(club_id=club_id)
        from accounts.desks import scope_to_active_club

        return scope_to_active_club(self.request, qs, "club_id")

    def perform_create(self, serializer):
        fee = serializer.save()
        MembershipFeePrice.objects.create(
            fee=fee,
            amount=fee.amount,
            effective_from=date(timezone.now().year, 1, 1),
        )

    @action(detail=True, methods=["post"], url_path="add-price")
    def add_price(self, request, pk=None):
        fee = self.get_object()
        if not can_manage_club_records(request.user, fee.club_id):
            raise PermissionDenied(detail="This module is not available.")
        amount = request.data.get("amount")
        effective_from = request.data.get("effective_from") or timezone.localdate().isoformat()
        if amount in (None, ""):
            raise ValidationError({"amount": "Amount is required."})
        MembershipFeePrice.objects.create(
            fee=fee,
            amount=amount,
            effective_from=effective_from,
        )
        fee.amount = amount
        fee.save(update_fields=["amount"])
        fee = self.get_queryset().get(pk=fee.pk)
        return Response(MembershipFeeSerializer(fee).data)

    def _guard_fee(self, fee):
        if not can_manage_club_records(self.request.user, fee.club_id):
            raise PermissionDenied(detail="This module is not available.")

    def perform_update(self, serializer):
        self._guard_fee(serializer.instance)
        previous = serializer.instance.amount
        fee = serializer.save()
        if fee.amount == previous:
            return
        latest = fee.prices.order_by("-effective_from", "-id").first()
        if latest is None:
            MembershipFeePrice.objects.create(
                fee=fee,
                amount=fee.amount,
                effective_from=date(timezone.now().year, 1, 1),
            )
            return
        latest.amount = fee.amount
        latest.save(update_fields=["amount"])

    def perform_destroy(self, instance):
        self._guard_fee(instance)
        instance.delete()


class CommitteeViewSet(viewsets.ModelViewSet):
    serializer_class = CommitteeSerializer
    permission_classes = [ClubMgmtPermission]

    def get_queryset(self):
        qs = Committee.objects.prefetch_related("mandates__member", "mandates__person")
        if not is_ltf_manager(self.request.user):
            qs = qs.filter(club__admins=self.request.user)
        scope = self.request.query_params.get("scope")
        club_id = _club_id(self.request)
        if scope:
            qs = qs.filter(scope=scope)
        if club_id:
            qs = qs.filter(club_id=club_id)
        elif scope == Committee.Scope.FEDERATION:
            qs = qs.filter(scope=Committee.Scope.FEDERATION)
        from accounts.desks import scope_to_active_club

        return scope_to_active_club(self.request, qs, "club_id")

    def perform_create(self, serializer):
        scope = serializer.validated_data.get("scope")
        if scope == Committee.Scope.FEDERATION:
            if not is_ltf_manager(self.request.user):
                raise PermissionDenied(detail="This module is not available.")
            if Committee.objects.filter(scope=Committee.Scope.FEDERATION).exists():
                raise ValidationError({"scope": "The federation already has a committee."})
            serializer.save(club=None)
            return
        club = serializer.validated_data.get("club")
        club_id = club.id if club is not None else _require_club(self.request)
        if not can_manage_club_records(self.request.user, club_id):
            raise PermissionDenied(detail="This module is not available.")
        if Committee.objects.filter(scope=Committee.Scope.CLUB, club_id=club_id).exists():
            raise ValidationError({"club": "This club already has a committee."})
        serializer.save(club_id=club_id)

    def perform_update(self, serializer):
        if not can_edit_committee(self.request.user, serializer.instance):
            raise PermissionDenied(detail="This module is not available.")
        serializer.save()

    def perform_destroy(self, instance):
        if not can_edit_committee(self.request.user, instance):
            raise PermissionDenied(detail="This module is not available.")
        instance.delete()

    @action(detail=False, methods=["get"], url_path="holder-choices")
    def holder_choices(self, request):
        """Adults an LTF admin can hand a federation office to.

        Club members and people with no club are both included. The list is
        paged and searched here so the picker never downloads the whole roster.
        """
        from django.db.models import Q

        from accounts.desks import holds_desk
        from config.pagination import OptionalPageNumberPagination

        if not holds_desk(request.user, "ltf_admin"):
            raise PermissionDenied(detail="This module is not available.")
        today = timezone.localdate()
        try:
            cutoff = today.replace(year=today.year - 18)
        except ValueError:
            cutoff = today.replace(year=today.year - 18, day=28)
        queryset = (
            Member.objects.filter(is_active=True, date_of_birth__isnull=False, date_of_birth__lte=cutoff)
            .select_related("club")
            .only("id", "first_name", "last_name", "club_id", "club__id", "club__name")
            .order_by("last_name", "first_name", "id")
        )
        raw_query = (request.query_params.get("q") or "").strip()[:80]
        for token in raw_query.split()[:5]:
            queryset = queryset.filter(Q(first_name__icontains=token) | Q(last_name__icontains=token))
        paginator = OptionalPageNumberPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        rows = [
            {
                "id": member.id,
                "first_name": member.first_name,
                "last_name": member.last_name,
                "club_id": member.club_id,
                "club_name": member.club.name if member.club_id else "",
            }
            for member in page
        ]
        return paginator.get_paginated_response(CommitteeHolderChoiceSerializer(rows, many=True).data)


class CommitteeMandateViewSet(viewsets.ModelViewSet):
    serializer_class = CommitteeMandateSerializer
    permission_classes = [ClubMgmtPermission]

    def get_queryset(self):
        qs = CommitteeMandate.objects.select_related("member", "person", "committee", "committee__club")
        if not is_ltf_manager(self.request.user):
            qs = qs.filter(committee__club__admins=self.request.user)
        committee_id = self.request.query_params.get("committee")
        if committee_id:
            qs = qs.filter(committee_id=committee_id)
        from accounts.desks import scope_to_active_club

        return scope_to_active_club(self.request, qs, "committee__club_id")

    def perform_create(self, serializer):
        committee = serializer.validated_data.get("committee")
        if committee is None or not can_edit_committee(self.request.user, committee):
            raise PermissionDenied(detail="This module is not available.")
        serializer.save(recorded_by=self.request.user)

    def perform_update(self, serializer):
        if not can_edit_committee(self.request.user, serializer.instance.committee):
            raise PermissionDenied(detail="This module is not available.")
        serializer.save(recorded_by=self.request.user)

    def perform_destroy(self, instance):
        if not can_edit_committee(self.request.user, instance.committee):
            raise PermissionDenied(detail="This module is not available.")
        instance.delete()

    @action(detail=True, methods=["post"])
    def replace(self, request, pk=None):
        """Close the current term and open the next one together.

        The old end date equals the new start date. On that day the new
        holder has the office and the previous holder does not.
        """
        old = self.get_object()
        if not can_edit_committee(request.user, old.committee):
            raise PermissionDenied(detail="This module is not available.")
        if not old.member_id and not old.person_id:
            raise ValidationError({"detail": "This office is vacant. Assign a member instead."})
        today = timezone.localdate()
        if old.ended_on is not None and old.ended_on <= today:
            raise ValidationError({"detail": "Only the current term can be replaced."})
        member_raw = request.data.get("member")
        started_raw = request.data.get("started_on")
        if member_raw in (None, "") or not started_raw:
            raise ValidationError({"detail": "Choose the new member and the day they take over."})
        try:
            started_on = date.fromisoformat(str(started_raw)[:10])
        except ValueError as exc:
            raise ValidationError({"started_on": "Use a date."}) from exc
        try:
            member = Member.objects.get(pk=int(member_raw))
        except (Member.DoesNotExist, TypeError, ValueError) as exc:
            raise ValidationError({"member": "Choose a member of this club."}) from exc
        if old.committee.scope == Committee.Scope.CLUB and member.club_id != old.committee.club_id:
            raise ValidationError({"member": "Member must belong to this club."})
        if started_on < old.started_on:
            raise ValidationError({"started_on": "The new term cannot start before the current one."})
        if not CommitteeMandate.member_is_adult(member, started_on):
            raise ValidationError({"member": "Committee members must be 18 or older."})
        try:
            with transaction.atomic():
                old.ended_on = started_on
                old.recorded_by = request.user
                old.full_clean()
                old.save()
                created = CommitteeMandate(
                    committee=old.committee,
                    role=old.role,
                    title=old.title,
                    member=member,
                    started_on=started_on,
                    recorded_by=request.user,
                )
                created.full_clean()
                created.save()
        except DjangoValidationError as exc:
            detail = getattr(exc, "message_dict", None) or {"detail": exc.messages}
            raise ValidationError(detail) from exc
        return Response(CommitteeMandateSerializer(created).data, status=status.HTTP_201_CREATED)
