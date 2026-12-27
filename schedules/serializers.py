from rest_framework import serializers

from .models import ScheduleException, ServiceSchedule


class ServiceScheduleSerializer(serializers.ModelSerializer):
    class Meta:
        model = ServiceSchedule
        fields = [
            "id",
            "public_ref",
            "route",
            "departure_time",
            "days_of_week",
            "effective_from",
            "effective_until",
            "sales_cutoff_minutes",
            "capacity_override",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "public_ref", "created_at"]

    def validate_route(self, route):
        if route.operator_id != self.context["request"].operator.id:
            raise serializers.ValidationError("Route belongs to another operator.")
        return route

    def validate(self, attrs):
        instance = self.instance or ServiceSchedule(operator=self.context["request"].operator)
        for field, value in attrs.items():
            setattr(instance, field, value)
        instance.clean()
        return attrs


class ScheduleExceptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScheduleException
        fields = ["id", "date", "reason", "created_at"]
        read_only_fields = ["id", "created_at"]
