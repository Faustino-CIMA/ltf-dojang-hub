from decimal import Decimal
from datetime import date

from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify
from rest_framework import serializers

from clubs.models import Club
from members.models import Member

from .history import log_license_created
from .models import (
    BankStatement,
    BankStatementLine,
    ClubFeeBillingSchedule,
    ClubFeePrice,
    ClubFeeType,
    ClubFinanceYearOpening,
    CreditNote,
    CreditNoteLine,
    Refund,
    Expense,
    ExpenseCategory,
    FinanceAuditLog,
    FinanceYearOpening,
    Income,
    IncomeCategory,
    Invoice,
    License,
    LicensePrice,
    LicenseType,
    LicenseTypePolicy,
    Order,
    OrderItem,
    Payment,
)
from .policy import (
    find_conflicting_licenses,
    get_or_create_license_type_policy,
    order_period,
    validate_member_license_order,
)


class LicenseSerializer(serializers.ModelSerializer):
    license_type_name = serializers.CharField(source="license_type.name", read_only=True)
    display_status = serializers.SerializerMethodField()
    scheduled_activation_date = serializers.SerializerMethodField()
    can_delete = serializers.SerializerMethodField()
    can_request_cancellation = serializers.SerializerMethodField()
    cancellation_status = serializers.SerializerMethodField()
    billed_invoice_id = serializers.SerializerMethodField()
    billed_invoice_number = serializers.SerializerMethodField()
    billed_invoice_status = serializers.SerializerMethodField()
    billed_amount = serializers.SerializerMethodField()
    under_investigation = serializers.SerializerMethodField()
    sanction_until = serializers.SerializerMethodField()
    sanction_open_ended = serializers.SerializerMethodField()

    class Meta:
        model = License
        fields = [
            "id",
            "member",
            "club",
            "license_type",
            "license_type_name",
            "year",
            "start_date",
            "end_date",
            "status",
            "display_status",
            "scheduled_activation_date",
            "can_delete",
            "can_request_cancellation",
            "cancellation_status",
            "billed_invoice_id",
            "billed_invoice_number",
            "billed_invoice_status",
            "billed_amount",
            "under_investigation",
            "sanction_until",
            "sanction_open_ended",
            "issued_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "start_date",
            "end_date",
            "display_status",
            "scheduled_activation_date",
            "can_delete",
            "can_request_cancellation",
            "cancellation_status",
            "billed_invoice_id",
            "billed_invoice_number",
            "billed_invoice_status",
            "billed_amount",
            "under_investigation",
            "sanction_until",
            "sanction_open_ended",
            "created_at",
            "updated_at",
        ]

    def _action_state(self, obj: License) -> dict:
        cached = getattr(obj, "_cancellation_action_state", None)
        if cached is None:
            from .cancellations import license_action_state

            cached = license_action_state(obj)
            obj._cancellation_action_state = cached
        return cached

    def get_can_delete(self, obj: License) -> bool:
        return bool(self._action_state(obj)["can_delete"])

    def get_can_request_cancellation(self, obj: License) -> bool:
        return bool(self._action_state(obj)["can_request_cancellation"])

    def get_cancellation_status(self, obj: License) -> str:
        return str(self._action_state(obj)["cancellation_status"])

    def get_billed_invoice_id(self, obj: License):
        return self._action_state(obj)["billed_invoice_id"]

    def get_billed_invoice_number(self, obj: License) -> str:
        return str(self._action_state(obj)["billed_invoice_number"])

    def get_billed_invoice_status(self, obj: License) -> str:
        return str(self._action_state(obj)["billed_invoice_status"])

    def get_billed_amount(self, obj: License) -> str:
        return str(self._action_state(obj)["billed_amount"])

    def get_display_status(self, obj: License) -> str:
        from .display_status import license_display

        status, _day = license_display(obj)
        return status

    def get_scheduled_activation_date(self, obj: License) -> str | None:
        from .display_status import license_display

        _status, day = license_display(obj)
        return day.isoformat() if day else None

    def get_under_investigation(self, obj: License) -> bool:
        annotated = getattr(obj, "under_investigation", None)
        if annotated is not None:
            return bool(annotated)
        from disciplinary.holds import investigation_open_for_member

        return investigation_open_for_member(obj.member_id)

    def get_sanction_until(self, obj: License) -> str | None:
        from disciplinary.holds import sanction_mark_for_license

        mark = sanction_mark_for_license(obj)
        until = mark.get("until") if mark else None
        return until.isoformat() if until else None

    def get_sanction_open_ended(self, obj: License) -> bool:
        from disciplinary.holds import sanction_mark_for_license

        mark = sanction_mark_for_license(obj)
        return bool(mark and mark.get("open_ended"))

    def validate_license_type(self, value):
        if value.archived_at and (
            self.instance is None or self.instance.license_type_id != value.id
        ):
            raise serializers.ValidationError("This license type is no longer offered.")
        return value

    def validate(self, attrs):
        member = attrs.get("member") or getattr(self.instance, "member", None)
        license_type = attrs.get("license_type") or getattr(self.instance, "license_type", None)
        year = attrs.get("year") or getattr(self.instance, "year", None)
        status_value = attrs.get("status") or getattr(self.instance, "status", License.Status.PENDING)
        if member is None or license_type is None or year is None:
            return attrs
        from disciplinary.holds import refuse_if_hold

        if status_value in {License.Status.PENDING, License.Status.ACTIVE}:
            refuse_if_hold(member)
        if status_value not in {License.Status.PENDING, License.Status.ACTIVE}:
            return attrs
        start = attrs.get("start_date") or getattr(self.instance, "start_date", None)
        end = attrs.get("end_date") or getattr(self.instance, "end_date", None)
        if start is None or end is None:
            start, end = order_period(license_type, year)
        conflict = find_conflicting_licenses(
            member_ids=[member.id],
            license_type=license_type,
            target_year=year,
            period_start=start,
            period_end=end,
            exclude_license_ids=[self.instance.id] if self.instance is not None else None,
        ).first()
        if conflict is not None:
            raise serializers.ValidationError(
                f"{member.first_name} {member.last_name} already has a pending or active "
                f"'{conflict.license_type.name}' license for {conflict.year}."
            )
        return attrs


class OrderItemSerializer(serializers.ModelSerializer):
    license = LicenseSerializer(read_only=True)
    member_id = serializers.SerializerMethodField()
    member_first_name = serializers.SerializerMethodField()
    member_last_name = serializers.SerializerMethodField()
    member_ltf_licenseid = serializers.SerializerMethodField()
    module_purchase = serializers.SerializerMethodField()
    credited = serializers.SerializerMethodField()
    credit_number = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = [
            "id",
            "license",
            "fee_type",
            "description",
            "billing_year",
            "price_snapshot",
            "quantity",
            "active_member_count",
            "minimum_applied",
            "maximum_applied",
            "charged_amount",
            "member_id",
            "member_first_name",
            "member_last_name",
            "member_ltf_licenseid",
            "module_purchase",
            "credited",
            "credit_number",
        ]

    def get_member_id(self, obj: OrderItem):
        return obj.license.member_id if obj.license_id else None

    def get_member_first_name(self, obj: OrderItem):
        return obj.license.member.first_name if obj.license_id else ""

    def get_member_last_name(self, obj: OrderItem):
        return obj.license.member.last_name if obj.license_id else ""

    def get_member_ltf_licenseid(self, obj: OrderItem):
        return obj.license.member.ltf_licenseid if obj.license_id else ""

    def get_module_purchase(self, obj: OrderItem) -> bool:
        order = obj.order
        cached = getattr(order, "_module_purchase_item_ids", None)
        if cached is None:
            from django.db.models import Q

            from .models import ModulePurchase

            cached = set(
                ModulePurchase.objects.filter(
                    Q(order_item__order_id=order.id) | Q(renewal_order_item__order_id=order.id)
                ).values_list("order_item_id", "renewal_order_item_id")
            )
            item_ids = {item_id for pair in cached for item_id in pair if item_id}
            order._module_purchase_item_ids = item_ids
            cached = item_ids
        return obj.id in cached

    def get_credited(self, obj: OrderItem) -> bool:
        line = getattr(obj, "credit_note_line", None)
        if line is not None:
            return True
        from .models import CreditNoteLine

        return CreditNoteLine.objects.filter(order_item_id=obj.id).exists()

    def get_credit_number(self, obj: OrderItem) -> str:
        line = getattr(obj, "credit_note_line", None)
        if line is None:
            from .models import CreditNoteLine

            line = CreditNoteLine.objects.select_related("credit_note").filter(order_item_id=obj.id).first()
        if line is None:
            return ""
        return str(line.credit_note.credit_number)


