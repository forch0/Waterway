from rest_framework import serializers

from .models import Trip, TripCrewAssignment


class TripSerializer(serializers.ModelSerializer):
    crew = serializers.SerializerMethodField()
    readiness = serializers.SerializerMethodField()

    class Meta:
        model = Trip
        fields = [
            "id",
            "public_ref",
            "route",
            "vessel",
            "schedule",
            "departure_at",
            "arrival_est",
            "status",
            "capacity",
            "sales_cutoff_minutes",
            "departed_at",
            "arrived_at",
            "closed_at",
            "cancel_reason",
            "crew",
            "readiness",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "public_ref",
            "status",
            "departed_at",
            "arrived_at",
            "closed_at",
            "crew",
            "readiness",
            "created_at",
        ]

    def get_crew(self, trip) -> list[dict]:
        return [
            {
                "id": a.crew_member_id,
                "name": a.crew_member.full_name,
                "role": a.crew_member.crew_role,
            }
            for a in trip.crew_assignments.select_related("crew_member")
        ]

    def get_readiness(self, trip) -> list[str]:
        return trip.readiness_errors()


class TripCreateSerializer(serializers.Serializer):
    route = serializers.UUIDField()
    vessel = serializers.UUIDField()
    departure_at = serializers.DateTimeField()
    arrival_est = serializers.DateTimeField(required=False)
    capacity = serializers.IntegerField(required=False, min_value=1)
    sales_cutoff_minutes = serializers.IntegerField(default=30, min_value=0)


class TransitionSerializer(serializers.Serializer):
    to = serializers.ChoiceField(choices=Trip.Status.choices)
    reason = serializers.CharField(required=False, allow_blank=True)


class CrewAssignmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = TripCrewAssignment
        fields = ["id", "crew_member", "created_at"]
        read_only_fields = ["id", "created_at"]


class GenerateTripsSerializer(serializers.Serializer):
    start_date = serializers.DateField()
    end_date = serializers.DateField()

    def validate(self, attrs):
        if attrs["end_date"] < attrs["start_date"]:
            raise serializers.ValidationError("end_date must be on or after start_date.")
        if (attrs["end_date"] - attrs["start_date"]).days > 62:
            raise serializers.ValidationError("Generation window limited to 62 days.")
        return attrs
