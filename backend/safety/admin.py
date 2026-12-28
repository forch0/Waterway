from django.contrib import admin

from .models import (
    ChecklistResult,
    ChecklistTemplate,
    ChecklistTemplateItem,
    CorrectiveAction,
    SafetyChecklistRun,
    SafetyHold,
)


class ItemInline(admin.TabularInline):
    model = ChecklistTemplateItem
    extra = 0


@admin.register(ChecklistTemplate)
class ChecklistTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "operator", "vessel_type", "is_active")
    inlines = [ItemInline]


@admin.register(SafetyChecklistRun)
class RunAdmin(admin.ModelAdmin):
    list_display = ("trip", "operator", "status", "performed_by", "completed_at")
    list_filter = ("status",)


@admin.register(SafetyHold)
class HoldAdmin(admin.ModelAdmin):
    list_display = ("trip", "operator", "reason", "status")
    list_filter = ("status",)


@admin.register(CorrectiveAction)
class CorrectiveActionAdmin(admin.ModelAdmin):
    list_display = ("trip", "operator", "description", "status", "due_at")
    list_filter = ("status",)


@admin.register(ChecklistResult)
class ResultAdmin(admin.ModelAdmin):
    list_display = ("run", "item", "passed")
