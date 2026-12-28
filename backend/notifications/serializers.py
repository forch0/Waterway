"""Serializers for notification templates and delivery records."""

from rest_framework import serializers

from .models import Notification, NotificationTemplate


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            "id",
            "public_ref",
            "template_code",
            "channel",
            "subject",
            "body",
            "recipient_phone",
            "recipient_email",
            "status",
            "attempts",
            "sent_at",
            "related_object_type",
            "related_object_id",
            "created_at",
        ]
        read_only_fields = fields


class NotificationTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationTemplate
        fields = ["id", "code", "channel", "subject", "body", "is_active", "created_at"]
        read_only_fields = ["id", "created_at"]


class SendTestSerializer(serializers.Serializer):
    code = serializers.SlugField(max_length=64)
    recipient_phone = serializers.CharField(required=False, allow_blank=True, default="")
    recipient_email = serializers.EmailField(required=False, allow_blank=True, default="")
    # field name collides with Serializer.context (the request context) —
    # it's still the right API key; stubs just can't see past it.
    context = serializers.JSONField(required=False, default=dict)  # type: ignore[assignment]
