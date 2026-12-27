from rest_framework import serializers

from .models import Vessel, VesselDefect, VesselDocument


class VesselSerializer(serializers.ModelSerializer):
    is_dispatchable = serializers.BooleanField(read_only=True)

    class Meta:
        model = Vessel
        fields = [
            "id",
            "public_ref",
            "name",
            "registration_number",
            "vessel_type",
            "capacity",
            "home_terminal",
            "status",
            "is_dispatchable",
            "created_at",
        ]
        read_only_fields = ["id", "public_ref", "is_dispatchable", "created_at"]

    def validate_home_terminal(self, terminal):
        if terminal and terminal.operator_id != self.context["request"].operator.id:
            raise serializers.ValidationError("Terminal belongs to another operator.")
        return terminal


class VesselDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = VesselDocument
        fields = [
            "id",
            "document_type",
            "file",
            "expires_at",
            "status",
            "reviewed_by",
            "reviewed_at",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "status",
            "reviewed_by",
            "reviewed_at",
            "created_at",
        ]


class VesselDocumentReviewSerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(choices=["verified", "rejected"])


class VesselDefectSerializer(serializers.ModelSerializer):
    class Meta:
        model = VesselDefect
        fields = [
            "id",
            "description",
            "severity",
            "status",
            "resolved_at",
            "resolution_notes",
            "reported_by",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "status",
            "resolved_at",
            "reported_by",
            "created_at",
        ]


class DefectResolveSerializer(serializers.Serializer):
    resolution_notes = serializers.CharField(required=False, allow_blank=True)
