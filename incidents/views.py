"""Incident + notice endpoints (13 doc).

Incidents: any member can report; reading and lifecycle transitions are
restricted to owner/dispatcher (PRD §11.3). Notices: owner/dispatcher
manage; the public feed is unauthenticated and never serves expired
notices.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.services import audit
from core.permissions import OperatorScopedPermission
from operators.models import Operator
from trips.models import Trip

from .models import Incident
from .serializers import (
    IncidentReportSerializer,
    IncidentResolveSerializer,
    IncidentSerializer,
    RouteNoticeSerializer,
)
from .services import (
    active_notices,
    dismiss_incident,
    report_incident,
    resolve_incident,
    verify_incident,
)

REPORTERS = ("owner", "dispatcher", "agent")
DISPATCH = ("owner", "dispatcher")


def _domain_errors(fn):
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except DjangoValidationError as exc:
            payload = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            raise ValidationError(payload) from exc

    return wrapper


class IncidentListView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = REPORTERS  # any member may report
    read_roles = DISPATCH  # but only ops reads them back

    def get(self, request, operator_id):
        incidents = Incident.objects.for_operator(request.operator).select_related("trip")
        if s := request.query_params.get("status"):
            incidents = incidents.filter(status=s)
        if s := request.query_params.get("severity"):
            incidents = incidents.filter(severity=s)
        return Response({"results": IncidentSerializer(incidents[:200], many=True).data})

    @_domain_errors
    def post(self, request, operator_id):
        serializer = IncidentReportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        trip = None
        if tid := data.get("trip"):
            trip = get_object_or_404(Trip.objects.for_operator(request.operator), pk=tid)
        incident = report_incident(
            operator=request.operator,
            reported_by=request.user,
            trip=trip,
            category=data["category"],
            severity=data["severity"],
            title=data["title"],
            description=data["description"],
            occurred_at=data.get("occurred_at"),
        )
        audit(
            "incident.reported",
            actor=request.user,
            operator=request.operator,
            obj=incident,
            request=request,
            extra={"severity": incident.severity},
        )
        return Response(IncidentSerializer(incident).data, status=status.HTTP_201_CREATED)


class IncidentDetailView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = DISPATCH
    read_roles = DISPATCH

    def get(self, request, operator_id, pk):
        incident = get_object_or_404(Incident.objects.for_operator(request.operator), pk=pk)
        return Response(IncidentSerializer(incident).data)


def _transition(action):
    class View(APIView):
        permission_classes = [OperatorScopedPermission]
        required_roles = DISPATCH
        read_roles = ()

        @_domain_errors
        def post(self, request, operator_id, pk):
            incident = get_object_or_404(Incident.objects.for_operator(request.operator), pk=pk)
            if action == "verify":
                incident = verify_incident(incident, user=request.user)
                notes = ""
            else:
                serializer = IncidentResolveSerializer(data=request.data)
                serializer.is_valid(raise_exception=True)
                notes = serializer.validated_data.get("notes", "")
                if action == "resolve":
                    incident = resolve_incident(incident, user=request.user, notes=notes)
                else:
                    incident = dismiss_incident(incident, user=request.user, notes=notes)
            audit(
                f"incident.{incident.status}",
                actor=request.user,
                operator=request.operator,
                obj=incident,
                request=request,
                extra={"notes": notes},
            )
            return Response(IncidentSerializer(incident).data)

    return View


IncidentVerifyView = _transition("verify")
IncidentResolveView = _transition("resolve")
IncidentDismissView = _transition("dismiss")


class RouteNoticeListView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = DISPATCH
    read_roles = DISPATCH

    def get(self, request, operator_id):
        notices = active_notices(request.operator, public_only=False)
        return Response({"results": RouteNoticeSerializer(notices[:200], many=True).data})

    def post(self, request, operator_id):
        serializer = RouteNoticeSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        notice = serializer.save(operator=request.operator)
        audit(
            "notice.created",
            actor=request.user,
            operator=request.operator,
            obj=notice,
            request=request,
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class RouteNoticeDetailView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = DISPATCH
    read_roles = DISPATCH

    def _get(self, request, pk):
        from .models import RouteNotice

        return get_object_or_404(RouteNotice.objects.for_operator(request.operator), pk=pk)

    def patch(self, request, operator_id, pk):
        notice = self._get(request, pk)
        serializer = RouteNoticeSerializer(
            notice, data=request.data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        audit(
            "notice.updated",
            actor=request.user,
            operator=request.operator,
            obj=notice,
            request=request,
        )
        return Response(serializer.data)

    def delete(self, request, operator_id, pk):
        notice = self._get(request, pk)
        audit(
            "notice.deleted",
            actor=request.user,
            operator=request.operator,
            obj=notice,
            request=request,
        )
        notice.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PublicNoticeListView(APIView):
    """White-label public feed — unauthenticated, published + unexpired
    only. Keyed by operator id (a public identifier, not a secret)."""

    permission_classes = [AllowAny]

    def get(self, request, operator_id):
        operator = get_object_or_404(Operator, pk=operator_id, status="active")
        return Response(
            {"results": RouteNoticeSerializer(active_notices(operator)[:100], many=True).data}
        )
