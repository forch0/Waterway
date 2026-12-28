from django.contrib import admin

from .models import Notification, NotificationTemplate


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("public_ref", "template_code", "channel", "status", "created_at")
    list_filter = ("status", "channel", "template_code")
    readonly_fields = ("created_at", "updated_at", "attempts")


@admin.register(NotificationTemplate)
class NotificationTemplateAdmin(admin.ModelAdmin):
    list_display = ("code", "operator", "channel", "is_active")
    list_filter = ("channel", "is_active")
