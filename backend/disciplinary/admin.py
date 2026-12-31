from django.contrib import admin

from .models import (
    DisciplinaryAppeal,
    DisciplinaryCase,
    DisciplinaryDefense,
    DisciplinaryDocument,
    DisciplinaryParty,
    DisciplinaryRegulationVersion,
    DisciplinarySettings,
    LicenseHold,
)

admin.site.register(DisciplinarySettings)
admin.site.register(DisciplinaryRegulationVersion)


@admin.register(DisciplinaryCase)
class DisciplinaryCaseAdmin(admin.ModelAdmin):
    list_display = ("id", "kind", "status", "subject_member", "subject_club", "opened_at")
    list_filter = ("kind", "status")
    exclude = ("summary", "decision_reason", "appeal_decision_reason", "lift_reason", "response_token_hash")


@admin.register(DisciplinaryParty)
class DisciplinaryPartyAdmin(admin.ModelAdmin):
    list_display = ("case", "role", "member", "person", "user")


@admin.register(DisciplinaryDocument)
class DisciplinaryDocumentAdmin(admin.ModelAdmin):
    list_display = ("case", "kind", "sha256", "uploaded_at")
    exclude = ("file",)


@admin.register(DisciplinaryDefense)
class DisciplinaryDefenseAdmin(admin.ModelAdmin):
    list_display = ("case", "submitted_at", "on_behalf_of_minor", "recorded_by_ltf")
    exclude = ("text",)


@admin.register(DisciplinaryAppeal)
class DisciplinaryAppealAdmin(admin.ModelAdmin):
    list_display = ("case", "submitted_at", "on_behalf_of_minor", "recorded_by_ltf")
    exclude = ("text",)


@admin.register(LicenseHold)
class LicenseHoldAdmin(admin.ModelAdmin):
    list_display = ("member", "license", "case", "kind", "starts_on", "ends_on", "lifted_at")
