"""docs/backend/18 — end-to-end operator journey across the whole
platform surface: dispatch a trip, sell a seat, take cash, manifest,
board, close out, report. If this passes, the product works."""

import datetime

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from bookings.models import Booking
from core.models import ReferenceData
from crew.models import CrewMember
from routes.models import FareRule, Route
from terminals.models import Terminal
from tests.conftest import confirmed_totp, login
from trips.services import create_trip
from vessels.models import Vessel


@pytest.fixture
def world(operator):
    ReferenceData.objects.get_or_create(
        kind="crew_role",
        code="captain",
        jurisdiction="NG",
        defaults={"label": "Captain", "metadata": {"requires_for_departure": True}},
    )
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
    vessel = Vessel.objects.create(operator=operator, name="MV Journey", capacity=50)
    captain = CrewMember.objects.create(
        operator=operator, full_name="Capt. E2E", phone="1", crew_role="captain"
    )
    trip = create_trip(
        operator=operator,
        route=route,
        vessel=vessel,
        departure_at=timezone.now() + datetime.timedelta(hours=2),
    )
    return {"route": route, "vessel": vessel, "captain": captain, "trip": trip}


def as_role(member, role, email):
    user, _ = member(role, email=email)
    confirmed_totp(user)  # owners/platform roles require MFA to log in
    client = APIClient()
    login(client, user.email)
    return client


@pytest.mark.django_db
def test_full_operational_journey(operator, world, member):
    dispatcher = as_role(member, "dispatcher", "disp-e2e@test.dev")
    gate_agent = as_role(member, "agent", "gate-e2e@test.dev")
    op = operator.id
    trip = world["trip"]

    # --- dispatch: assign crew, open boarding --------------------------------
    resp = dispatcher.post(
        f"/api/v1/operators/{op}/trips/{trip.id}/assignments",
        {"crew_member": str(world["captain"].id)},
        format="json",
    )
    assert resp.status_code == 201, resp.data

    resp = dispatcher.post(
        f"/api/v1/operators/{op}/trips/{trip.id}/transition",
        {"to": "boarding"},
        format="json",
    )
    assert resp.status_code == 200, resp.data

    # --- counter sale: open till → book → cash payment → confirmed -----------
    resp = gate_agent.post(
        f"/api/v1/operators/{op}/cash-sessions",
        {"opening_float_minor": 50000},
        format="json",
    )
    assert resp.status_code == 201, resp.data

    resp = gate_agent.post(
        f"/api/v1/operators/{op}/bookings",
        {
            "trip": str(trip.id),
            "contact_name": "Ada Journey",
            "contact_phone": "+234800",
            "passengers": [{"full_name": "Ada Journey", "category": "adult"}],
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY="e2e-sale-1",
    )
    assert resp.status_code == 201, resp.data
    booking_id = resp.data["id"]

    resp = gate_agent.post(
        f"/api/v1/operators/{op}/bookings/{booking_id}/payments",
        {"provider": "cash"},
        format="json",
    )
    assert resp.status_code == 201, resp.data
    assert resp.data["status"] == "succeeded"

    booking = Booking.objects.for_operator(operator).get(pk=booking_id)
    assert booking.status == "confirmed"
    ticket = booking.tickets.get()

    # --- manifest: generate → download (signed payload pinned offline) -------
    resp = dispatcher.post(f"/api/v1/operators/{op}/trips/{trip.id}/manifests", {}, format="json")
    assert resp.status_code == 201, resp.data
    manifest_id = resp.data["id"]

    resp = dispatcher.get(f"/api/v1/operators/{op}/manifests/{manifest_id}/download")
    assert resp.status_code == 200
    body = resp.json()
    assert body["checksum"] and body["version"] == 1
    assert len(body["payload"]["tickets"]) == 1

    # --- gate: signed QR scan boards the passenger ---------------------------
    resp = gate_agent.post(
        f"/api/v1/operators/{op}/trips/{trip.id}/boardings",
        {"qr_payload": ticket.qr_payload},
        format="json",
    )
    assert resp.status_code == 201, resp.data
    assert resp.data["kind"] == "boarded"

    # --- run the trip to completion ------------------------------------------
    for to in ("ready", "departed", "arrived", "closed"):
        resp = dispatcher.post(
            f"/api/v1/operators/{op}/trips/{trip.id}/transition",
            {"to": to},
            format="json",
        )
        assert resp.status_code == 200, (to, resp.data)

    # --- closeout dossier + operations report --------------------------------
    resp = dispatcher.get(f"/api/v1/operators/{op}/trips/{trip.id}/closeout")
    assert resp.status_code == 200, resp.data
    assert resp.data["sold"] == 1
    assert resp.data["boarded"] == 1
    assert resp.data["revenue_minor"] == 150000
    assert resp.data["manifest_version"] == 1
    assert resp.data["manifest_checksum"]

    resp = dispatcher.get(f"/api/v1/operators/{op}/reports/operations")
    assert resp.status_code == 200, resp.data
    assert resp.data["trips"]["total"] >= 1
    assert resp.data["bookings"]["confirmed"] == 1

    # --- till reconciliation closes the loop ---------------------------------
    resp = gate_agent.get(f"/api/v1/operators/{op}/cash-sessions")
    assert resp.status_code == 200
    session_id = resp.data["results"][0]["id"]
    resp = gate_agent.post(
        f"/api/v1/operators/{op}/cash-sessions/{session_id}/close",
        {"declared_closing_minor": 200000},  # 50k float + 150k fare, exact
        format="json",
    )
    assert resp.status_code == 200, resp.data
    assert resp.data["variance_minor"] == 0
