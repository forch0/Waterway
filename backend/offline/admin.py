from django.contrib import admin

from .models import SyncBatch, SyncDevice


@admin.register(SyncDevice)
class SyncDeviceAdmin(admin.ModelAdmin):
    list_display = ("name", "device_key", "operator", "status", "last_sync_at")
    list_filter = ("status",)
    search_fields = ("device_key", "name")
    readonly_fields = ("created_at", "updated_at")


@admin.register(SyncBatch)
class SyncBatchAdmin(admin.ModelAdmin):
    list_display = ("device", "batch_id", "status", "received_at")
    list_filter = ("status",)
    readonly_fields = ("results",)
