"""docs/backend/09 — bookings: guest checkout, capacity safety,
idempotent creation, signed ticket payloads, cancellation."""

import datetime

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from bookings.models import Booking
from bookings.services import create_booking
from bookings.signing import verify_ticket_payload
from routes.models import FareRule, Route
from terminals.models import Terminal
from tests.conftest import confirmed_totp, login
from trips.services import create_trip
from vessels.models import Vessel


@pytest.fixture
def setup(operator):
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
    FareRule.objects.create(
        operator=operator,
        route=route,
        passenger_category="child",
        amount_minor=75000,
        currency="NGN",
        effective_from="2026-01-01",
    )
    vessel = Vessel.objects.create(operator=operator, name="MV A", capacity=3)
    trip = create_trip(
        operator=operator,
        route=route,
        vessel=vessel,
        departure_at=timezone.now() + datetime.timedelta(hours=4),
    )
    return {"route": route, "vessel": vessel, "trip": trip}


def agent_login(api, member):
    user, _ = member("agent", email="agent-bk@test.dev")
    login(api, user.email)
    return user


PAX = [
    {"full_name": "Ada Lovelace", "category": "adult"},
    {"full_name": "Kid One", "category": "child"},
]


# --- counter + guest sales ----------------------------------------------------


@pytest.mark.django_db
def test_counter_booking_multi_passenger(api, operator, setup, member):
    agent_login(api, member)
    resp = api.post(
        f"/api/v1/operators/{operator.id}/bookings",
        {
            "trip": str(setup["trip"].id),
            "contact_name": "Ada Lovelace",
            "contact_phone": "+2348",
            "passengers": PAX,
        },
        format="json",
    )
    assert resp.status_code == 201
    assert resp.data["public_ref"].startswith("bk_")
    assert resp.data["total_minor"] == 225000  # 150000 + 75000
    assert len(resp.data["tickets"]) == 2
    assert all(t["qr_payload"].startswith("WW1.") for t in resp.data["tickets"])

    setup["trip"].refresh_from_db()
    assert setup["trip"].sold_count == 2


@pytest.mark.django_db
def test_guest_checkout_and_retrieve(api, setup):
    resp = api.post(
        "/api/v1/public/bookings",
        {
            "trip": str(setup["trip"].id),
            "contact_name": "Guest G",
            "contact_phone": "+2349",
            "passengers": [{"full_name": "Guest G"}],
        },
        format="json",
    )
    assert resp.status_code == 201
    ref = resp.data["public_ref"]

    # guest retrieves by unguessable ref — no account needed
    resp = api.get(f"/api/v1/public/bookings/{ref}")
    assert resp.status_code == 200
    assert resp.data["status"] == "pending"


# --- capacity -------------------------------------------------------------------


@pytest.mark.django_db
def test_capacity_boundary_exact_fill_then_reject(api, operator, setup):
    trip = setup["trip"]  # capacity 3
    b = create_booking(
        operator=operator,
        trip=trip,
        passengers=PAX,
        channel="counter",
        contact_name="A",
        contact_phone="1",
    )
    assert b.tickets.count() == 2
    b2 = create_booking(
        operator=operator,
        trip=trip,
        passengers=[{"full_name": "Third"}],
        channel="counter",
        contact_name="B",
        contact_phone="2",
    )
    assert b2.tickets.count() == 1
    trip.refresh_from_db()
    assert trip.sold_count == 3

    # 4th passenger over the cap
    with pytest.raises(Exception) as exc:
        create_booking(
            operator=operator,
            trip=trip,
            passengers=[{"full_name": "Fourth"}],
            channel="counter",
            contact_name="C",
            contact_phone="3",
        )
    assert "seats" in str(exc.value)


@pytest.mark.django_db(transaction=True)
def test_sold_count_constraint_backstops_race(operator, setup):
    """Even if the service check raced, the DB rejects sold>capacity."""
    trip = setup["trip"]
    with pytest.raises(IntegrityError), transaction.atomic():
        trip.sold_count = trip.capacity + 1
        trip.save(update_fields=["sold_count"])


@pytest.mark.django_db
def test_sales_cutoff_enforced(operator, setup):
    trip = setup["trip"]
    trip.departure_at = timezone.now() + datetime.timedelta(minutes=10)
    trip.save()  # default cutoff 30m → inside the window
    with pytest.raises(Exception) as exc:
        create_booking(
            operator=operator,
            trip=trip,
            passengers=PAX,
            channel="counter",
            contact_name="X",
            contact_phone="1",
        )
    assert "closed" in str(exc.value).lower()


# --- cancellation ------------------------------------------------------------


@pytest.mark.django_db
def test_cancel_voids_tickets_and_releases_capacity(api, operator, setup, member):
    trip = setup["trip"]
    booking = create_booking(
        operator=operator,
        trip=trip,
        passengers=PAX,
        channel="counter",
        contact_name="A",
        contact_phone="1",
    )
    trip.refresh_from_db()
    assert trip.sold_count == 2

    owner, _ = member("owner", email="owner-bk@test.dev")
    confirmed_totp(owner)
    login(api, owner.email)
    resp = api.post(f"/api/v1/operators/{operator.id}/bookings/{booking.id}/cancel")
    assert resp.status_code == 200
    trip.refresh_from_db()
    assert trip.sold_count == 0
    assert not booking.tickets.filter(status="issued").exists()


# --- idempotency --------------------------------------------------------------


@pytest.mark.django_db
def test_idempotent_counter_booking_replays(api, operator, setup, member):
    agent_login(api, member)
    payload = {
        "trip": str(setup["trip"].id),
        "contact_name": "A",
        "contact_phone": "1",
        "passengers": [{"full_name": "Solo"}],
    }
    resp1 = api.post(
        f"/api/v1/operators/{operator.id}/bookings",
        payload,
        format="json",
        HTTP_IDEMPOTENCY_KEY="sale-001",
    )
    resp2 = api.post(
        f"/api/v1/operators/{operator.id}/bookings",
        payload,
        format="json",
        HTTP_IDEMPOTENCY_KEY="sale-001",
    )
    assert resp1.status_code == resp2.status_code == 201
    assert resp1.json()["public_ref"] == resp2.json()["public_ref"]
    assert Booking.objects.for_operator(operator).count() == 1
    setup["trip"].refresh_from_db()
    assert setup["trip"].sold_count == 1


# --- signed payloads -----------------------------------------------------------


@pytest.mark.django_db
def test_ticket_payload_sign_verify_tamper(operator, setup):
    booking = create_booking(
        operator=operator,
        trip=setup["trip"],
        passengers=PAX,
        channel="counter",
        contact_name="A",
        contact_phone="1",
    )
    ticket = booking.tickets.first()
    assert ticket is not None
    claims = verify_ticket_payload(ticket.qr_payload)
    assert claims is not None
    assert claims["ticket_ref"] == ticket.public_ref
    assert claims["booking_ref"] == booking.public_ref

    # forged payloads fail closed
    assert verify_ticket_payload(ticket.qr_payload + "x") is None
    assert verify_ticket_payload("WW1.tk_fake.bk_fake.trip.sig") is None
    assert verify_ticket_payload("garbage") is None
