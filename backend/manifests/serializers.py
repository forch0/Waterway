"""Serializers for boarding events and manifests."""

from rest_framework import serializers

from .models import BoardingEvent, Manifest


class BoardingScanSerializer(serializers.Serializer):
    qr_payload = serializers.CharField()
    kind = serializers.ChoiceField(
        choices=BoardingEvent.Kind.choices, default=BoardingEvent.Kind.BOARDED
    )
    device_id = serializers.CharField(required=False, allow_blank=True, default="")
    client_event_id = serializers.UUIDField(required=False)
    occurred_at = serializers.DateTimeField(required=False)


class BoardingEventSerializer(serializers.ModelSerializer):
    ticket_ref = serializers.CharField(source="ticket.public_ref", read_only=True)
    passenger_name = serializers.CharField(source="ticket.passenger.full_name", read_only=True)
    scanned_by_email = serializers.EmailField(
        source="scanned_by.email", read_only=True, default=None
    )

    class Meta:
        model = BoardingEvent
        fields = [
            "id",
            "public_ref",
            "ticket_ref",
            "passenger_name",
            "kind",
            "source",
            "scanned_by_email",
            "device_id",
            "occurred_at",
            "created_at",
        ]
        read_only_fields = fields


class ManifestSerializer(serializers.ModelSerializer):
    generated_by_email = serializers.EmailField(
        source="generated_by.email", read_only=True, default=None
    )

    class Meta:
        model = Manifest
        fields = [
            "id",
            "public_ref",
            "trip",
            "version",
            "status",
            "checksum",
            "generated_by_email",
            "revoked_at",
            "revoked_reason",
            "created_at",
        ]
        read_only_fields = fields
