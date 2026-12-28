"""Serializers for the audit log surface."""

from rest_framework import serializers

from audit.models import AuditEvent


class AuditEventSerializer(serializers.ModelSerializer):
    actor_email = serializers.EmailField(source="actor.email", read_only=True, default=None)

    class Meta:
        model = AuditEvent
        fields = [
            "id",
            "action",
            "actor_email",
            "object_type",
            "object_id",
            "metadata",
            "request_id",
            "ip",
            "created_at",
        ]
        read_only_fields = fields
