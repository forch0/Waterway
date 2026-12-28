from django.contrib import admin

from .models import (
    EscalationContact,
    Operator,
    OperatorBranding,
    OperatorDocument,
    OperatorSetting,
)


class BrandingInline(admin.StackedInline):
    model = OperatorBranding
    extra = 0


class SettingInline(admin.TabularInline):
    model = OperatorSetting
    extra = 0


@admin.register(Operator)
class OperatorAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "status", "currency", "timezone", "created_at")
    list_filter = ("status",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [BrandingInline, SettingInline]


@admin.register(OperatorDocument)
class OperatorDocumentAdmin(admin.ModelAdmin):
    list_display = ("operator", "document_type", "status", "reviewed_at")
    list_filter = ("status", "document_type")


@admin.register(EscalationContact)
class EscalationContactAdmin(admin.ModelAdmin):
    list_display = ("name", "operator", "phone", "priority", "verified_at")
