from __future__ import annotations

from pathlib import Path

from rest_framework import serializers

from .models import (
    DisciplinaryCase,
    DisciplinaryDocument,
    DisciplinaryRegulationVersion,
    DisciplinarySettings,
)


def member_display_name(member) -> str:
    last = (getattr(member, "last_name", "") or "").strip()
    first = (getattr(member, "first_name", "") or "").strip()
    return f"{last} {first}".strip()


class DisciplinarySettingsSerializer(serializers.ModelSerializer):
    current_regulation_id = serializers.IntegerField(read_only=True, allow_null=True)

    class Meta:
        model = DisciplinarySettings
        fields = (
            "defense_days",
            "revocation_ban_days",
            "appeal_days",
            "current_regulation_id",
        )

    def validate_defense_days(self, value: int) -> int:
        return _days(value, "defense_days")

    def validate_revocation_ban_days(self, value: int) -> int:
        return _days(value, "revocation_ban_days")

    def validate_appeal_days(self, value: int) -> int:
        return _days(value, "appeal_days")


def _days(value: int, field: str) -> int:
    if value < 1 or value > 365:
        raise serializers.ValidationError({field: "Enter a number of days from 1 to 365."})
    return value


class RegulationVersionSerializer(serializers.ModelSerializer):
    filename = serializers.SerializerMethodField()

    class Meta:
        model = DisciplinaryRegulationVersion
        fields = (
            "id",
            "version",
            "effective_on",
            "filename",
            "sha256",
            "is_current",
            "created_at",
        )

    def get_filename(self, row: DisciplinaryRegulationVersion) -> str:
        name = Path(row.file.name).name if row.file else ""
        return name


class CaseDocumentSerializer(serializers.ModelSerializer):
    filename = serializers.CharField(source="original_name", read_only=True)

    class Meta:
        model = DisciplinaryDocument
        fields = ("id", "kind", "filename", "sha256", "uploaded_at")


class CaseListSerializer(serializers.ModelSerializer):
    subject_name = serializers.SerializerMethodField()
    subject_club_name = serializers.SerializerMethodField()

    class Meta:
        model = DisciplinaryCase
        fields = (
            "id",
            "kind",
            "status",
            "subject_member",
            "subject_name",
            "subject_club",
            "subject_club_name",
            "proposed_sanction",
            "suspend_immediately",
            "auto_suspend_after_defense",
            "defense_due_on",
            "opened_at",
        )

    def get_subject_name(self, row: DisciplinaryCase) -> str:
        return member_display_name(row.subject_member)

    def get_subject_club_name(self, row: DisciplinaryCase) -> str:
        if row.subject_club_id and row.subject_club:
            return row.subject_club.name
        return ""


class CaseDetailSerializer(CaseListSerializer):
    documents = CaseDocumentSerializer(many=True, read_only=True)
    summary = serializers.CharField(read_only=True)
    decision_reason = serializers.CharField(read_only=True)

    class Meta(CaseListSerializer.Meta):
        fields = CaseListSerializer.Meta.fields + (
            "summary",
            "defense_days",
            "notified_at",
            "defense_closed_at",
            "decided_at",
            "decision",
            "decision_reason",
            "suspension_starts_on",
            "suspension_ends_on",
            "revocation_ban_until",
            "appeal_days",
            "appeal_due_on",
            "appeal_decision",
            "regulation_version",
            "license",
            "documents",
        )
