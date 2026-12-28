from rest_framework import serializers

from .models import (
    ChecklistResult,
    ChecklistTemplate,
    ChecklistTemplateItem,
    CorrectiveAction,
    SafetyChecklistRun,
    SafetyHold,
)


class ChecklistItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChecklistTemplateItem
        fields = ["id", "label", "sequence", "requires_note_on_fail"]
        read_only_fields = ["id"]


class ChecklistTemplateSerializer(serializers.ModelSerializer):
    items = ChecklistItemSerializer(many=True, read_only=True)

    class Meta:
        model = ChecklistTemplate
        fields = ["id", "name", "vessel_type", "is_active", "items", "created_at"]
        read_only_fields = ["id", "items", "created_at"]


class ChecklistResultSerializer(serializers.ModelSerializer):
    item_label = serializers.CharField(source="item.label", read_only=True)

    class Meta:
        model = ChecklistResult
        fields = ["id", "item", "item_label", "passed", "note"]
        read_only_fields = fields


class RunResultEntrySerializer(serializers.Serializer):
    item = serializers.UUIDField()
    passed = serializers.BooleanField()
    note = serializers.CharField(required=False, allow_blank=True)


class RunSerializer(serializers.ModelSerializer):
    results = ChecklistResultSerializer(many=True, read_only=True)

    class Meta:
        model = SafetyChecklistRun
        fields = [
            "id",
            "trip",
            "template",
            "status",
            "performed_by",
            "completed_at",
            "results",
            "created_at",
        ]
        read_only_fields = fields


class HoldSerializer(serializers.ModelSerializer):
    class Meta:
        model = SafetyHold
        fields = [
            "id",
            "trip",
            "reason",
            "raised_by",
            "status",
            "lifted_by",
            "lifted_at",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "trip",
            "raised_by",
            "status",
            "lifted_by",
            "lifted_at",
            "created_at",
        ]


class CorrectiveActionSerializer(serializers.ModelSerializer):
    class Meta:
        model = CorrectiveAction
        fields = [
            "id",
            "trip",
            "result",
            "description",
            "assigned_to",
            "status",
            "due_at",
            "closed_at",
            "created_at",
        ]
        read_only_fields = ["id", "status", "closed_at", "created_at"]
