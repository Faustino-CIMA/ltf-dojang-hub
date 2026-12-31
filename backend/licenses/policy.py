from __future__ import annotations

from datetime import date, datetime, time, timedelta

from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers

from members.models import Member

from .models import License, LicenseType, LicenseTypePolicy
from .validity import add_duration


def _window_includes(order_date: date, *, start_month: int, start_day: int, end_month: int, end_day: int) -> bool:
    try:
        start_date = date(order_date.year, start_month, start_day)
        end_date = date(order_date.year, end_month, end_day)
    except ValueError as exc:
        raise serializers.ValidationError(f"Invalid policy date configuration: {exc}") from exc

    if start_date > end_date:
        raise serializers.ValidationError(
            "Invalid policy window configuration. Start date must be before end date."
        )
    return start_date <= order_date <= end_date


def get_or_create_license_type_policy(license_type: LicenseType) -> LicenseTypePolicy:
    policy, _ = LicenseTypePolicy.objects.get_or_create(license_type=license_type)
    return policy


def _safe_window_date(year: int, month: int, day: int) -> date:
    try:
        return date(year, month, day)
    except ValueError:
        if month == 12:
            return date(year, 12, 31)
        return date(year, month + 1, 1) - timedelta(days=1)


def _local_start_datetime(day: date) -> datetime:
    naive = datetime.combine(day, time.min)
    current_tz = timezone.get_current_timezone()
    if timezone.is_naive(naive):
        return timezone.make_aware(naive, current_tz)
    return naive


def describe_license_order_availability(
    *,
    policy: LicenseTypePolicy,
    target_year: int,
    order_date: date,
    reason_codes: set[str] | None = None,
    next_price_effective_from: date | None = None,
) -> dict[str, str | bool | None]:
    """Return the configured window and the next time this type can be ordered."""
    reasons = set(reason_codes or [])
    current_year = order_date.year
    enabled = False
    window_start: date | None = None
    window_end: date | None = None

    if target_year == current_year:
        enabled = bool(policy.allow_current_year_order)
        window_start = _safe_window_date(
            current_year, policy.current_start_month, policy.current_start_day
        )
        window_end = _safe_window_date(
            current_year, policy.current_end_month, policy.current_end_day
        )
    elif target_year == current_year + 1:
        enabled = bool(policy.allow_next_year_preorder)
        window_start = _safe_window_date(
            current_year, policy.next_start_month, policy.next_start_day
        )
        window_end = _safe_window_date(
            current_year, policy.next_end_month, policy.next_end_day
        )

    is_open = bool(
        enabled and window_start and window_end and window_start <= order_date <= window_end
    )
    opens_at: datetime | None = None
    if enabled and window_start and window_end and not is_open:
        if order_date < window_start:
            opens_at = _local_start_datetime(window_start)
        elif order_date > window_end:
            next_cycle_start = _safe_window_date(
                window_start.year + 1, window_start.month, window_start.day
            )
            opens_at = _local_start_datetime(next_cycle_start)

    if "no_active_price" in reasons and next_price_effective_from:
        if next_price_effective_from > order_date:
            price_opens_at = _local_start_datetime(next_price_effective_from)
            if opens_at is None or price_opens_at > opens_at:
                opens_at = price_opens_at

    if reasons and reasons <= {"duplicate_pending_or_active"}:
        opens_at = None
    if reasons & {"current_year_disabled", "next_year_disabled"}:
        opens_at = None

    return {
        "enabled": enabled,
        "is_open": is_open,
        "window_start": window_start.isoformat() if window_start else None,
        "window_end": window_end.isoformat() if window_end else None,
        "opens_at": opens_at.isoformat() if opens_at else None,
    }


def order_period(license_type: LicenseType, target_year: int, order_date: date | None = None) -> tuple[date, date]:
    policy = get_or_create_license_type_policy(license_type)
    if policy.validity_mode == LicenseTypePolicy.ValidityMode.DURATION:
        start = order_date or timezone.localdate()
        end = add_duration(start, policy.duration_years, policy.duration_days)
        return start, end
    return date(target_year, 1, 1), date(target_year, 12, 31)


def license_status_blocks_overlap(status: str | None) -> bool:
    value = (status or License.Status.PENDING).strip().lower()
    return value in {License.Status.PENDING, License.Status.ACTIVE, License.Status.SUSPENDED}


def license_types_conflict(left: LicenseType, right: LicenseType) -> bool:
    """True when two types cannot both be pending or active in the same period."""
    group = (left.exclusivity_group or "").strip()
    if group:
        return group == (right.exclusivity_group or "").strip()
    return left.pk == right.pk


