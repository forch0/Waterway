"""Reporting + audit endpoints (16 doc)."""

from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.models import AuditEvent
from core.permissions import OperatorScopedPermission
from trips.models import Trip

from .serializers import AuditEventSerializer
from .services import operations_summary, trip_closeout

MANAGERS = ("owner", "dispatcher")


def _parse_dt(value):
    if not value:
        return None
    try:
        from django.utils.dateparse import parse_datetime

        return parse_datetime(value)
    except ValueError:
        raise ValidationError({"date": f"Invalid datetime '{value}'."}) from None


class OperationsSummaryView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = MANAGERS
    read_roles = MANAGERS

    def get(self, request, operator_id):
        summary = operations_summary(
            request.operator,
            date_from=_parse_dt(request.query_params.get("from")),
            date_to=_parse_dt(request.query_params.get("to")),
        )
        return Response(summary)


class TripCloseoutView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = MANAGERS
    read_roles = MANAGERS

    def get(self, request, operator_id, trip_id):
        trip = get_object_or_404(Trip.objects.for_operator(request.operator), pk=trip_id)
        return Response(trip_closeout(trip))


class AuditLogView(APIView):
    """Queryable audit trail — owner/dispatcher only (PRD §11.3)."""

    permission_classes = [OperatorScopedPermission]
    required_roles = MANAGERS
    read_roles = MANAGERS

    def get(self, request, operator_id):
        events = AuditEvent.objects.filter(operator=request.operator).select_related("actor")
        for param, lookup in (
            ("action", "action"),
            ("object_type", "object_type"),
            ("actor", "actor_id"),
        ):
            if value := request.query_params.get(param):
                events = events.filter(**{lookup: value})
        return Response({"results": AuditEventSerializer(events[:500], many=True).data})
