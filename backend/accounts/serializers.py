"""Serializers for auth, membership and invitation endpoints."""

from django.contrib.auth import authenticate
from rest_framework import serializers

from .models import OperatorMembership, StaffInvitation, TerminalAssignment, User


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    otp = serializers.CharField(required=False, write_only=True)

    def validate(self, attrs):
        request = self.context["request"]
        user = authenticate(request, username=attrs["email"], password=attrs["password"])
        if user is None:
            raise serializers.ValidationError("Invalid credentials.")
        if not user.is_active:
            raise serializers.ValidationError("Account is disabled.")
        attrs["user"] = user
        return attrs


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "phone", "first_name", "last_name", "platform_role"]
        read_only_fields = fields


class MembershipSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    class Meta:
        model = OperatorMembership
        fields = ["id", "user", "role", "status", "created_at"]
        read_only_fields = ["id", "user", "created_at"]


class InvitationCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = StaffInvitation
        fields = ["id", "email", "role", "expires_at", "public_ref"]
        read_only_fields = ["id", "public_ref", "expires_at"]

    def validate_role(self, value):
        if value == OperatorMembership.Role.OWNER:
            raise serializers.ValidationError(
                "Owner accounts are created at onboarding, not invited."
            )
        return value


class InvitationAcceptSerializer(serializers.Serializer):
    first_name = serializers.CharField(required=False, allow_blank=True)
    last_name = serializers.CharField(required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, min_length=8)


class TerminalAssignmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = TerminalAssignment
        fields = ["id", "terminal", "created_at"]
        read_only_fields = ["id", "created_at"]
