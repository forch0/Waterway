"""docs/backend/11 — boarding scans, replay dedupe, versioned manifests,
restricted+logged manifest access."""

import datetime

import pytest
from django.utils import timezone

from bookings.services import confirm_booking, create_booking
from manifests.models import BoardingEvent, Manifest
from routes.models import FareRule, Route
from terminals.models import Terminal
from tests.conftest import confirmed_totp, login
from trips.services import create_trip, transition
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
    vessel = Vessel.objects.create(operator=operator, name="MV A", capacity=50)
    trip = create_trip(
        operator=operator,
        route=route,
        vessel=vessel,
        departure_at=timezone.now() + datetime.timedelta(hours=4),
    )
    return trip


@pytest.fixture
def ticket(operator, setup):
    booking = create_booking(
        operator=operator,
        trip=setup,
        passengers=[{"full_name": "Ada", "category": "adult"}],
        channel="counter",
        contact_name="Ada",
        contact_phone="1",
    )
    confirm_booking(booking)
    return booking.tickets.get()


def agent(api, member):
    user, _ = member("agent", email="agent-man@test.dev")
    login(api, user.email)
    return user


def owner(api, member):
    user, _ = member("owner", email="owner-man@test.dev")
    confirmed_totp(user)
    login(api, user.email)
    return user


def board_url(operator, trip):
    return f"/api/v1/operators/{operator.id}/trips/{trip.id}/boardings"


def manifest_url(operator, trip):
    return f"/api/v1/operators/{operator.id}/trips/{trip.id}/manifests"


# --- boarding -----------------------------------------------------------------


@pytest.mark.django_db
def test_boarding_scan_flow(api, operator, setup, ticket, member):
    transition(setup, "boarding")
    agent(api, member)
    resp = api.post(board_url(operator, setup), {"qr_payload": ticket.qr_payload}, format="json")
    assert resp.status_code == 201
    assert resp.data["kind"] == "boarded"
    assert resp.data["passenger_name"] == "Ada"
    ticket.refresh_from_db()
    assert ticket.status == "boarded"
    assert ticket.boarded_at is not None


@pytest.mark.django_db
def test_boarding_replay_is_deduped(api, operator, setup, ticket, member):
    transition(setup, "boarding")
    agent(api, member)
    url = board_url(operator, setup)
    api.post(url, {"qr_payload": ticket.qr_payload}, format="json")
    resp = api.post(url, {"qr_payload": ticket.qr_payload}, format="json")
    assert resp.status_code == 200  # idempotent — same event returned
    assert BoardingEvent.objects.for_operator(operator).filter(ticket=ticket).count() == 1


@pytest.mark.django_db
def test_boarding_rejects_forged_payload(api, operator, setup, ticket, member):
    transition(setup, "boarding")
    agent(api, member)
    resp = api.post(
        board_url(operator, setup),
        {"qr_payload": "WW1.tk_fake.bk_fake.abc.deadbeef"},
        format="json",
    )
    assert resp.status_code == 400


@pytest.mark.django_db
def test_boarding_requires_boarding_status(api, operator, setup, ticket, member):
    # trip still "scheduled" — gate staff can't board yet
    agent(api, member)
    resp = api.post(board_url(operator, setup), {"qr_payload": ticket.qr_payload}, format="json")
    assert resp.status_code == 400


@pytest.mark.django_db
def test_unconfirmed_booking_cant_board(api, operator, setup, member):
    booking = create_booking(
        operator=operator,
        trip=setup,
        passengers=[{"full_name": "Pending Pete"}],
        channel="counter",
        contact_name="Pete",
        contact_phone="2",
    )
    transition(setup, "boarding")
    agent(api, member)
    resp = api.post(
        board_url(operator, setup),
        {"qr_payload": booking.tickets.get().qr_payload},
        format="json",
    )
    assert resp.status_code == 400


@pytest.mark.django_db
def test_cross_trip_ticket_rejected(api, operator, setup, ticket, member):
    other_trip = create_trip(
        operator=operator,
        route=setup.route,
        vessel=Vessel.objects.create(operator=operator, name="MV B", capacity=30),
        departure_at=setup.departure_at + datetime.timedelta(hours=3),
    )
    transition(other_trip, "boarding")
    agent(api, member)
    # scanning ticket onto the wrong trip fails before any state changes
    resp = api.post(
        board_url(operator, other_trip), {"qr_payload": ticket.qr_payload}, format="json"
    )
    assert resp.status_code == 400
    ticket.refresh_from_db()
    assert ticket.status == "issued"


@pytest.mark.django_db
def test_alight_requires_prior_board(api, operator, setup, ticket, member):
    transition(setup, "boarding")
    agent(api, member)
    resp = api.post(
        board_url(operator, setup),
        {"qr_payload": ticket.qr_payload, "kind": "alighted"},
        format="json",
    )
    assert resp.status_code == 400


# --- manifests ----------------------------------------------------------------


@pytest.mark.django_db
def test_manifest_generation_versions(api, operator, setup, ticket, member):
    owner(api, member)
    resp = api.post(manifest_url(operator, setup))
    assert resp.status_code == 201
    assert resp.data["version"] == 1
    assert len(resp.data["checksum"]) == 64

    # new confirmed sale → regenerate → v2, v1 superseded
    booking = create_booking(
        operator=operator,
        trip=setup,
        passengers=[{"full_name": "Late Larry"}],
        channel="counter",
        contact_name="Larry",
        contact_phone="3",
    )
    confirm_booking(booking)
    resp = api.post(manifest_url(operator, setup))
    assert resp.data["version"] == 2
    v1 = Manifest.objects.for_operator(operator).get(version=1)
    assert v1.status == "superseded"
    dl = api.get(f"/api/v1/operators/{operator.id}/manifests/{resp.data['id']}/download")
    assert len(dl.data["payload"]["tickets"]) == 2


@pytest.mark.django_db
def test_manifest_download_audited_and_payload(api, operator, setup, ticket, member):
    owner(api, member)
    manifest_id = api.post(manifest_url(operator, setup)).data["id"]
    resp = api.get(f"/api/v1/operators/{operator.id}/manifests/{manifest_id}/download")
    assert resp.status_code == 200
    tk = resp.data["payload"]["tickets"][0]
    assert tk["ref"] == ticket.public_ref
    assert tk["qr"] == ticket.qr_payload
    from audit.models import AuditEvent

    assert AuditEvent.objects.filter(
        action="manifest.downloaded", object_id=str(manifest_id)
    ).exists()


@pytest.mark.django_db
def test_manifest_revoked_returns_410(api, operator, setup, ticket, member):
    owner(api, member)
    manifest_id = api.post(manifest_url(operator, setup)).data["id"]
    resp = api.post(
        f"/api/v1/operators/{operator.id}/manifests/{manifest_id}/revoke",
        {"reason": "device lost"},
        format="json",
    )
    assert resp.status_code == 200
    resp = api.get(f"/api/v1/operators/{operator.id}/manifests/{manifest_id}/download")
    assert resp.status_code == 410


@pytest.mark.django_db
def test_manifest_access_restricted_to_dispatch(api, operator, setup, ticket, member):
    # counter agent can board but cannot read/download manifests (§11.3)
    agent(api, member)
    resp = api.get(manifest_url(operator, setup))
    assert resp.status_code == 403
    resp = api.post(manifest_url(operator, setup))
    assert resp.status_code == 403
