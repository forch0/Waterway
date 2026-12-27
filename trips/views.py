"""Trip endpoints (07 doc): CRUD, state transitions, crew assignment,
schedule materialisation."""

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.services import audit
from core.permissions import OperatorScopedPermission
from crew.models import CrewMember
from routes.models import Route
from schedules.models import ServiceSchedule
from vessels.models import Vessel

from .models import Trip, TripCrewAssignment
from .serializers import (
    CrewAssignmentSerializer,
    GenerateTripsSerializer,
    TransitionSerializer,
    TripCreateSerializer,
    TripSerializer,
)
from .services import assign_crew, create_trip, generate_trips, transition

WRITERS = ("owner", "dispatcher")
TRANSITION_ACTORS = ("owner", "dispatcher", "crew")


def scoped_trip(request, pk):
    return get_object_or_404(Trip.objects.for_operator(request.operator), pk=pk)


def _domain_errors(fn):
    """Convert domain ValidationError into DRF 400s."""

    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except DjangoValidationError as exc:
            payload = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            raise ValidationError(payload) from exc

    return wrapper


class TripListView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def get(self, request, operator_id):
        trips = Trip.objects.for_operator(request.operator).select_related("route", "vessel")
        for param, lookup in (
            ("status", "status"),
            ("date", "departure_at__date"),
            ("route", "route_id"),
        ):
            if value := request.query_params.get(param):
                trips = trips.filter(**{lookup: value})
        return Response(
            {"results": TripSerializer(trips[:200], many=True, context={"request": request}).data}
        )

    @_domain_errors
    def post(self, request, operator_id):
        serializer = TripCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        route = get_object_or_404(Route.objects.for_operator(request.operator), pk=data["route"])
        vessel = get_object_or_404(Vessel.objects.for_operator(request.operator), pk=data["vessel"])
        trip = create_trip(
            operator=request.operator,
            route=route,
            vessel=vessel,
            departure_at=data["departure_at"],
            arrival_est=data.get("arrival_est"),
            capacity=data.get("capacity"),
            sales_cutoff_minutes=data["sales_cutoff_minutes"],
        )
        audit(
            "trip.created",
            actor=request.user,
            operator=request.operator,
            obj=trip,
            request=request,
        )
        return Response(
            TripSerializer(trip, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class TripDetailView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def get(self, request, operator_id, pk):
        return Response(TripSerializer(scoped_trip(request, pk), context={"request": request}).data)


class TripTransitionView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = TRANSITION_ACTORS
    read_roles = ()

    @_domain_errors
    def post(self, request, operator_id, pk):
        trip = scoped_trip(request, pk)
        serializer = TransitionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        to = serializer.validated_data["to"]
        transition(
            trip,
            to,
            actor=request.user,
            reason=serializer.validated_data.get("reason", ""),
        )
        audit(
            f"trip.{to}",
            actor=request.user,
            operator=request.operator,
            obj=trip,
            request=request,
            extra={"reason": serializer.validated_data.get("reason", "")},
        )
        return Response(TripSerializer(trip, context={"request": request}).data)


class TripCrewAssignmentView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    @_domain_errors
    def post(self, request, operator_id, pk):
        trip = scoped_trip(request, pk)
        if trip.status in (
            Trip.Status.DEPARTED,
            Trip.Status.ARRIVED,
            Trip.Status.CLOSED,
            Trip.Status.CANCELLED,
        ):
            raise ValidationError("Crew can't be changed once the trip has departed.")
        crew_id = request.data.get("crew_member")
        member = get_object_or_404(CrewMember.objects.for_operator(request.operator), pk=crew_id)
        assignment = assign_crew(trip, member, actor=request.user)
        audit(
            "trip.crew_assigned",
            actor=request.user,
            operator=request.operator,
            obj=assignment,
            request=request,
        )
        return Response(
            CrewAssignmentSerializer(assignment).data,
            status=status.HTTP_201_CREATED,
        )

    def delete(self, request, operator_id, pk):
        trip = scoped_trip(request, pk)
        crew_id = request.data.get("crew_member")
        deleted, _ = TripCrewAssignment.objects.filter(trip=trip, crew_member_id=crew_id).delete()
        if not deleted:
            raise ValidationError("Assignment not found.")
        return Response(status=status.HTTP_204_NO_CONTENT)


class ScheduleGenerateTripsView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    @_domain_errors
    def post(self, request, operator_id, schedule_id):
        schedule = get_object_or_404(
            ServiceSchedule.objects.for_operator(request.operator),
            pk=schedule_id,
        )
        serializer = GenerateTripsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        trips = generate_trips(
            schedule,
            serializer.validated_data["start_date"],
            serializer.validated_data["end_date"],
        )
        audit(
            "trip.generated",
            actor=request.user,
            operator=request.operator,
            obj=schedule,
            request=request,
            extra={"count": len(trips)},
        )
        return Response(
            {
                "created": len(trips),
                "results": TripSerializer(trips, many=True, context={"request": request}).data,
            },
            status=status.HTTP_201_CREATED,
        )
