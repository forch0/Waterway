from rest_framework import serializers

from .models import Terminal


class TerminalSerializer(serializers.ModelSerializer):
    class Meta:
        model = Terminal
        fields = [
            "id",
            "name",
            "terminal_type",
            "address",
            "region",
            "latitude",
            "longitude",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]