class RefundSerializer(serializers.ModelSerializer):
    class Meta:
        model = Refund
        fields = [
            "id",
            "amount",
            "currency",
            "method",
            "refunded_on",
            "reference",
            "status",
            "provider",
            "created_at",
        ]
        read_only_fields = fields


class CreditNoteLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = CreditNoteLine
        fields = [
            "id",
            "order_item",
            "license",
            "amount",
            "member_name_snapshot",
            "license_label_snapshot",
        ]


class CreditNoteSerializer(serializers.ModelSerializer):
    has_pdf = serializers.SerializerMethodField()
    cancellation_request_id = serializers.SerializerMethodField()
    lines = CreditNoteLineSerializer(many=True, read_only=True)

    class Meta:
        model = CreditNote
        fields = [
            "id",
            "credit_number",
            "invoice",
            "amount",
            "reason",
            "created_by",
            "created_at",
            "has_pdf",
            "cancellation_request_id",
            "lines",
        ]
        read_only_fields = [
            "credit_number",
            "invoice",
            "created_by",
            "created_at",
            "has_pdf",
            "cancellation_request_id",
            "lines",
        ]

    def get_has_pdf(self, obj: CreditNote) -> bool:
        return bool(obj.pdf_sha256)

    def get_cancellation_request_id(self, obj: CreditNote) -> int | None:
        request = obj.license_cancellation_requests.order_by("id").first()
        return request.id if request is not None else None


class InvoiceSerializer(serializers.ModelSerializer):
    item_quantity = serializers.SerializerMethodField()
    categories = serializers.SerializerMethodField()
    ledger = serializers.CharField(source="order.ledger", read_only=True)
    credited_total = serializers.SerializerMethodField()
    paid_total = serializers.SerializerMethodField()
    refunded_total = serializers.SerializerMethodField()
    refund_due = serializers.SerializerMethodField()
    outstanding = serializers.SerializerMethodField()
    credit_notes = CreditNoteSerializer(many=True, read_only=True)
    refunds = RefundSerializer(many=True, read_only=True)
    payment_methods = serializers.SerializerMethodField()

    class Meta:
        model = Invoice
        fields = [
            "id",
            "invoice_number",
            "order",
            "club",
            "member",
            "ledger",
            "status",
            "currency",
            "subtotal",
            "tax_total",
            "total",
            "credited_total",
            "paid_total",
            "refunded_total",
            "refund_due",
            "outstanding",
            "credit_notes",
            "refunds",
            "stripe_invoice_id",
            "stripe_customer_id",
            "issued_at",
            "paid_at",
            "last_reminded_at",
            "delivery_method",
            "delivered_at",
            "item_quantity",
            "categories",
            "payment_methods",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["invoice_number", "ledger", "categories", "payment_methods", "last_reminded_at", "delivery_method", "delivered_at", "created_at", "updated_at"]

    def get_credited_total(self, obj: Invoice) -> str:
        return f"{obj.credited_total():.2f}"

    def get_paid_total(self, obj: Invoice) -> str:
        return f"{obj.paid_total():.2f}"

    def get_refunded_total(self, obj: Invoice) -> str:
        return f"{obj.refunded_total():.2f}"

    def get_refund_due(self, obj: Invoice) -> str:
        return f"{obj.money_to_return():.2f}"

    def get_outstanding(self, obj: Invoice) -> str:
        return f"{obj.outstanding():.2f}"

    def get_item_quantity(self, obj: Invoice) -> int:
        annotated_value = getattr(obj, "item_quantity", None)
        if annotated_value is not None:
            return int(annotated_value)
        return 0

    def get_categories(self, obj: Invoice) -> list[str]:
        from .document_categories import order_categories

        if not obj.order_id:
            return []
        return order_categories(obj.order)

    def get_payment_methods(self, obj: Invoice) -> list:
        from .payment_channels import invoice_payment_methods

        if not obj.order_id:
            return []
        return invoice_payment_methods(obj)


class InvoiceListSerializer(serializers.ModelSerializer):
    item_quantity = serializers.SerializerMethodField()
    categories = serializers.SerializerMethodField()
    club_name = serializers.CharField(source="club.name", read_only=True)
    ledger = serializers.CharField(source="order.ledger", read_only=True)
    credited_total = serializers.SerializerMethodField()
    paid_total = serializers.SerializerMethodField()
    outstanding = serializers.SerializerMethodField()
    refund_due = serializers.SerializerMethodField()
    credit_note_count = serializers.SerializerMethodField()
    payment_methods = serializers.SerializerMethodField()

    class Meta:
        model = Invoice
        fields = [
            "id",
            "invoice_number",
            "order",
            "club",
            "club_name",
            "member",
            "ledger",
            "status",
            "currency",
            "subtotal",
            "tax_total",
            "total",
            "credited_total",
            "paid_total",
            "outstanding",
            "refund_due",
            "credit_note_count",
            "issued_at",
            "paid_at",
            "last_reminded_at",
            "delivery_method",
            "delivered_at",
            "item_quantity",
            "categories",
            "payment_methods",
            "created_at",
            "updated_at",
        ]

    def get_item_quantity(self, obj: Invoice) -> int:
        annotated_value = getattr(obj, "item_quantity", None)
        if annotated_value is not None:
            return int(annotated_value)
        return 0

    def get_credited_total(self, obj: Invoice) -> str:
        annotated = getattr(obj, "credited_total_amount", None)
        if annotated is not None:
            return f"{annotated:.2f}"
        return f"{obj.credited_total():.2f}"

    def get_paid_total(self, obj: Invoice) -> str:
        annotated = getattr(obj, "paid_total_amount", None)
        if annotated is not None:
            return f"{annotated:.2f}"
        return f"{obj.paid_total():.2f}"

    def get_outstanding(self, obj: Invoice) -> str:
        annotated = getattr(obj, "outstanding_amount", None)
        if annotated is not None:
            remaining = annotated if annotated > Decimal("0.00") else Decimal("0.00")
            return f"{remaining:.2f}"
        return f"{obj.outstanding():.2f}"

    def get_refund_due(self, obj: Invoice) -> str:
        annotated = getattr(obj, "refund_due_amount", None)
        if annotated is not None:
            return f"{annotated:.2f}"
        return f"{obj.money_to_return():.2f}"

    def get_credit_note_count(self, obj: Invoice) -> int:
        annotated = getattr(obj, "credit_note_count", None)
        if annotated is not None:
            return int(annotated)
        return obj.credit_notes.count()

    def get_categories(self, obj: Invoice) -> list[str]:
        from .document_categories import order_categories

        if not obj.order_id:
            return []
        return order_categories(obj.order)

    def get_payment_methods(self, obj: Invoice) -> list:
        from .payment_channels import invoice_payment_methods

        if not obj.order_id:
            return []
        return invoice_payment_methods(obj)


class OrderListSerializer(serializers.ModelSerializer):
    item_quantity = serializers.SerializerMethodField()
    categories = serializers.SerializerMethodField()
    club_name = serializers.CharField(source="club.name", read_only=True)
    stuck_license_reasons = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "id",
            "order_number",
            "club",
            "club_name",
            "member",
            "ledger",
            "status",
            "currency",
            "subtotal",
            "tax_total",
            "total",
            "item_quantity",
            "categories",
            "stuck_license_reasons",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "order_number",
            "ledger",
            "categories",
            "stuck_license_reasons",
            "created_at",
            "updated_at",
        ]

    def get_item_quantity(self, obj: Order) -> int:
        annotated_value = getattr(obj, "item_quantity", None)
        if annotated_value is not None:
            return int(annotated_value)
        return sum(getattr(item, "quantity", 0) for item in obj.items.all())

    def get_categories(self, obj: Order) -> list[str]:
        from .document_categories import order_categories

        return order_categories(obj)

    def get_stuck_license_reasons(self, obj: Order) -> list[dict]:
        request = self.context.get("request")
        issue = ""
        if request is not None:
            issue = (request.query_params.get("issue") or "").strip()
        if issue != "paid_pending_licenses":
            return []
        from .display_status import order_stuck_license_reasons

        return order_stuck_license_reasons(obj)


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    invoice = InvoiceSerializer(read_only=True)
    item_quantity = serializers.SerializerMethodField()
    categories = serializers.SerializerMethodField()
    stuck_license_reasons = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "id",
            "order_number",
            "club",
            "member",
            "ledger",
            "status",
            "currency",
            "subtotal",
            "tax_total",
            "total",
            "stripe_payment_intent_id",
            "stripe_checkout_session_id",
            "item_quantity",
            "created_at",
            "updated_at",
            "categories",
            "items",
            "invoice",
            "stuck_license_reasons",
        ]
        read_only_fields = [
            "order_number",
            "ledger",
            "categories",
            "stuck_license_reasons",
            "created_at",
            "updated_at",
        ]

    def get_categories(self, obj: Order) -> list[str]:
        from .document_categories import order_categories

        return order_categories(obj)

    def get_stuck_license_reasons(self, obj: Order) -> list[dict]:
        from .display_status import order_stuck_license_reasons

        return order_stuck_license_reasons(obj)

    def get_item_quantity(self, obj: Order) -> int:
        annotated_value = getattr(obj, "item_quantity", None)
        if annotated_value is not None:
            return int(annotated_value)
        return sum(getattr(item, "quantity", 0) for item in obj.items.all())


