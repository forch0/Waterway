"""Serializers for devices and sync batches."""

from rest_framework import serializers

from manifests.models import BoardingEvent

from .models import SyncBatch, SyncDevice


class SyncDeviceSerializer(serializers.ModelSerializer):
    registered_by_email = serializers.EmailField(
        source="registered_by.email", read_only=True, default=None
    )

    class Meta:
        model = SyncDevice
        fields = [
            "id",
            "public_ref",
            "device_key",
            "name",
            "terminal",
            "status",
            "registered_by_email",
            "last_sync_at",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "public_ref",
            "status",
            "registered_by_email",
            "last_sync_at",
            "created_at",
        ]

    def validate_terminal(self, terminal):
        if terminal and terminal.operator_id != self.context["request"].operator.id:
            raise serializers.ValidationError("Terminal belongs to another operator.")
        return terminal


class SyncEventSerializer(serializers.Serializer):
    client_event_id = serializers.UUIDField()
    kind = serializers.ChoiceField(
        choices=BoardingEvent.Kind.choices, default=BoardingEvent.Kind.BOARDED
    )
    qr_payload = serializers.CharField()
    occurred_at = serializers.DateTimeField()


class SyncPushSerializer(serializers.Serializer):
    device_key = serializers.CharField(max_length=128)
    batch_id = serializers.CharField(max_length=64)
    events = SyncEventSerializer(many=True)


class SyncBatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = SyncBatch
        fields = ["id", "batch_id", "status", "results", "received_at"]
        read_only_fields = fields
