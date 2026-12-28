"""Serializers for incidents and route notices."""

from rest_framework import serializers

from .models import Incident, RouteNotice


class IncidentSerializer(serializers.ModelSerializer):
    trip_ref = serializers.CharField(source="trip.public_ref", read_only=True, default=None)
    reported_by_email = serializers.EmailField(
        source="reported_by.email", read_only=True, default=None
    )
    verified_by_email = serializers.EmailField(
        source="verified_by.email", read_only=True, default=None
    )

    class Meta:
        model = Incident
        fields = [
            "id",
            "public_ref",
            "trip",
            "trip_ref",
            "category",
            "severity",
            "title",
            "description",
            "occurred_at",
            "status",
            "reported_by_email",
            "verified_by_email",
            "verified_at",
            "resolved_at",
            "resolution_notes",
            "restricted",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "public_ref",
            "status",
            "reported_by_email",
            "verified_by_email",
            "verified_at",
            "resolved_at",
            "resolution_notes",
            "created_at",
        ]


class IncidentReportSerializer(serializers.Serializer):
    trip = serializers.UUIDField(required=False)
    category = serializers.CharField(max_length=64)
    severity = serializers.ChoiceField(choices=Incident.Severity.choices)
    title = serializers.CharField(max_length=255)
    description = serializers.CharField()
    occurred_at = serializers.DateTimeField(required=False)


class IncidentResolveSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class RouteNoticeSerializer(serializers.ModelSerializer):
    is_expired = serializers.BooleanField(read_only=True)

    class Meta:
        model = RouteNotice
        fields = [
            "id",
            "public_ref",
            "route",
            "terminal",
            "title",
            "body",
            "severity",
            "is_published",
            "expires_at",
            "is_expired",
            "created_at",
        ]
        read_only_fields = ["id", "public_ref", "is_expired", "created_at"]

    def validate(self, attrs):
        route = attrs.get("route")
        terminal = attrs.get("terminal")
        operator = self.context["request"].operator
        for name, obj in (("route", route), ("terminal", terminal)):
            if obj is not None and obj.operator_id != operator.id:
                raise serializers.ValidationError(
                    {name: f"{name.capitalize()} belongs to another operator."}
                )
        return attrs