class OrderItemCreateSerializer(serializers.Serializer):
    license_type = serializers.PrimaryKeyRelatedField(queryset=LicenseType.objects.available())
    year = serializers.IntegerField(min_value=2000, max_value=2100)
    price_snapshot = serializers.DecimalField(max_digits=10, decimal_places=2)
    quantity = serializers.IntegerField(min_value=1, default=1)


class OrderCreateSerializer(serializers.Serializer):
    club = serializers.PrimaryKeyRelatedField(queryset=Club.objects.all())
    member = serializers.PrimaryKeyRelatedField(
        queryset=Member.objects.all(), allow_null=True, required=False
    )
    currency = serializers.CharField(max_length=3, default="EUR")
    tax_total = serializers.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    items = OrderItemCreateSerializer(many=True)

    def validate(self, attrs):
        club = attrs.get("club")
        member = attrs.get("member")
        items = attrs.get("items") or []
        if not items:
            raise serializers.ValidationError({"items": "At least one item is required."})
        if member is None:
            raise serializers.ValidationError({"member": "Member is required to create licenses."})
        if member.club_id is None:
            raise serializers.ValidationError(
                {"member": "LTF staff without a club are licensed by the federation, not by a club order."}
            )
        if member.club_id != club.id:
            raise serializers.ValidationError(
                {"member": "Member does not belong to the specified club."}
            )

        item_errors = {}
        for index, item in enumerate(items):
            license_type = item["license_type"]
            try:
                validate_member_license_order(
                    member=member,
                    license_type=license_type,
                    target_year=item["year"],
                )
            except serializers.ValidationError as exc:
                if isinstance(exc.detail, list):
                    item_errors[str(index)] = [str(detail) for detail in exc.detail]
                else:
                    item_errors[str(index)] = [str(exc.detail)]
        if item_errors:
            raise serializers.ValidationError({"items": item_errors})
        seen = []
        for index, item in enumerate(items):
            license_type = item["license_type"]
            start, end = order_period(license_type, item["year"])
            group = (license_type.exclusivity_group or "").strip()
            for previous_type, previous_year, previous_start, previous_end in seen:
                previous_group = (previous_type.exclusivity_group or "").strip()
                same_group = bool(group) and group == previous_group
                same_blank_type = not group and previous_type.id == license_type.id
                overlaps = previous_year == item["year"] or (
                    previous_start <= end and previous_end >= start
                )
                if (same_group or same_blank_type) and overlaps:
                    raise serializers.ValidationError(
                        {
                            "items": (
                                f"{member.first_name} {member.last_name} already has a pending or active "
                                f"'{previous_type.name}' license for {previous_year}."
                            )
                        }
                    )
            seen.append((license_type, item["year"], start, end))
        return attrs

    def create(self, validated_data):
        club = validated_data["club"]
        member = validated_data["member"]
        currency = validated_data.get("currency", "EUR")
        tax_total = validated_data.get("tax_total", Decimal("0.00"))
        items = validated_data["items"]
        request = self.context.get("request")
        actor = request.user if request and request.user.is_authenticated else None

        subtotal = sum(
            (item["price_snapshot"] * item.get("quantity", 1)) for item in items
        )
        total = subtotal + tax_total

        with transaction.atomic():
            from members.services import ensure_ltf_license_id

            ensure_ltf_license_id(member)
            order = Order.objects.create(
                club=club,
                member=member,
                ledger=Order.Ledger.FEDERATION,
                status=Order.Status.PENDING,
                currency=currency,
                subtotal=subtotal,
                tax_total=tax_total,
                total=total,
            )

            created_license_ids = []
            for item in items:
                license_type = item["license_type"]
                license_record = License.objects.create(
                    member=member,
                    club=club,
                    license_type=license_type,
                    year=item["year"],
                    status=License.Status.PENDING,
                )
                log_license_created(
                    license_record,
                    actor=actor,
                    order=order,
                    reason="License created from order item.",
                    metadata={"source": "order.create"},
                )
                created_license_ids.append(license_record.id)
                OrderItem.objects.create(
                    order=order,
                    license=license_record,
                    price_snapshot=item["price_snapshot"],
                    quantity=item.get("quantity", 1),
                )

            invoice = Invoice.objects.create(
                order=order,
                club=club,
                member=member,
                status=Invoice.Status.ISSUED,
                currency=currency,
                subtotal=subtotal,
                tax_total=tax_total,
                total=total,
                issued_at=timezone.now(),
            )

            FinanceAuditLog.objects.create(
                action="order.created",
                message="Order created.",
                actor=actor,
                club=club,
                member=member,
                order=order,
                invoice=invoice,
                metadata={
                    "order_status": order.status,
                    "total": str(order.total),
                },
            )
            FinanceAuditLog.objects.create(
                action="invoice.created",
                message="Invoice created.",
                actor=actor,
                club=club,
                member=member,
                order=order,
                invoice=invoice,
                metadata={
                    "invoice_status": invoice.status,
                    "total": str(invoice.total),
                },
            )
            FinanceAuditLog.objects.create(
                action="licenses.created",
                message="Pending licenses created for order.",
                actor=actor,
                club=club,
                member=member,
                order=order,
                invoice=invoice,
                metadata={
                    "license_ids": created_license_ids,
                    "license_status": License.Status.PENDING,
                },
            )

        from licenses.finance_mail import queue_order_confirmation

        queue_order_confirmation(order.id)
        return order


