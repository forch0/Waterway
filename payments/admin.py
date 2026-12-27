from django.contrib import admin

from .models import CashSession, Payment, Refund


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "public_ref",
        "operator",
        "booking",
        "provider",
        "amount_minor",
        "status",
    )
    list_filter = ("provider", "status")
    readonly_fields = ("public_ref", "provider_ref")


@admin.register(Refund)
class RefundAdmin(admin.ModelAdmin):
    list_display = ("public_ref", "operator", "payment", "amount_minor", "status")
    list_filter = ("status",)


@admin.register(CashSession)
class CashSessionAdmin(admin.ModelAdmin):
    list_display = ("agent", "operator", "status", "opened_at", "variance_minor")
    list_filter = ("status",)
