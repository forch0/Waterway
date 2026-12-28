from django.contrib import admin

from .models import IdempotencyKey, ReferenceData


@admin.register(ReferenceData)
class ReferenceDataAdmin(admin.ModelAdmin):
    list_display = ("kind", "code", "label", "jurisdiction", "is_active")
    list_filter = ("kind", "jurisdiction", "is_active")
    search_fields = ("code", "label")


@admin.register(IdempotencyKey)
class IdempotencyKeyAdmin(admin.ModelAdmin):
    list_display = ("scope", "key", "response_status", "created_at")
    search_fields = ("scope", "key")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
