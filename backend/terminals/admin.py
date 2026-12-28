from django.contrib import admin

from .models import Terminal


@admin.register(Terminal)
class TerminalAdmin(admin.ModelAdmin):
    list_display = ("name", "operator", "terminal_type", "is_active")
    list_filter = ("terminal_type", "is_active")
    search_fields = ("name",)
