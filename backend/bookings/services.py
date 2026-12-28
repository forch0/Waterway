"""Booking orchestration (09 doc).

Capacity rule: ``Trip.sold_count`` is bumped inside the booking
transaction under ``select_for_update``; the ``sold_count <= capacity``
check constraint is the concurrency backstop — two simultaneous sales of
the last seat cannot both succeed (FR-06).
"""

import datetime
import zoneinfo

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from routes.models import FareRule
from trips.models import Trip

from .models import Booking, PassengerRecord, Ticket
from .signing import sign_ticket_payload

SELLABLE_STATUSES = (Trip.Status.SCHEDULED, Trip.Status.BOARDING)


def sales_deadline(trip: Trip):
    return trip.departure_at - datetime.timedelta(minutes=trip.sales_cutoff_minutes)


def resolve_fare(trip: Trip, category: str) -> FareRule | None:
    """Active fare rule for the route/category on the departure date —
    in the operator's configured timezone."""
    trip_date = trip.departure_at.astimezone(zoneinfo.ZoneInfo(trip.operator.timezone)).date()
    return (
        FareRule.objects.filter(
            route=trip.route,
            passenger_category=category,
            is_active=True,
            effective_from__lte=trip_date,
        )
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gte=trip_date))
        .order_by("-effective_from")
        .first()
    )


@transaction.atomic
def create_booking(
    *,
    operator,
    trip: Trip,
    passengers: list[dict],
    channel: str,
    contact_name: str,
    contact_phone: str,
    booked_by=None,
) -> Booking:
    if trip.operator_id != operator.id:
        raise ValidationError("Trip belongs to another operator.")
    if trip.status not in SELLABLE_STATUSES:
        raise ValidationError(f"Trip is not open for sale ({trip.status}).")
    if timezone.now() >= sales_deadline(trip):
        raise ValidationError("Sales have closed for this departure.")
    if not passengers:
        raise ValidationError("At least one passenger is required.")

    trip = Trip.objects.select_for_update().get(pk=trip.pk)
    if trip.sold_count + len(passengers) > trip.capacity:
        raise ValidationError("Not enough seats remaining.")

    booking = Booking.objects.create(
        operator=operator,
        trip=trip,
        channel=channel,
        booked_by=booked_by,
        contact_name=contact_name,
        contact_phone=contact_phone,
        currency=operator.currency,
    )

    total = 0
    for entry in passengers:
        passenger = PassengerRecord.objects.create(
            operator=operator,
            booking=booking,
            full_name=entry["full_name"],
            phone=entry.get("phone", ""),
            category=entry.get("category", "adult"),
            emergency_contact_name=entry.get("emergency_contact_name", ""),
            emergency_contact_phone=entry.get("emergency_contact_phone", ""),
        )
        fare = resolve_fare(trip, passenger.category)
        fare_minor = fare.amount_minor if fare else 0
        total += fare_minor
        ticket = Ticket.objects.create(
            operator=operator,
            booking=booking,
            passenger=passenger,
            trip=trip,
            fare_minor=fare_minor,
            currency=operator.currency,
        )
        ticket.qr_payload = sign_ticket_payload(ticket)
        ticket.save(update_fields=["qr_payload"])

    booking.total_minor = total
    booking.save(update_fields=["total_minor", "updated_at"])

    trip.sold_count += len(passengers)
    trip.save(update_fields=["sold_count", "updated_at"])
    return booking


@transaction.atomic
def confirm_booking(booking: Booking) -> Booking:
    """Mark a pending booking paid+confirmed (called by payments, 10).

    Fires the ``booking_confirmed`` notification to the booking contact —
    delivery failure never breaks confirmation (side-effect only)."""
    if booking.status != Booking.Status.PENDING:
        raise ValidationError(f"Cannot confirm a {booking.status} booking.")
    booking.status = Booking.Status.CONFIRMED
    booking.save(update_fields=["status", "updated_at"])
    try:
        from notifications.services import notify

        notify(
            operator=booking.operator,
            code="booking_confirmed",
            context={
                "booking_ref": booking.public_ref,
                "departure": booking.trip.departure_at.isoformat(),
                "tickets": str(booking.tickets.count()),
            },
            recipient_phone=booking.contact_phone,
            related=booking,
        )
    except Exception:
        import logging

        logging.getLogger(__name__).exception("booking_confirmed notify failed")
    return booking


@transaction.atomic
def cancel_booking(booking: Booking) -> Booking:
    """Cancel a booking: void tickets, release held capacity."""
    if booking.status == Booking.Status.CANCELLED:
        raise ValidationError("Booking already cancelled.")
    booking.status = Booking.Status.CANCELLED
    booking.save(update_fields=["status", "updated_at"])
    booking.tickets.filter(status=Ticket.Status.ISSUED).update(status=Ticket.Status.VOID)
    Trip.objects.filter(pk=booking.trip_id).update(
        sold_count=F("sold_count") - booking.tickets.count()
    )
    return booking
