"""Booking endpoints (09 doc).

Two surfaces:
- operator: counter sales, list, cancel — membership-gated
- public: guest checkout + retrieve by unguessable reference — no account
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from audit.services import audit
from core.idempotency import idempotent
from core.permissions import OperatorScopedPermission
from trips.models import Trip

from .models import Booking
from .serializers import (
    BookingCreateSerializer,
    BookingSerializer,
    PublicBookingSerializer,
)
from .services import cancel_booking, create_booking

COUNTER_SELLERS = ("owner", "dispatcher", "agent")


def _domain_errors(fn):
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except DjangoValidationError as exc:
            payload = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            raise ValidationError(payload) from exc

    return wrapper


def _create(request, operator, channel, booked_by=None):
    serializer = BookingCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    trip = get_object_or_404(Trip.objects.for_operator(operator), pk=data["trip"])
    return create_booking(
        operator=operator,
        trip=trip,
        passengers=data["passengers"],
        channel=channel,
        contact_name=data["contact_name"],
        contact_phone=data["contact_phone"],
        booked_by=booked_by,
    )


class BookingListCreateView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = COUNTER_SELLERS
    read_roles = ("owner", "dispatcher", "agent", "crew", "readonly")

    def get(self, request, operator_id):
        bookings = Booking.objects.for_operator(request.operator)
        if trip_id := request.query_params.get("trip"):
            bookings = bookings.filter(trip_id=trip_id)
        if s := request.query_params.get("status"):
            bookings = bookings.filter(status=s)
        return Response({"results": BookingSerializer(bookings[:200], many=True).data})

    @idempotent("booking.create.counter")
    @_domain_errors
    def post(self, request, operator_id):
        booking = _create(request, request.operator, Booking.Channel.COUNTER, request.user)
        audit(
            "booking.created",
            actor=request.user,
            operator=request.operator,
            obj=booking,
            request=request,
            extra={"channel": "counter"},
        )
        return Response(BookingSerializer(booking).data, status=status.HTTP_201_CREATED)


class BookingDetailView(APIView):
    permission_classes = [OperatorScopedPermission]
    read_roles = ()

    def get(self, request, operator_id, pk):
        booking = get_object_or_404(Booking.objects.for_operator(request.operator), pk=pk)
        return Response(BookingSerializer(booking).data)


class BookingCancelView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = ("owner", "dispatcher")

    @_domain_errors
    def post(self, request, operator_id, pk):
        booking = get_object_or_404(Booking.objects.for_operator(request.operator), pk=pk)
        booking = cancel_booking(booking)
        audit(
            "booking.cancelled",
            actor=request.user,
            operator=request.operator,
            obj=booking,
            request=request,
        )
        return Response(BookingSerializer(booking).data)


class PublicBookingCreateView(APIView):
    """Guest checkout — unauthenticated, throttled, idempotent."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "booking"

    @idempotent("booking.create.guest")
    @_domain_errors
    def post(self, request):
        trip_id = request.data.get("trip")
        trip = get_object_or_404(Trip, pk=trip_id)
        booking = _create(request, trip.operator, Booking.Channel.ONLINE)
        return Response(
            PublicBookingSerializer(booking).data,
            status=status.HTTP_201_CREATED,
        )


class PublicBookingDetailView(APIView):
    """Retrieve by unguessable public_ref — the reference is the
    capability (PRD §13)."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "booking"

    def get(self, request, ref):
        booking = get_object_or_404(Booking, public_ref=ref)
        return Response(PublicBookingSerializer(booking).data)
