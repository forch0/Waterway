from rest_framework import serializers

from .models import CashSession, Payment, Refund


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = [
            "id",
            "public_ref",
            "booking",
            "provider",
            "amount_minor",
            "currency",
            "status",
            "provider_ref",
            "cash_session",
            "confirmed_at",
            "created_at",
        ]
        read_only_fields = fields


class PaymentCreateSerializer(serializers.Serializer):
    provider = serializers.CharField(max_length=64)


class RefundSerializer(serializers.ModelSerializer):
    class Meta:
        model = Refund
        fields = [
            "id",
            "public_ref",
            "payment",
            "booking",
            "amount_minor",
            "reason",
            "status",
            "requested_by",
            "approved_by",
            "processed_at",
            "created_at",
        ]
        read_only_fields = fields


class RefundCreateSerializer(serializers.Serializer):
    amount_minor = serializers.IntegerField(min_value=1)
    reason = serializers.CharField(required=False, allow_blank=True)


class CashSessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = CashSession
        fields = [
            "id",
            "agent",
            "terminal",
            "status",
            "opened_at",
            "closed_at",
            "opening_float_minor",
            "declared_closing_minor",
            "expected_closing_minor",
            "variance_minor",
        ]
        read_only_fields = [
            "id",
            "status",
            "opened_at",
            "closed_at",
            "expected_closing_minor",
            "variance_minor",
        ]


class CashSessionOpenSerializer(serializers.Serializer):
    terminal = serializers.UUIDField(required=False)
    opening_float_minor = serializers.IntegerField(default=0, min_value=0)


class CashSessionCloseSerializer(serializers.Serializer):
    declared_closing_minor = serializers.IntegerField(min_value=0)
