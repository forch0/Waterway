"""Auth, membership, invitation and platform-admin endpoints (03 doc)."""

import datetime

from django.contrib.auth import login, logout
from django.db import transaction
from django.utils import timezone
from django_otp.plugins.otp_totp.models import TOTPDevice
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from audit.services import audit
from core.permissions import OperatorScopedPermission

from .models import (
    OperatorMembership,
    PlatformUser,
    StaffInvitation,
    TerminalAssignment,
    User,
)
from .permissions import IsPlatformRole, RequireSudo
from .serializers import (
    InvitationAcceptSerializer,
    InvitationCreateSerializer,
    LoginSerializer,
    MembershipSerializer,
    TerminalAssignmentSerializer,
    UserSerializer,
)
from .services import grant_sudo, has_confirmed_totp, requires_mfa, sudo_active

OWNER = OperatorMembership.Role.OWNER


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]

        if has_confirmed_totp(user):
            otp = serializer.validated_data.get("otp")
            if not otp:
                return self._mfa_error("mfa_required", "One-time passcode required.")
            device = TOTPDevice.objects.filter(user=user, confirmed=True).first()
            if device is None or not device.verify_token(otp):
                return self._mfa_error("mfa_invalid", "Invalid one-time passcode.")

        login(request, user)
        audit("auth.login", actor=user, request=request)
        return MeView().get(request)

    @staticmethod
    def _mfa_error(code, message):
        return Response(
            {"error": {"code": code, "message": message, "details": {}}},
            status=status.HTTP_401_UNAUTHORIZED,
        )


class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        memberships = (
            OperatorMembership.objects.filter(user=user)
            .select_related("operator")
            .exclude(status=OperatorMembership.Status.SUSPENDED)
        )
        return Response(
            {
                "user": UserSerializer(user).data,
                "memberships": [
                    {
                        "operator_id": m.operator_id,
                        "operator_slug": m.operator.slug,
                        "role": m.role,
                        "status": m.status,
                    }
                    for m in memberships
                ],
                "mfa_enrolled": has_confirmed_totp(user),
                "mfa_required": requires_mfa(user),
                "sudo_active": sudo_active(request),
            }
        )


