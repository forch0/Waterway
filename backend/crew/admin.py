from django.contrib import admin

from .models import CrewCredential, CrewMember


class CredentialInline(admin.TabularInline):
    model = CrewCredential
    extra = 0


@admin.register(CrewMember)
class CrewMemberAdmin(admin.ModelAdmin):
    list_display = ("full_name", "operator", "crew_role", "phone", "status")
    list_filter = ("crew_role", "status")
    search_fields = ("full_name", "phone")
    inlines = [CredentialInline]