class ClubOrderBatchSerializer(serializers.Serializer):
    club = serializers.PrimaryKeyRelatedField(queryset=Club.objects.all())
    license_type = serializers.PrimaryKeyRelatedField(queryset=LicenseType.objects.available())
    member_ids = serializers.ListField(
        child=serializers.IntegerField(), min_length=1, allow_empty=False
    )
    year = serializers.IntegerField(min_value=2000, max_value=2100)
    quantity = serializers.IntegerField(min_value=1, default=1)
    tax_total = serializers.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )


class ClubOrderEligibilitySerializer(serializers.Serializer):
    club = serializers.PrimaryKeyRelatedField(queryset=Club.objects.all())
    member_ids = serializers.ListField(
        child=serializers.IntegerField(), min_length=1, allow_empty=False
    )
    year = serializers.IntegerField(min_value=2000, max_value=2100)


class ConfirmPaymentSerializer(serializers.Serializer):
    stripe_payment_intent_id = serializers.CharField(max_length=255, required=False)
    stripe_checkout_session_id = serializers.CharField(max_length=255, required=False)
    stripe_invoice_id = serializers.CharField(max_length=255, required=False)
    stripe_customer_id = serializers.CharField(max_length=255, required=False)
    club_admin_consent_confirmed = serializers.BooleanField(required=False, default=False)
    payment_method = serializers.ChoiceField(
        choices=Payment.Method.choices, required=False
    )
    payment_provider = serializers.ChoiceField(
        choices=[
            choice for choice in Payment.Provider.choices if choice[0] != Payment.Provider.PAYCONIQ
        ],
        required=False,
    )
    payment_reference = serializers.CharField(required=False, allow_blank=True)
    payment_notes = serializers.CharField(required=False, allow_blank=True)
    paid_at = serializers.DateTimeField(required=False)
    card_brand = serializers.CharField(required=False, allow_blank=True)
    card_last4 = serializers.CharField(required=False, allow_blank=True)
    card_exp_month = serializers.IntegerField(required=False)
    card_exp_year = serializers.IntegerField(required=False)


class CheckoutSessionRequestSerializer(serializers.Serializer):
    club_admin_consent_confirmed = serializers.BooleanField(required=False, default=False)


class CheckoutSessionSerializer(serializers.Serializer):
    id = serializers.CharField()
    url = serializers.URLField()


class ConfirmCheckoutSessionSerializer(serializers.Serializer):
    session_id = serializers.CharField(max_length=255)


class ConfirmCheckoutResultSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["paid", "pending", "unpaid"])
    order_id = serializers.IntegerField(allow_null=True)
    invoice_id = serializers.IntegerField(allow_null=True)
    order_status = serializers.CharField(allow_null=True, required=False)
    invoice_status = serializers.CharField(allow_null=True, required=False)
    return_area = serializers.ChoiceField(
        choices=["club", "ltf", "ltf-finance", "member", "ops"],
        allow_blank=True,
        required=False,
    )


class ActivateLicensesSerializer(serializers.Serializer):
    note = serializers.CharField(required=False, allow_blank=True)


def _audit_person_name(user) -> str:
    if not user:
        return ""
    full_name = user.get_full_name().strip()
    return full_name or user.get_username()


def _audit_member_name(member) -> str:
    if not member:
        return ""
    return f"{member.first_name} {member.last_name}".strip()


def _audit_license_label(license_record) -> str:
    if not license_record:
        return ""
    member = getattr(license_record, "member", None)
    name = _audit_member_name(member)
    ltf_id = (getattr(member, "ltf_licenseid", "") or "").strip() if member else ""
    type_name = ""
    license_type = getattr(license_record, "license_type", None)
    if license_type:
        type_name = license_type.name
    year = getattr(license_record, "year", None)
    parts = [part for part in [name, ltf_id, type_name, str(year) if year else ""] if part]
    return " · ".join(parts) if parts else f"License {license_record.id}"


def build_audit_label_maps(logs) -> dict:
    license_ids: set[int] = set()
    fee_ids: set[int] = set()
    for log in logs:
        if getattr(log, "license_id", None):
            license_ids.add(log.license_id)
        metadata = getattr(log, "metadata", None) or {}
        if not isinstance(metadata, dict):
            continue
        for key in (
            "activated_license_ids",
            "deferred_license_ids",
            "outside_validity_license_ids",
            "conflict_license_ids",
        ):
            values = metadata.get(key) or []
            if isinstance(values, list):
                for value in values:
                    try:
                        license_ids.add(int(value))
                    except (TypeError, ValueError):
                        continue
        status_before = metadata.get("license_status_before") or {}
        if isinstance(status_before, dict):
            for key in status_before:
                try:
                    license_ids.add(int(key))
                except (TypeError, ValueError):
                    continue
        fee_values = metadata.get("fee_type_ids") or []
        if isinstance(fee_values, list):
            for value in fee_values:
                try:
                    fee_ids.add(int(value))
                except (TypeError, ValueError):
                    continue
    licenses = License.objects.filter(id__in=license_ids).select_related(
        "member", "license_type"
    )
    fees = ClubFeeType.objects.filter(id__in=fee_ids)
    return {
        "license_labels": {item.id: _audit_license_label(item) for item in licenses},
        "fee_labels": {item.id: item.name for item in fees},
    }


class FinanceAuditLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()
    club_name = serializers.SerializerMethodField()
    member_name = serializers.SerializerMethodField()
    member_ltf_licenseid = serializers.SerializerMethodField()
    order_number = serializers.SerializerMethodField()
    invoice_number = serializers.SerializerMethodField()
    license_label = serializers.SerializerMethodField()
    metadata_display = serializers.SerializerMethodField()

    class Meta:
        model = FinanceAuditLog
        fields = [
            "id",
            "action",
            "message",
            "metadata",
            "metadata_display",
            "actor",
            "actor_name",
            "club",
            "club_name",
            "member",
            "member_name",
            "member_ltf_licenseid",
            "license",
            "license_label",
            "order",
            "order_number",
            "invoice",
            "invoice_number",
            "created_at",
        ]
        read_only_fields = ["created_at"]

    def get_actor_name(self, obj: FinanceAuditLog) -> str | None:
        name = _audit_person_name(obj.actor)
        return name or None

    def get_club_name(self, obj: FinanceAuditLog) -> str | None:
        return obj.club.name if obj.club_id and obj.club else None

    def get_member_name(self, obj: FinanceAuditLog) -> str | None:
        name = _audit_member_name(obj.member)
        return name or None

    def get_member_ltf_licenseid(self, obj: FinanceAuditLog) -> str | None:
        if not obj.member_id or not obj.member:
            return None
        value = (obj.member.ltf_licenseid or "").strip()
        return value or None

    def get_order_number(self, obj: FinanceAuditLog) -> str | None:
        return obj.order.order_number if obj.order_id and obj.order else None

    def get_invoice_number(self, obj: FinanceAuditLog) -> str | None:
        return obj.invoice.invoice_number if obj.invoice_id and obj.invoice else None

    def get_license_label(self, obj: FinanceAuditLog) -> str | None:
        labels = self.context.get("license_labels") or {}
        if obj.license_id and obj.license_id in labels:
            return labels[obj.license_id]
        label = _audit_license_label(obj.license)
        return label or None

    def get_metadata_display(self, obj: FinanceAuditLog) -> list[dict]:
        metadata = obj.metadata or {}
        if not isinstance(metadata, dict) or not metadata:
            return []
        license_labels = self.context.get("license_labels") or {}
        fee_labels = self.context.get("fee_labels") or {}
        rows = []
        for key, value in metadata.items():
            if value in (None, "", [], {}):
                continue
            formatted = self._format_metadata_value(key, value, license_labels, fee_labels)
            if not formatted:
                continue
            rows.append(
                {
                    "key": key,
                    "label": AUDIT_METADATA_LABELS.get(key, key.replace("_", " ").capitalize()),
                    "value": formatted,
                }
            )
        return rows

    def _format_metadata_value(self, key, value, license_labels, fee_labels) -> str:
        if key in {
            "activated_license_ids",
            "deferred_license_ids",
            "outside_validity_license_ids",
            "conflict_license_ids",
        } and isinstance(value, list):
            labels = [
                license_labels.get(int(item), f"#{item}") if str(item).lstrip("-").isdigit() else str(item)
                for item in value
            ]
            return ", ".join(labels)
        if key == "fee_type_ids" and isinstance(value, list):
            labels = [
                fee_labels.get(int(item), f"#{item}") if str(item).lstrip("-").isdigit() else str(item)
                for item in value
            ]
            return ", ".join(labels)
        if key == "license_status_before" and isinstance(value, dict):
            parts = []
            for license_id, status_value in value.items():
                try:
                    parsed_id = int(license_id)
                except (TypeError, ValueError):
                    parsed_id = None
                label = license_labels.get(parsed_id, f"#{license_id}") if parsed_id else str(license_id)
                parts.append(f"{label}: {status_value}")
            return "; ".join(parts)
        if isinstance(value, bool):
            return "Yes" if value else "No"
        if isinstance(value, list):
            return ", ".join(str(item) for item in value)
        if isinstance(value, dict):
            return ", ".join(f"{item_key}: {item_value}" for item_key, item_value in value.items())
        return str(value)


AUDIT_METADATA_LABELS = {
    "activated_license_ids": "Activated licenses",
    "deferred_license_ids": "Deferred licenses",
    "outside_validity_license_ids": "Outside validity",
    "conflict_license_ids": "Conflicting licenses",
    "license_status_before": "License status before",
    "order_status_before": "Order status before",
    "order_status_after": "Order status after",
    "invoice_status_before": "Invoice status before",
    "invoice_status_after": "Invoice status after",
    "billed_on": "Billed on",
    "fee_type_ids": "Club fees",
    "schedule_id": "Billing schedule",
    "total": "Total",
    "source": "Source",
}


class LicensePriceSerializer(serializers.ModelSerializer):
    license_type_name = serializers.CharField(source="license_type.name", read_only=True)

    class Meta:
        model = LicensePrice
        fields = [
            "id",
            "license_type",
            "license_type_name",
            "amount",
            "currency",
            "effective_from",
            "created_by",
            "created_at",
        ]
        read_only_fields = ["created_by", "created_at"]

    def validate_amount(self, value):
        if value < 0:
            raise serializers.ValidationError("Amount cannot be negative.")
        return value

    def validate_license_type(self, value):
        if value.archived_at:
            raise serializers.ValidationError("This license type is no longer offered.")
        return value


class ClubFeePriceSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClubFeePrice
        fields = [
            "id",
            "fee_type",
            "amount",
            "pricing_type",
            "minimum_amount",
            "maximum_amount",
            "currency",
            "effective_from",
            "created_by",
            "created_at",
        ]
        read_only_fields = ["created_by", "created_at"]

    def validate_amount(self, value):
        if value < 0:
            raise serializers.ValidationError("Amount cannot be negative.")
        return value

    def validate_minimum_amount(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError("Minimum fee cannot be negative.")
        return value

    def validate_maximum_amount(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError("Maximum fee cannot be negative.")
        return value

    def validate(self, attrs):
        fee_type = attrs.get("fee_type") or getattr(self.instance, "fee_type", None)
        pricing_type = attrs.get(
            "pricing_type",
            getattr(self.instance, "pricing_type", ClubFeePrice.PricingType.FLAT),
        )
        if "minimum_amount" in attrs:
            minimum_amount = attrs.get("minimum_amount")
        else:
            minimum_amount = getattr(self.instance, "minimum_amount", None)
        if "maximum_amount" in attrs:
            maximum_amount = attrs.get("maximum_amount")
        else:
            maximum_amount = getattr(self.instance, "maximum_amount", None)
        if fee_type is not None and not fee_type.module_id:
            if pricing_type != ClubFeePrice.PricingType.FLAT:
                raise serializers.ValidationError(
                    {"pricing_type": "Only a module fee can use this pricing."}
                )
            if minimum_amount is not None:
                raise serializers.ValidationError(
                    {"minimum_amount": "Only a module fee can have a minimum."}
                )
            if maximum_amount is not None:
                raise serializers.ValidationError(
                    {"maximum_amount": "Only a module fee can have a maximum."}
                )
        if (
            minimum_amount is not None
            and maximum_amount is not None
            and maximum_amount < minimum_amount
        ):
            raise serializers.ValidationError(
                {"maximum_amount": "Maximum must be at least the minimum."}
            )
        return attrs


class ClubFeeTypeSerializer(serializers.ModelSerializer):
    current_amount = serializers.SerializerMethodField()
    current_currency = serializers.SerializerMethodField()
    current_pricing_type = serializers.SerializerMethodField()
    current_minimum_amount = serializers.SerializerMethodField()
    current_maximum_amount = serializers.SerializerMethodField()
    current_effective_from = serializers.SerializerMethodField()
    has_invoices = serializers.SerializerMethodField()
    initial_amount = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False, write_only=True
    )
    initial_currency = serializers.CharField(
        max_length=3, required=False, write_only=True, default="EUR"
    )
    initial_effective_from = serializers.DateField(required=False, write_only=True)
    initial_pricing_type = serializers.ChoiceField(
        choices=ClubFeePrice.PricingType.choices,
        required=False,
        write_only=True,
        default=ClubFeePrice.PricingType.FLAT,
    )
    initial_minimum_amount = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        required=False,
        allow_null=True,
        write_only=True,
    )
    initial_maximum_amount = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        required=False,
        allow_null=True,
        write_only=True,
    )

    class Meta:
        model = ClubFeeType
        fields = [
            "id",
            "name",
            "code",
            "description",
            "cadence",
            "year",
            "module_id",
            "is_active",
            "has_invoices",
            "current_amount",
            "current_currency",
            "current_pricing_type",
            "current_minimum_amount",
            "current_maximum_amount",
            "current_effective_from",
            "initial_amount",
            "initial_currency",
            "initial_effective_from",
            "initial_pricing_type",
            "initial_minimum_amount",
            "initial_maximum_amount",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]
        extra_kwargs = {
            "code": {"required": False, "allow_blank": True},
            "name": {"required": False, "allow_blank": True},
            "module_id": {"required": False, "allow_null": True, "allow_blank": True},
        }

    def _current_price(self, obj: ClubFeeType):
        return ClubFeePrice.get_active_price(fee_type=obj)

    def get_current_amount(self, obj: ClubFeeType):
        price = self._current_price(obj)
        return str(price.amount) if price else None

    def get_current_currency(self, obj: ClubFeeType):
        price = self._current_price(obj)
        return price.currency if price else None

    def get_current_pricing_type(self, obj: ClubFeeType):
        price = self._current_price(obj)
        return price.pricing_type if price else None

    def get_current_minimum_amount(self, obj: ClubFeeType):
        price = self._current_price(obj)
        if price is None or price.minimum_amount is None:
            return None
        return str(price.minimum_amount)

    def get_current_maximum_amount(self, obj: ClubFeeType):
        price = self._current_price(obj)
        if price is None or price.maximum_amount is None:
            return None
        return str(price.maximum_amount)

    def get_current_effective_from(self, obj: ClubFeeType):
        price = self._current_price(obj)
        return price.effective_from.isoformat() if price else None

    def get_has_invoices(self, obj: ClubFeeType):
        annotated = getattr(obj, "invoice_count", None)
        if annotated is not None:
            return annotated > 0
        return obj.order_items.exists()

    def validate_module_id(self, value):
        if not value:
            return None
        from .module_fees import BILLABLE_MODULE_IDS

        if value not in BILLABLE_MODULE_IDS:
            raise serializers.ValidationError("Choose a billable module.")
        return value

    def validate_initial_minimum_amount(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError("Minimum fee cannot be negative.")
        return value

    def validate_initial_maximum_amount(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError("Maximum fee cannot be negative.")
        return value

    def validate(self, attrs):
        from modules.registry import get_spec

        module_id = attrs.get("module_id", getattr(self.instance, "module_id", None))
        if "name" in attrs and isinstance(attrs.get("name"), str):
            attrs["name"] = attrs["name"].strip()
        name = attrs.get("name", getattr(self.instance, "name", ""))
        if not module_id and not str(name or "").strip():
            raise serializers.ValidationError({"name": "Name is required."})
        if module_id:
            clash = ClubFeeType.objects.filter(module_id=module_id)
            if self.instance is not None:
                clash = clash.exclude(pk=self.instance.pk)
            if clash.exists():
                raise serializers.ValidationError({"module_id": "This module already has a fee."})
            if not attrs.get("name") and not getattr(self.instance, "name", ""):
                spec = get_spec(module_id)
                attrs["name"] = spec.label if spec else module_id
            attrs["cadence"] = ClubFeeType.Cadence.ANNUAL
        pricing_type = attrs.get("initial_pricing_type", ClubFeePrice.PricingType.FLAT)
        minimum_amount = attrs.get("initial_minimum_amount")
        maximum_amount = attrs.get("initial_maximum_amount")
        if not module_id:
            if pricing_type != ClubFeePrice.PricingType.FLAT:
                raise serializers.ValidationError(
                    {"initial_pricing_type": "Only a module fee can use this pricing."}
                )
            if minimum_amount is not None:
                raise serializers.ValidationError(
                    {"initial_minimum_amount": "Only a module fee can have a minimum."}
                )
            if maximum_amount is not None:
                raise serializers.ValidationError(
                    {"initial_maximum_amount": "Only a module fee can have a maximum."}
                )
        if (
            minimum_amount is not None
            and maximum_amount is not None
            and maximum_amount < minimum_amount
        ):
            raise serializers.ValidationError(
                {"initial_maximum_amount": "Maximum must be at least the minimum."}
            )
        return attrs

    def _take_initial_price(self, validated_data):
        return {
            "amount": validated_data.pop("initial_amount", None),
            "currency": validated_data.pop("initial_currency", "EUR"),
            "effective_from": validated_data.pop("initial_effective_from", None),
            "pricing_type": validated_data.pop("initial_pricing_type", ClubFeePrice.PricingType.FLAT),
            "minimum_amount": validated_data.pop("initial_minimum_amount", None),
            "maximum_amount": validated_data.pop("initial_maximum_amount", None),
        }

    def _store_initial_price(self, fee_type, price):
        if price["amount"] is None:
            return fee_type
        request = self.context.get("request")
        created_by = getattr(request, "user", None) if request else None
        if created_by is not None and not getattr(created_by, "is_authenticated", False):
            created_by = None
        ClubFeePrice.objects.create(
            fee_type=fee_type,
            amount=price["amount"],
            pricing_type=price["pricing_type"],
            minimum_amount=price["minimum_amount"],
            maximum_amount=price["maximum_amount"],
            currency=price["currency"] or "EUR",
            effective_from=price["effective_from"] or timezone.localdate(),
            created_by=created_by,
        )
        return fee_type

    def create(self, validated_data):
        price = self._take_initial_price(validated_data)
        fee_type = super().create(validated_data)
        return self._store_initial_price(fee_type, price)

    def update(self, instance, validated_data):
        price = self._take_initial_price(validated_data)
        fee_type = super().update(instance, validated_data)
        return self._store_initial_price(fee_type, price)


class ClubFeeBillingScheduleSerializer(serializers.ModelSerializer):
    fee_type_name = serializers.CharField(source="fee_type.name", read_only=True)

    class Meta:
        model = ClubFeeBillingSchedule
        fields = [
            "id",
            "fee_type",
            "fee_type_name",
            "recurrence",
            "next_run_on",
            "end_on",
            "last_run_on",
            "all_active_clubs",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at", "last_run_on"]


class ClubFeeBillingRequestSerializer(serializers.Serializer):
    fee_type_ids = serializers.ListField(child=serializers.IntegerField(), allow_empty=False)
    club_ids = serializers.ListField(child=serializers.IntegerField(), required=False)
    billed_on = serializers.DateField()
    period_year = serializers.IntegerField(required=False, min_value=2000, max_value=2100)
    rebill = serializers.BooleanField(required=False, default=False)
    recurring = serializers.BooleanField(required=False, default=False)
    recurrence = serializers.ChoiceField(
        choices=ClubFeeBillingSchedule.Recurrence.choices,
        required=False,
        allow_null=True,
    )


class LicenseTypeSerializer(serializers.ModelSerializer):
    in_use = serializers.SerializerMethodField()
    initial_price_amount = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False, write_only=True
    )
    initial_price_currency = serializers.CharField(
        max_length=3, required=False, write_only=True, default="EUR"
    )
    initial_price_effective_from = serializers.DateField(required=False, write_only=True)
    # Written with the type. Read back in to_representation so a reload shows the saved policy.
    policy = serializers.JSONField(required=False, write_only=True)

    class Meta:
        model = LicenseType
        fields = [
            "id",
            "name",
            "code",
            "exclusivity_group",
            "in_use",
            "created_at",
            "updated_at",
            "policy",
            "initial_price_amount",
            "initial_price_currency",
            "initial_price_effective_from",
        ]
        read_only_fields = ["code", "created_at", "updated_at"]

    def validate_name(self, value):
        normalized = value.strip()
        if not normalized:
            raise serializers.ValidationError("Name is required.")
        return normalized

    def get_in_use(self, instance):
        licenses = getattr(instance, "license_count", None)
        prices = getattr(instance, "price_count", None)
        if licenses is None or prices is None:
            return instance.is_in_use()
        return licenses > 0 or prices > 0

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["policy"] = self.get_policy(instance)
        return data

    def _save_policy(self, license_type, policy_data):
        policy = get_or_create_license_type_policy(license_type)
        if not policy_data:
            return policy
        serializer = LicenseTypePolicySerializer(
            policy,
            data=policy_data,
            partial=True,
            context=self.context,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return serializer.instance

    def create(self, validated_data):
        initial_price_amount = validated_data.pop("initial_price_amount", None)
        initial_price_currency = validated_data.pop("initial_price_currency", "EUR")
        initial_price_effective_from = validated_data.pop("initial_price_effective_from", None)
        policy_data = validated_data.pop("policy", None)
        name = validated_data["name"]
        code = slugify(name)
        if LicenseType.objects.filter(code=code).exists():
            raise serializers.ValidationError({"name": "A license type with this name already exists."})
        with transaction.atomic():
            license_type = LicenseType.objects.create(name=name, code=code)
            get_or_create_license_type_policy(license_type)
            if policy_data:
                self._save_policy(license_type, policy_data)
                license_type._state.fields_cache.pop("policy", None)
            if initial_price_amount is not None:
                request = self.context.get("request")
                actor = request.user if request and request.user.is_authenticated else None
                LicensePrice.objects.create(
                    license_type=license_type,
                    amount=initial_price_amount,
                    currency=initial_price_currency,
                    effective_from=initial_price_effective_from or timezone.localdate(),
                    created_by=actor,
                )
        return license_type

    def update(self, instance, validated_data):
        policy_data = validated_data.pop("policy", None)
        name = validated_data.get("name", instance.name)
        code = slugify(name)
        if LicenseType.objects.exclude(id=instance.id).filter(code=code).exists():
            raise serializers.ValidationError({"name": "A license type with this name already exists."})
        with transaction.atomic():
            instance.name = name
            instance.code = code
            instance.save()
            if policy_data is not None:
                self._save_policy(instance, policy_data)
                instance._state.fields_cache.pop("policy", None)
            else:
                get_or_create_license_type_policy(instance)
        return instance

    def get_policy(self, obj):
        policy = getattr(obj, "policy", None)
        if policy is None:
            policy = LicenseTypePolicy(license_type=obj)
        return LicenseTypePolicySerializer(policy).data

    def validate_initial_price_amount(self, value):
        if value < 0:
            raise serializers.ValidationError("Initial price cannot be negative.")
        return value


class LicenseTypePolicySerializer(serializers.ModelSerializer):
    class Meta:
        model = LicenseTypePolicy
        fields = [
            "id",
            "license_type",
            "allow_current_year_order",
            "current_start_month",
            "current_start_day",
            "current_end_month",
            "current_end_day",
            "allow_next_year_preorder",
            "next_start_month",
            "next_start_day",
            "next_end_month",
            "next_end_day",
            "validity_mode",
            "duration_years",
            "duration_days",
            "reminders_enabled",
            "reminder_offsets",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]

    def validate(self, attrs):
        instance = getattr(self, "instance", None)

        def resolved(field_name):
            if field_name in attrs:
                return attrs[field_name]
            return getattr(instance, field_name)

        current_start_month = resolved("current_start_month")
        current_start_day = resolved("current_start_day")
        current_end_month = resolved("current_end_month")
        current_end_day = resolved("current_end_day")
        next_start_month = resolved("next_start_month")
        next_start_day = resolved("next_start_day")
        next_end_month = resolved("next_end_month")
        next_end_day = resolved("next_end_day")

        for label, month_value, day_value in [
            ("current_start", current_start_month, current_start_day),
            ("current_end", current_end_month, current_end_day),
            ("next_start", next_start_month, next_start_day),
            ("next_end", next_end_month, next_end_day),
        ]:
            if month_value < 1 or month_value > 12:
                raise serializers.ValidationError({label: "Month must be between 1 and 12."})
            if day_value < 1 or day_value > 31:
                raise serializers.ValidationError({label: "Day must be between 1 and 31."})
            try:
                date(2024, month_value, day_value)
            except ValueError as exc:
                raise serializers.ValidationError({label: f"Invalid month/day: {exc}"}) from exc

        if (current_start_month, current_start_day) > (current_end_month, current_end_day):
            raise serializers.ValidationError(
                {"current_window": "Current-year window start must be before end."}
            )
        if (next_start_month, next_start_day) > (next_end_month, next_end_day):
            raise serializers.ValidationError(
                {"next_window": "Next-year preorder window start must be before end."}
            )

        mode = resolved("validity_mode") or LicenseTypePolicy.ValidityMode.CALENDAR_YEAR
        years = int(resolved("duration_years") or 0)
        days = int(resolved("duration_days") or 0)
        if mode == LicenseTypePolicy.ValidityMode.DURATION and years == 0 and days == 0:
            raise serializers.ValidationError(
                {"duration_days": "Enter a duration in years, days, or both."}
            )
        if years < 0 or days < 0 or days > 366:
            raise serializers.ValidationError(
                {"duration_days": "Days must be between 0 and 366."}
            )
        offsets = resolved("reminder_offsets")
        if offsets is None:
            offsets = []
        if not isinstance(offsets, list):
            raise serializers.ValidationError({"reminder_offsets": "Enter a list of days."})
        if len(offsets) > 5:
            raise serializers.ValidationError({"reminder_offsets": "Use at most five reminders."})
        seen = set()
        for offset in offsets:
            try:
                value = int(offset)
            except (TypeError, ValueError) as exc:
                raise serializers.ValidationError(
                    {"reminder_offsets": "Each reminder must be a whole number of days."}
                ) from exc
            if value < 1 or value > 365 or value in seen:
                raise serializers.ValidationError(
                    {"reminder_offsets": "Use each offset once, between 1 and 365 days."}
                )
            seen.add(value)
        if "reminder_offsets" in attrs:
            attrs["reminder_offsets"] = [int(offset) for offset in offsets]
        if resolved("reminders_enabled") and len(offsets) == 0:
            raise serializers.ValidationError(
                {"reminder_offsets": "Add at least one reminder, or turn reminders off."}
            )
        return attrs

    def update(self, instance, validated_data):
        policy = super().update(instance, validated_data)
        request = self.context.get("request")
        actor = request.user if request and getattr(request.user, "is_authenticated", False) else None
        FinanceAuditLog.objects.create(
            action="license_type.policy_saved",
            message=f"Saved validity and ordering for {policy.license_type.name}.",
            actor=actor,
            metadata={
                "license_type_id": policy.license_type_id,
                "validity_mode": policy.validity_mode,
                "duration_years": policy.duration_years,
                "duration_days": policy.duration_days,
                "reminders_enabled": policy.reminders_enabled,
                "reminder_offsets": policy.reminder_offsets,
            },
        )
        return policy


class PaymentSerializer(serializers.ModelSerializer):
    invoice_number = serializers.CharField(source="invoice.invoice_number", read_only=True)
    order_number = serializers.CharField(source="order.order_number", read_only=True)
    club = serializers.IntegerField(source="order.club_id", read_only=True)
    club_name = serializers.CharField(source="order.club.name", read_only=True)
    ledger = serializers.CharField(source="order.ledger", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id",
            "invoice",
            "invoice_number",
            "order",
            "order_number",
            "club",
            "club_name",
            "ledger",
            "amount",
            "currency",
            "method",
            "provider",
            "status",
            "reference",
            "notes",
            "payconiq_payment_id",
            "payconiq_payment_url",
            "payconiq_status",
            "card_brand",
            "card_last4",
            "card_exp_month",
            "card_exp_year",
            "paid_at",
            "created_by",
            "created_at",
        ]
        read_only_fields = [
            "invoice_number",
            "order_number",
            "club",
            "club_name",
            "ledger",
            "created_at",
        ]


class ExpenseCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ExpenseCategory
        fields = ["id", "name", "code", "club", "sort_order", "is_active", "created_at", "updated_at"]
        read_only_fields = ["code", "club", "created_at", "updated_at"]


class ExpenseSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    category_code = serializers.CharField(source="category.code", read_only=True)
    club_name = serializers.CharField(source="club.name", read_only=True)
    mark_paid = serializers.BooleanField(write_only=True, required=False)
    receipt_url = serializers.SerializerMethodField()

    def get_receipt_url(self, obj: Expense) -> str | None:
        if not obj.receipt:
            return None
        request = self.context.get("request")
        url = obj.receipt.url
        return request.build_absolute_uri(url) if request else url

    class Meta:
        model = Expense
        fields = [
            "id",
            "expense_number",
            "category",
            "category_name",
            "category_code",
            "club",
            "club_name",
            "ledger",
            "description",
            "payee",
            "amount",
            "currency",
            "expense_date",
            "due_date",
            "paid_at",
            "status",
            "payment_method",
            "reference",
            "notes",
            "receipt",
            "receipt_url",
            "mark_paid",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "expense_number",
            "status",
            "ledger",
            "created_by",
            "created_at",
            "updated_at",
        ]

    def validate(self, attrs):
        mark_paid = attrs.get("mark_paid")
        paid_at = attrs.get("paid_at", getattr(self.instance, "paid_at", None) if self.instance else None)
        if mark_paid and not paid_at:
            attrs["paid_at"] = timezone.now()
        return attrs

    def create(self, validated_data):
        mark_paid = validated_data.pop("mark_paid", False)
        paid_at = validated_data.get("paid_at")
        if mark_paid or paid_at:
            validated_data["status"] = Expense.Status.PAID
            validated_data["paid_at"] = paid_at or timezone.now()
        else:
            validated_data["status"] = Expense.Status.RECORDED
            validated_data["paid_at"] = None
        return super().create(validated_data)

    def update(self, instance, validated_data):
        validated_data.pop("mark_paid", None)
        if instance.status == Expense.Status.VOID:
            raise serializers.ValidationError({"status": "Void expenses cannot be edited."})
        if instance.status == Expense.Status.PAID:
            validated_data.pop("paid_at", None)
        else:
            validated_data["paid_at"] = None
            validated_data["status"] = Expense.Status.RECORDED
        return super().update(instance, validated_data)


class IncomeCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = IncomeCategory
        fields = ["id", "name", "code", "club", "sort_order", "is_active", "created_at", "updated_at"]
        read_only_fields = ["code", "club", "created_at", "updated_at"]


class IncomeSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    category_code = serializers.CharField(source="category.code", read_only=True)
    club_name = serializers.CharField(source="club.name", read_only=True)
    receipt_url = serializers.SerializerMethodField()

    def get_receipt_url(self, obj: Income) -> str | None:
        if not obj.receipt:
            return None
        request = self.context.get("request")
        url = obj.receipt.url
        return request.build_absolute_uri(url) if request else url

    class Meta:
        model = Income
        fields = [
            "id",
            "income_number",
            "category",
            "category_name",
            "category_code",
            "club",
            "club_name",
            "ledger",
            "description",
            "payer",
            "amount",
            "currency",
            "income_date",
            "received_at",
            "status",
            "payment_method",
            "reference",
            "notes",
            "receipt",
            "receipt_url",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "income_number",
            "status",
            "ledger",
            "received_at",
            "created_by",
            "created_at",
            "updated_at",
        ]

    def create(self, validated_data):
        validated_data["status"] = Income.Status.RECEIVED
        if not validated_data.get("received_at"):
            validated_data["received_at"] = timezone.now()
        return super().create(validated_data)

    def update(self, instance, validated_data):
        if instance.status == Income.Status.VOID:
            raise serializers.ValidationError({"status": "Void income cannot be edited."})
        return super().update(instance, validated_data)


class FinanceYearOpeningSerializer(serializers.ModelSerializer):
    class Meta:
        model = FinanceYearOpening
        fields = ["id", "year", "opening_cash", "notes", "updated_by", "created_at", "updated_at"]
        read_only_fields = ["updated_by", "created_at", "updated_at"]

    def validate_year(self, value):
        if value < 2000 or value > 2100:
            raise serializers.ValidationError("Enter a valid year.")
        return value


class ClubFinanceYearOpeningSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClubFinanceYearOpening
        fields = ["id", "club", "year", "opening_cash", "notes", "updated_by", "created_at", "updated_at"]
        read_only_fields = ["club", "updated_by", "created_at", "updated_at"]

    def validate_year(self, value):
        if value < 2000 or value > 2100:
            raise serializers.ValidationError("Enter a valid year.")
        return value


class BankStatementLineSerializer(serializers.ModelSerializer):
    match_label = serializers.SerializerMethodField()

    class Meta:
        model = BankStatementLine
        fields = [
            "id",
            "booked_on",
            "amount",
            "direction",
            "description",
            "reference",
            "counterparty",
            "status",
            "match_kind",
            "payment",
            "income",
            "expense",
            "match_label",
            "matched_at",
        ]

    def get_match_label(self, obj: BankStatementLine) -> str:
        if obj.payment_id and obj.payment and obj.payment.invoice_id:
            return obj.payment.invoice.invoice_number
        if obj.income_id and obj.income:
            return obj.income.income_number
        if obj.expense_id and obj.expense:
            return obj.expense.expense_number
        return ""


class BankStatementSerializer(serializers.ModelSerializer):
    lines = BankStatementLineSerializer(many=True, read_only=True)
    club_name = serializers.CharField(source="club.name", read_only=True)

    class Meta:
        model = BankStatement
        fields = [
            "id",
            "statement_number",
            "ledger",
            "club",
            "club_name",
            "period_start",
            "period_end",
            "opening_balance",
            "closing_balance",
            "currency",
            "source_filename",
            "source_format",
            "status",
            "created_at",
            "completed_at",
            "lines",
        ]
        read_only_fields = fields


class BankStatementListSerializer(serializers.ModelSerializer):
    club_name = serializers.CharField(source="club.name", read_only=True)
    unmatched_count = serializers.SerializerMethodField()
    line_count = serializers.SerializerMethodField()

    class Meta:
        model = BankStatement
        fields = [
            "id",
            "statement_number",
            "ledger",
            "club",
            "club_name",
            "period_start",
            "period_end",
            "opening_balance",
            "closing_balance",
            "currency",
            "source_filename",
            "source_format",
            "status",
            "unmatched_count",
            "line_count",
            "created_at",
            "completed_at",
        ]

    def get_unmatched_count(self, obj: BankStatement) -> int:
        annotated = getattr(obj, "unmatched_count", None)
        if annotated is not None:
            return int(annotated)
        return obj.lines.filter(status=BankStatementLine.Status.UNMATCHED).count()

    def get_line_count(self, obj: BankStatement) -> int:
        annotated = getattr(obj, "line_count", None)
        if annotated is not None:
            return int(annotated)
        return obj.lines.count()

