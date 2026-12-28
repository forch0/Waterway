from rest_framework import serializers

from .models import CrewCredential, CrewMember


class CrewMemberSerializer(serializers.ModelSerializer):
    class Meta:
        model = CrewMember
        fields = [
            "id",
            "public_ref",
            "full_name",
            "phone",
            "crew_role",
            "user",
            "status",
            "created_at",
        ]
        read_only_fields = ["id", "public_ref", "created_at"]

    def validate_user(self, user):
        if user is None:
            return user
        from accounts.models import OperatorMembership

        if not OperatorMembership.objects.filter(
            user=user,
            operator=self.context["request"].operator,
            status=OperatorMembership.Status.ACTIVE,
        ).exists():
            raise serializers.ValidationError(
                "Linked user must hold an active membership in this operator."
            )
        return user


class CrewCredentialSerializer(serializers.ModelSerializer):
    class Meta:
        model = CrewCredential
        fields = [
            "id",
            "credential_type",
            "reference_number",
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


class CredentialReviewSerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(choices=["verified", "rejected"])
