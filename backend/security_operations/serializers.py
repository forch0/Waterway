"""Serializers for check-ins and overdue alerts."""

from rest_framework import serializers

from .models import OverdueAlert, TripCheckIn


class TripCheckInSerializer(serializers.ModelSerializer):
    crew_member_name = serializers.CharField(
        source="assignment.crew_member.full_name", read_only=True, default=None
    )
    reported_by_email = serializers.EmailField(
        source="reported_by.email", read_only=True, default=None
    )

    class Meta:
        model = TripCheckIn
        fields = [
            "id",
            "public_ref",
            "trip",
            "kind",
            "method",
            "crew_member_name",
            "reported_by_email",
            "reported_phone",
            "note",
            "occurred_at",
            "created_at",
        ]
        read_only_fields = fields


class CheckInCreateSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=TripCheckIn.Kind.choices)
    note = serializers.CharField(required=False, allow_blank=True, default="")
    occurred_at = serializers.DateTimeField(required=False)


class SmsCheckInSerializer(serializers.Serializer):
    """Inbound crew SMS — ``body`` like ``ARRIVED 8F2A1B3C``."""

    body = serializers.CharField()
    phone = serializers.CharField(required=False, allow_blank=True, default="")


class OverdueAlertSerializer(serializers.ModelSerializer):
    trip_ref = serializers.CharField(source="trip.public_ref", read_only=True)
    acknowledged_by_email = serializers.EmailField(
        source="acknowledged_by.email", read_only=True, default=None
    )
    resolved_by_email = serializers.EmailField(
        source="resolved_by.email", read_only=True, default=None
    )

    class Meta:
        model = OverdueAlert
        fields = [
            "id",
            "public_ref",
            "trip",
            "trip_ref",
            "status",
            "acknowledged_by_email",
            "acknowledged_at",
            "resolved_by_email",
            "resolved_at",
            "resolution",
            "notes",
            "created_at",
        ]
        read_only_fields = fields


class AlertResolveSerializer(serializers.Serializer):
    resolution = serializers.ChoiceField(choices=OverdueAlert.Resolution.choices)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
