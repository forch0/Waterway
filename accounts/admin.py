from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import (
    OperatorMembership,
    PlatformUser,
    StaffInvitation,
    TerminalAssignment,
    User,
)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ("email",)
    list_display = ("email", "first_name", "last_name", "is_staff", "is_active")
    search_fields = ("email", "first_name", "last_name")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Personal", {"fields": ("first_name", "last_name", "phone")}),
        (
            "Permissions",
            {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")},
        ),
        ("Dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = ((None, {"classes": ("wide",), "fields": ("email", "password1", "password2")}),)


@admin.register(PlatformUser)
class PlatformUserAdmin(admin.ModelAdmin):
    list_display = ("user", "role")
    list_filter = ("role",)


@admin.register(OperatorMembership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "operator", "role", "status")
    list_filter = ("role", "status")


@admin.register(TerminalAssignment)
class TerminalAssignmentAdmin(admin.ModelAdmin):
    list_display = ("membership", "terminal")


@admin.register(StaffInvitation)
class InvitationAdmin(admin.ModelAdmin):
    list_display = ("email", "operator", "role", "expires_at", "accepted_at")
    readonly_fields = ("public_ref",)
