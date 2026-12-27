from rest_framework import serializers

from .models import Booking, PassengerRecord, Ticket


class PassengerInputSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=255)
    phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    category = serializers.CharField(max_length=64, default="adult")
    emergency_contact_name = serializers.CharField(required=False, allow_blank=True)
    emergency_contact_phone = serializers.CharField(required=False, allow_blank=True)


class BookingCreateSerializer(serializers.Serializer):
    trip = serializers.UUIDField()
    contact_name = serializers.CharField(max_length=255)
    contact_phone = serializers.CharField(max_length=32)
    passengers = PassengerInputSerializer(many=True)


class PassengerSerializer(serializers.ModelSerializer):
    class Meta:
        model = PassengerRecord
        fields = [
            "id",
            "full_name",
            "phone",
            "category",
            "emergency_contact_name",
            "emergency_contact_phone",
        ]


class TicketSerializer(serializers.ModelSerializer):
    passenger = PassengerSerializer(read_only=True)

    class Meta:
        model = Ticket
        fields = [
            "id",
            "public_ref",
            "passenger",
            "fare_minor",
            "currency",
            "status",
            "qr_payload",
            "boarded_at",
            "created_at",
        ]
        read_only_fields = fields


class BookingSerializer(serializers.ModelSerializer):
    passengers = PassengerSerializer(many=True, read_only=True)
    tickets = TicketSerializer(many=True, read_only=True)

    class Meta:
        model = Booking
        fields = [
            "id",
            "public_ref",
            "trip",
            "channel",
            "status",
            "contact_name",
            "contact_phone",
            "total_minor",
            "currency",
            "passengers",
            "tickets",
            "created_at",
        ]
        read_only_fields = fields


class PublicBookingSerializer(serializers.ModelSerializer):
    """Guest-facing view — minimal PII, no internal fields."""

    tickets = TicketSerializer(many=True, read_only=True)

    class Meta:
        model = Booking
        fields = [
            "public_ref",
            "trip",
            "status",
            "total_minor",
            "currency",
            "tickets",
            "created_at",
        ]
        read_only_fields = fields
