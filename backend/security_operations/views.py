"""Monitoring endpoints (12 doc): check-ins (web + SMS), overdue alert
queue, manual scan. Alerts are human-in-the-loop — staff ack/resolve;
nothing here dispatches anything automatically."""

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from audit.services import audit
from core.permissions import OperatorScopedPermission
from trips.models import Trip

from .models import OverdueAlert, TripCheckIn
from .serializers import (
    AlertResolveSerializer,
    CheckInCreateSerializer,
    OverdueAlertSerializer,
    SmsCheckInSerializer,
    TripCheckInSerializer,
)
from .services import (
    acknowledge_alert,
    detect_overdue,
    record_checkin,
    record_sms_checkin,
    resolve_alert,
)

OPS_ROLES = ("owner", "dispatcher")


def _domain_errors(fn):
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except DjangoValidationError as exc:
            payload = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            raise ValidationError(payload) from exc

    return wrapper


class TripCheckInListView(APIView):
    """Web check-in + the trip's check-in history."""

    permission_classes = [OperatorScopedPermission]
    required_roles = OPS_ROLES
    read_roles = OPS_ROLES

    def get(self, request, operator_id, trip_id):
        trip = get_object_or_404(Trip.objects.for_operator(request.operator), pk=trip_id)
        return Response({"results": TripCheckInSerializer(trip.checkins.all(), many=True).data})

    @_domain_errors
    def post(self, request, operator_id, trip_id):
        trip = get_object_or_404(Trip.objects.for_operator(request.operator), pk=trip_id)
        serializer = CheckInCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        checkin = record_checkin(
            operator=request.operator,
            trip=trip,
            kind=data["kind"],
            method=TripCheckIn.Method.WEB,
            reported_by=request.user,
            note=data.get("note", ""),
            occurred_at=data.get("occurred_at"),
        )
        audit(
            f"checkin.{checkin.kind}",
            actor=request.user,
            operator=request.operator,
            obj=checkin,
            request=request,
        )
        return Response(TripCheckInSerializer(checkin).data, status=status.HTTP_201_CREATED)


class SmsCheckInView(APIView):
    """Inbound crew SMS — the sms_code is the capability token (unguessable),
    so no login; throttled hard against guessing."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "booking"

    @_domain_errors
    def post(self, request):
        serializer = SmsCheckInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        parts = serializer.validated_data["body"].split()
        if len(parts) < 2:
            raise ValidationError({"body": "Expected '<KIND> <code>'."})
        verb, code = parts[0].upper(), parts[1]
        kind = {
            "ARRIVED": TripCheckIn.Kind.ARRIVED_SAFE,
            "POSITION": TripCheckIn.Kind.POSITION,
        }.get(verb)
        if kind is None:
            raise ValidationError({"body": f"Unknown verb '{verb}' — use ARRIVED or POSITION."})
        checkin = record_sms_checkin(
            code=code,
            kind=kind,
            phone=serializer.validated_data.get("phone", ""),
            body=serializer.validated_data["body"],
        )
        return Response(
            {"recorded": checkin.public_ref, "kind": checkin.kind},
            status=status.HTTP_201_CREATED,
        )


class OverdueAlertListView(APIView):
    """The escalation queue + manual scan (drills / on-demand)."""

    permission_classes = [OperatorScopedPermission]
    required_roles = OPS_ROLES
    read_roles = OPS_ROLES

    def get(self, request, operator_id):
        alerts = OverdueAlert.objects.for_operator(request.operator).select_related("trip")
        if s := request.query_params.get("status"):
            alerts = alerts.filter(status=s)
        return Response({"results": OverdueAlertSerializer(alerts[:100], many=True).data})

    @_domain_errors
    def post(self, request, operator_id):
        """Manual overdue sweep — same logic beat runs."""
        alerts = [a for a in detect_overdue() if a.operator_id == request.operator.id]
        return Response(
            {"detected": len(alerts), "results": OverdueAlertSerializer(alerts, many=True).data},
            status=status.HTTP_201_CREATED if alerts else status.HTTP_200_OK,
        )


class OverdueAlertAcknowledgeView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = OPS_ROLES
    read_roles = ()

    @_domain_errors
    def post(self, request, operator_id, pk):
        alert = get_object_or_404(OverdueAlert.objects.for_operator(request.operator), pk=pk)
        alert = acknowledge_alert(alert, user=request.user)
        audit(
            "overdue.acknowledged",
            actor=request.user,
            operator=request.operator,
            obj=alert,
            request=request,
        )
        return Response(OverdueAlertSerializer(alert).data)


class OverdueAlertResolveView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = OPS_ROLES
    read_roles = ()

    @_domain_errors
    def post(self, request, operator_id, pk):
        alert = get_object_or_404(OverdueAlert.objects.for_operator(request.operator), pk=pk)
        serializer = AlertResolveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        alert = resolve_alert(
            alert,
            user=request.user,
            resolution=serializer.validated_data["resolution"],
            notes=serializer.validated_data.get("notes", ""),
        )
        audit(
            "overdue.resolved",
            actor=request.user,
            operator=request.operator,
            obj=alert,
            request=request,
            extra={"resolution": alert.resolution},
        )
        return Response(OverdueAlertSerializer(alert).data)
