from rest_framework import serializers

from .models import FareRule, Route


class RouteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Route
        fields = [
            "id",
            "public_ref",
            "origin",
            "destination",
            "name",
            "distance_km",
            "estimated_duration_minutes",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "public_ref", "created_at"]

    def validate(self, attrs):
        operator = self.context["request"].operator
        for field in ("origin", "destination"):
            terminal = attrs.get(field)
            if terminal and terminal.operator_id != operator.id:
                raise serializers.ValidationError({field: "Terminal belongs to another operator."})
        origin = attrs.get("origin", getattr(self.instance, "origin", None))
        destination = attrs.get("destination", getattr(self.instance, "destination", None))
        if origin and destination and origin == destination:
            raise serializers.ValidationError("Origin and destination must differ.")
        if origin and destination:
            duplicate = Route.objects.filter(
                operator=operator, origin=origin, destination=destination
            )
            if self.instance:
                duplicate = duplicate.exclude(pk=self.instance.pk)
            if duplicate.exists():
                raise serializers.ValidationError("A route already connects these terminals.")
        return attrs


class FareRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = FareRule
        fields = [
            "id",
            "passenger_category",
            "amount_minor",
            "currency",
            "effective_from",
            "effective_to",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs):
        instance = self.instance or FareRule(route=self.context["route"])
        for field, value in attrs.items():
            setattr(instance, field, value)
        instance.clean()
        return attrs