def license_periods_conflict(
    *,
    left_year: int,
    left_start: date,
    left_end: date,
    right_year: int,
    right_start: date,
    right_end: date,
) -> bool:
    return left_year == right_year or (left_start <= right_end and left_end >= right_start)


def proposed_licenses_conflict(
    *,
    left_type: LicenseType,
    left_year: int,
    left_start: date,
    left_end: date,
    right_type: LicenseType,
    right_year: int,
    right_start: date,
    right_end: date,
) -> bool:
    same_rule = license_types_conflict(left_type, right_type) or license_types_conflict(
        right_type, left_type
    )
    return same_rule and license_periods_conflict(
        left_year=left_year,
        left_start=left_start,
        left_end=left_end,
        right_year=right_year,
        right_start=right_start,
        right_end=right_end,
    )


def find_conflicting_licenses(
    *,
    member_ids,
    license_type: LicenseType,
    target_year: int,
    period_start: date | None = None,
    period_end: date | None = None,
    exclude_license_ids=None,
):
    """Pending or active licenses that block this type, including archived types."""
    if period_start is None or period_end is None:
        period_start, period_end = order_period(license_type, target_year)
    queryset = License.objects.filter(
        member_id__in=list(member_ids),
        status__in=[License.Status.PENDING, License.Status.ACTIVE, License.Status.SUSPENDED],
    ).select_related("license_type")
    if exclude_license_ids:
        queryset = queryset.exclude(id__in=list(exclude_license_ids))
    group = (license_type.exclusivity_group or "").strip()
    if group:
        queryset = queryset.filter(exclusivity_group=group)
    else:
        queryset = queryset.filter(license_type=license_type)
    return queryset.filter(
        Q(year=target_year) | Q(start_date__lte=period_end, end_date__gte=period_start)
    )


def conflict_message(member: Member, conflict: License) -> str:
    status_word = "active" if conflict.status == License.Status.ACTIVE else "pending"
    return (
        f"{member.first_name} {member.last_name} already has a pending or active "
        f"'{conflict.license_type.name}' license for {conflict.year} ({status_word})."
    )


def validate_member_license_order(
    *,
    member: Member,
    license_type: LicenseType,
    target_year: int,
    order_date: date | None = None,
    policy: LicenseTypePolicy | None = None,
    duplicate_exists: bool | None = None,
    conflict: License | None = None,
) -> LicenseTypePolicy:
    order_date = order_date or timezone.localdate()
    current_year = order_date.year
    policy = policy or get_or_create_license_type_policy(license_type)

    from disciplinary.holds import refuse_if_hold

    refuse_if_hold(member, order_date)

    if target_year not in [current_year, current_year + 1]:
        raise serializers.ValidationError(
            "Only current-year and next-year license orders are allowed."
        )

    if target_year == current_year:
        if not policy.allow_current_year_order:
            raise serializers.ValidationError(
                f"Ordering current-year licenses is disabled for '{license_type.name}'."
            )
        if not _window_includes(
            order_date,
            start_month=policy.current_start_month,
            start_day=policy.current_start_day,
            end_month=policy.current_end_month,
            end_day=policy.current_end_day,
        ):
            raise serializers.ValidationError(
                f"Ordering window is closed for current-year '{license_type.name}' licenses."
            )
    else:
        if not policy.allow_next_year_preorder:
            raise serializers.ValidationError(
                f"Pre-ordering next-year licenses is disabled for '{license_type.name}'."
            )
        if not _window_includes(
            order_date,
            start_month=policy.next_start_month,
            start_day=policy.next_start_day,
            end_month=policy.next_end_month,
            end_day=policy.next_end_day,
        ):
            raise serializers.ValidationError(
                f"Pre-order window is closed for next-year '{license_type.name}' licenses."
            )

    if conflict is None and duplicate_exists is None:
        conflict = find_conflicting_licenses(
            member_ids=[member.id],
            license_type=license_type,
            target_year=target_year,
            period_start=order_period(license_type, target_year, order_date)[0],
            period_end=order_period(license_type, target_year, order_date)[1],
        ).first()
        duplicate_exists = conflict is not None
    if duplicate_exists:
        if conflict is not None:
            raise serializers.ValidationError(conflict_message(member, conflict))
        raise serializers.ValidationError(
            f"{member.first_name} {member.last_name} already has a pending or active "
            f"'{license_type.name}' license for {target_year}."
        )

    return policy
