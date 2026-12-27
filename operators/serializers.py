"""Serializers for operator configuration surface (04 doc)."""

from rest_framework import serializers

from .models import (
    EscalationContact,
    Operator,
    OperatorBranding,
    OperatorDocument,
    OperatorSetting,
)


class OperatorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Operator
        fields = [
            "id",
            "name",
            "slug",
            "registration_number",
            "contact_email",
            "contact_phone",
            "status",
            "timezone",
            "currency",
            "created_at",
        ]
        read_only_fields = ["id", "slug", "status", "created_at"]


class OperatorCreateSerializer(serializers.ModelSerializer):
    """Platform-side operator onboarding."""

    class Meta:
        model = Operator
        fields = [
            "name",
            "slug",
            "registration_number",
            "contact_email",
            "contact_phone",
            "timezone",
            "currency",
        ]


class DocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = OperatorDocument
        fields = [
            "id",
            "document_type",
            "file",
            "status",
            "notes",
            "expires_at",
            "uploaded_by",
            "reviewed_by",
            "reviewed_at",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "status",
            "uploaded_by",
            "reviewed_by",
            "reviewed_at",
            "created_at",
        ]


class DocumentReviewSerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(choices=["verified", "rejected"])
    notes = serializers.CharField(required=False, allow_blank=True)


class BrandingSerializer(serializers.ModelSerializer):
    class Meta:
        model = OperatorBranding
        fields = [
            "display_name",
            "logo",
            "primary_color",
            "secondary_color",
            "custom_domain",
            "support_email",
            "support_phone",
        ]


class SettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = OperatorSetting
        fields = ["key", "value"]


class EscalationContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = EscalationContact
        fields = [
            "id",
            "name",
            "phone",
            "email",
            "priority",
            "verified_at",
            "created_at",
        ]
        read_only_fields = ["id", "verified_at", "created_at"]
