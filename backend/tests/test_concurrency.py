"""docs/backend/18 — concurrency proof: the capacity invariant holds
under parallel writers, on the real Postgres engine.

``transaction=True`` is required so fixture rows are committed and
worker threads can each open their own connection.
"""

import datetime
import threading

import pytest
from django.core.exceptions import ValidationError
from django.db import connections
from django.utils import timezone

from bookings.models import Booking
from bookings.services import create_booking
from routes.models import FareRule, Route
from terminals.models import Terminal
from trips.services import create_trip
from vessels.models import Vessel


@pytest.mark.django_db(transaction=True)
def test_last_seat_has_exactly_one_winner(operator):
    """5 concurrent agents racing for a 2-seat trip: exactly 2 bookings
    win, ``sold_count`` never exceeds capacity, and every loser gets a
    clean ValidationError — never a 500, never a double-sell."""
    a = Terminal.objects.create(operator=operator, name="Marina")
    b = Terminal.objects.create(operator=operator, name="Ikorodu")
    route = Route.objects.create(
        operator=operator,
        origin=a,
        destination=b,
        name="M-IKD",
        estimated_duration_minutes=45,
    )
    FareRule.objects.create(
        operator=operator,
        route=route,
        passenger_category="adult",
        amount_minor=150000,
        currency="NGN",
        effective_from="2026-01-01",
    )
    vessel = Vessel.objects.create(operator=operator, name="MV Tiny", capacity=2)
    trip = create_trip(
        operator=operator,
        route=route,
        vessel=vessel,
        departure_at=timezone.now() + datetime.timedelta(hours=4),
    )

    gate = threading.Barrier(5)
    results: list[str] = []
    lock = threading.Lock()

    def worker(name):
        try:
            gate.wait()
            create_booking(
                operator=operator,
                trip=trip,
                passengers=[{"full_name": name, "category": "adult"}],
                channel="counter",
                contact_name=name,
                contact_phone="1",
            )
            outcome = "won"
        except ValidationError:
            outcome = "rejected"
        finally:
            connections.close_all()
        with lock:
            results.append(outcome)

    threads = [threading.Thread(target=worker, args=(f"Pax{i}",)) for i in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert results.count("won") == 2
    assert results.count("rejected") == 3

    trip.refresh_from_db()
    assert trip.sold_count == 2
    assert Booking.objects.for_operator(operator).count() == 2
