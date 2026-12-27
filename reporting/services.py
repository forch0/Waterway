"""Reporting queries (16 doc) — computed, never materialised; the source
of truth is always the domain tables."""

import datetime

from django.db.models import Count, Sum
from django.utils import timezone

from bookings.models import Booking, Ticket
from incidents.models import Incident
from manifests.models import BoardingEvent
from payments.models import Payment
from security_operations.models import OverdueAlert, TripCheckIn
from trips.models import Trip


def operations_summary(operator, date_from=None, date_to=None) -> dict:
    """Operator dashboard: trips by status, sales, boarding, alerts,
    incidents over a window — default 30 days back to 7 ahead, so
    upcoming departures are visible too."""
    date_to = date_to or (timezone.now() + datetime.timedelta(days=7))
    date_from = date_from or (date_to - datetime.timedelta(days=37))

    trips = Trip.objects.for_operator(operator).filter(departure_at__range=(date_from, date_to))
    bookings = Booking.objects.for_operator(operator).filter(created_at__range=(date_from, date_to))
    payments = Payment.objects.for_operator(operator).filter(
        created_at__range=(date_from, date_to),
        status__in=(
            Payment.Status.SUCCEEDED,
            Payment.Status.PARTIALLY_REFUNDED,
            Payment.Status.REFUNDED,
        ),
    )
    return {
        "window": {"from": date_from.isoformat(), "to": date_to.isoformat()},
        "trips": {
            "total": trips.count(),
            "by_status": {
                row["status"]: row["n"] for row in trips.values("status").annotate(n=Count("id"))
            },
        },
        "bookings": {
            "total": bookings.count(),
            "confirmed": bookings.filter(status=Booking.Status.CONFIRMED).count(),
            "cancelled": bookings.filter(status=Booking.Status.CANCELLED).count(),
            "tickets_sold": Ticket.objects.for_operator(operator)
            .filter(booking__in=bookings, status__in=(Ticket.Status.ISSUED, Ticket.Status.BOARDED))
            .count(),
        },
        "revenue_minor": payments.aggregate(t=Sum("amount_minor"))["t"] or 0,
        "boardings": BoardingEvent.objects.for_operator(operator)
        .filter(occurred_at__range=(date_from, date_to), kind="boarded")
        .count(),
        "overdue_alerts": OverdueAlert.objects.for_operator(operator)
        .filter(created_at__range=(date_from, date_to))
        .count(),
        "incidents": {
            "total": Incident.objects.for_operator(operator)
            .filter(created_at__range=(date_from, date_to))
            .count(),
            "open": Incident.objects.for_operator(operator)
            .filter(created_at__range=(date_from, date_to), status="reported")
            .count(),
        },
    }


def trip_closeout(trip) -> dict:
    """Everything about one trip — the closeout dossier (PRD §7.5: a
    closed trip has a verifiable record)."""
    tickets = Ticket.objects.for_operator(trip.operator).filter(trip=trip)
    manifest = trip.manifests.filter(status="current").first()
    return {
        "trip": {
            "id": str(trip.id),
            "ref": trip.public_ref,
            "status": trip.status,
            "departure_at": trip.departure_at.isoformat(),
            "departed_at": trip.departed_at.isoformat() if trip.departed_at else None,
            "arrived_at": trip.arrived_at.isoformat() if trip.arrived_at else None,
            "closed_at": trip.closed_at.isoformat() if trip.closed_at else None,
        },
        "capacity": trip.capacity,
        "sold": trip.sold_count,
        "boarded": tickets.filter(status=Ticket.Status.BOARDED).count(),
        "revenue_minor": (
            Payment.objects.for_operator(trip.operator)
            .filter(booking__trip=trip, status=Payment.Status.SUCCEEDED)
            .aggregate(t=Sum("amount_minor"))["t"]
            or 0
        ),
        "checkins": TripCheckIn.objects.for_operator(trip.operator).filter(trip=trip).count(),
        "overdue_alerts": trip.overdue_alerts.count(),
        "incidents": trip.incidents.count(),
        "manifest_version": manifest.version if manifest else None,
        "manifest_checksum": manifest.checksum if manifest else None,
    }