class ConfirmView(APIView):
    """Re-authentication → short sudo window for sensitive operations."""

    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        password = request.data.get("password", "")
        if not request.user.check_password(password):
            return Response(
                {
                    "error": {
                        "code": "reauth_failed",
                        "message": "Password confirmation failed.",
                        "details": {},
                    }
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        grant_sudo(request)
        return Response({"sudo_until": request.session["sudo_until"]})


class MFAEnrollView(APIView):
    """Create (or fetch) an unconfirmed TOTP device → provisioning URI."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        if has_confirmed_totp(request.user):
            return Response({"detail": "MFA already enrolled."}, status=status.HTTP_400_BAD_REQUEST)
        device, _ = TOTPDevice.objects.get_or_create(
            user=request.user, name="default", defaults={"confirmed": False}
        )
        return Response({"provisioning_uri": device.config_url})


class MFAVerifyView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        token = request.data.get("token", "")
        device = TOTPDevice.objects.filter(user=request.user, confirmed=False).first()
        if device is None:
            return Response(
                {"detail": "No pending TOTP enrolment."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not device.verify_token(token):
            return Response({"detail": "Invalid token."}, status=status.HTTP_400_BAD_REQUEST)
        device.confirmed = True
        device.save(update_fields=["confirmed"])
        audit("auth.mfa_enrolled", actor=request.user, request=request)
        return Response({"mfa_enrolled": True})


class MFADisableView(APIView):
    permission_classes = [IsAuthenticated, RequireSudo]

    def post(self, request):
        TOTPDevice.objects.filter(user=request.user).delete()
        audit("auth.mfa_disabled", actor=request.user, request=request)
        return Response({"mfa_enrolled": False})


class MembershipListView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = (OWNER,)

    def get(self, request, operator_id):
        memberships = OperatorMembership.objects.for_operator(request.operator).select_related(
            "user"
        )
        return Response({"results": MembershipSerializer(memberships, many=True).data})

    def post(self, request, operator_id):
        """Send a staff invitation."""
        serializer = InvitationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invitation = serializer.save(
            operator=request.operator,
            invited_by=request.user,
            expires_at=timezone.now() + datetime.timedelta(days=7),
        )
        audit(
            "membership.invited",
            actor=request.user,
            operator=request.operator,
            obj=invitation,
            request=request,
            extra={"email": invitation.email, "role": invitation.role},
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class MembershipDetailView(APIView):
    permission_classes = [IsAuthenticated, RequireSudo, OperatorScopedPermission]
    required_roles = (OWNER,)

    def get_object(self, request, pk):
        from rest_framework.generics import get_object_or_404

        return get_object_or_404(OperatorMembership.objects.for_operator(request.operator), pk=pk)

    def patch(self, request, operator_id, pk):
        membership = self.get_object(request, pk)
        serializer = MembershipSerializer(membership, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        audit(
            "membership.updated",
            actor=request.user,
            operator=request.operator,
            obj=membership,
            request=request,
            extra=serializer.validated_data,
        )
        return Response(serializer.data)


class TerminalAssignmentView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = (OWNER,)

    def post(self, request, operator_id, pk):
        from rest_framework.generics import get_object_or_404

        membership = get_object_or_404(
            OperatorMembership.objects.for_operator(request.operator), pk=pk
        )
        serializer = TerminalAssignmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        terminal = serializer.validated_data["terminal"]
        if terminal.operator_id != request.operator.id:
            return Response(
                {
                    "error": {
                        "code": "cross_tenant",
                        "message": "Terminal belongs to another operator.",
                        "details": {},
                    }
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        assignment = TerminalAssignment.objects.create(
            operator=request.operator, membership=membership, terminal=terminal
        )
        return Response(
            TerminalAssignmentSerializer(assignment).data,
            status=status.HTTP_201_CREATED,
        )


class InvitationAcceptView(APIView):
    """Accept an invitation by public_ref token → creates/activates account."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    @transaction.atomic
    def post(self, request, token):
        from rest_framework.generics import get_object_or_404

        invitation = get_object_or_404(StaffInvitation, public_ref=token)
        if invitation.is_accepted:
            return Response(
                {"detail": "Invitation already accepted."},
                status=status.HTTP_409_CONFLICT,
            )
        if invitation.is_expired:
            return Response({"detail": "Invitation expired."}, status=status.HTTP_410_GONE)

        serializer = InvitationAcceptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user, created = User.objects.get_or_create(email=invitation.email)
        if created:
            user.set_password(serializer.validated_data["password"])
        user.first_name = serializer.validated_data.get("first_name", user.first_name)
        user.last_name = serializer.validated_data.get("last_name", user.last_name)
        user.save()

        OperatorMembership.objects.update_or_create(
            operator=invitation.operator,
            user=user,
            defaults={
                "role": invitation.role,
                "status": OperatorMembership.Status.ACTIVE,
            },
        )
        invitation.accepted_at = timezone.now()
        invitation.save(update_fields=["accepted_at"])
        audit(
            "membership.invitation_accepted",
            actor=user,
            operator=invitation.operator,
            obj=invitation,
            request=request,
        )
        return Response(status=status.HTTP_201_CREATED)


class PlatformUserListView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformRole]

    def get(self, request):
        users = User.objects.filter(is_staff=False).select_related("platform_profile")
        return Response({"results": UserSerializer(users, many=True).data})

    def post(self, request):
        """Create platform staff (support / ops_admin)."""
        email = request.data.get("email")
        role = request.data.get("role", PlatformUser.Role.SUPPORT)
        password = request.data.get("password")
        if role not in PlatformUser.Role.values:
            return Response({"detail": "Invalid role."}, status=status.HTTP_400_BAD_REQUEST)
        user = User.objects.create_user(email=email, password=password)
        PlatformUser.objects.create(user=user, role=role)
        audit("platform.user_created", actor=request.user, obj=user, request=request)
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)
