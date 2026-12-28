"""docs/backend/15 — device registry, idempotent batch push (batch_id +
client_event_id dedupe), manifest pull feed, remote revocation."""

import datetime
import uuid

import pytest
from django.utils import timezone

from bookings.services import confirm_booking, create_booking
from manifests.models import BoardingEvent
from manifests.services import generate_manifest, revoke_manifest
from offline.models import SyncDevice
from routes.models import Route
from terminals.models import Terminal
from tests.conftest import login
from trips.services import create_trip, transition
from vessels.models import Vessel


@pytest.fixture
def setup(operator):
    a = Terminal.objects.create(operator=operator, name="Marina")
    b = Terminal.objects.create(operator=operator, name="Ikorodu")
    route = Route.objects.create(
        operator=operator, origin=a, destination=b, name="M-IKD", estimated_duration_minutes=45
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
        passengers=[{"full_name": "Ada"}],
        channel="counter",
        contact_name="Ada",
        contact_phone="1",
    )
    confirm_booking(booking)
    return booking.tickets.get()


@pytest.fixture
def device(api, operator, member):
    user, _ = member("dispatcher", email="disp-sync@test.dev")
    login(api, user.email)
    resp = api.post(
        f"/api/v1/operators/{operator.id}/sync/devices",
        {"device_key": "scanner-01", "name": "Gate scanner 1"},
        format="json",
    )
    assert resp.status_code == 201
    return resp.data


def push(api, operator, events, batch_id="batch-1", device_key="scanner-01"):
    return api.post(
        f"/api/v1/operators/{operator.id}/sync/push",
        {"device_key": device_key, "batch_id": batch_id, "events": events},
        format="json",
    )


def scan_event(ticket, event_id=None):
    return {
        "client_event_id": str(event_id or uuid.uuid4()),
        "kind": "boarded",
        "qr_payload": ticket.qr_payload,
        "occurred_at": timezone.now().isoformat(),
    }


@pytest.mark.django_db
def test_batch_push_applies_events(api, operator, setup, ticket, device):
    transition(setup, "boarding")
    resp = push(api, operator, [scan_event(ticket)])
    assert resp.status_code == 201
    assert resp.data["status"] == "applied"
    assert resp.data["results"][0]["status"] == "applied"
    event = BoardingEvent.objects.for_operator(operator).get()
    assert event.source == "offline_sync"
    assert event.device_id == "scanner-01"


@pytest.mark.django_db
def test_batch_replay_returns_stored_result(api, operator, setup, ticket, device):
    transition(setup, "boarding")
    event = scan_event(ticket)
    first = push(api, operator, [event])
    replay = push(api, operator, [event])  # same batch_id — retried upload
    assert replay.status_code == 200
    assert replay.data["results"] == first.data["results"]
    assert BoardingEvent.objects.for_operator(operator).count() == 1


@pytest.mark.django_db
def test_client_event_id_dedupes_across_batches(api, operator, setup, ticket, device):
    transition(setup, "boarding")
    event = scan_event(ticket, event_id=uuid.uuid4())
    push(api, operator, [event], batch_id="batch-a")
    # event lands in a second batch too (device requeued it)
    resp = push(api, operator, [event], batch_id="batch-b")
    assert resp.status_code == 201
    assert resp.data["results"][0]["status"] == "applied"  # dedupe = success, not error
    assert BoardingEvent.objects.for_operator(operator).count() == 1


@pytest.mark.django_db
def test_push_rejects_bad_ticket_but_applies_rest(api, operator, setup, ticket, device):
    transition(setup, "boarding")
    resp = push(
        api,
        operator,
        [
            scan_event(ticket),
            {
                "client_event_id": str(uuid.uuid4()),
                "kind": "boarded",
                "qr_payload": "WW1.tk_bad.bk_bad.x.deadbeef",
                "occurred_at": timezone.now().isoformat(),
            },
        ],
    )
    assert resp.data["status"] == "partial"
    statuses = [r["status"] for r in resp.data["results"]]
    assert statuses == ["applied", "rejected"]


@pytest.mark.django_db
def test_pull_feed_includes_revocations(api, operator, setup, ticket, device):
    manifest = generate_manifest(setup)
    resp = api.get(f"/api/v1/operators/{operator.id}/sync/pull", {"device_key": "scanner-01"})
    assert resp.status_code == 200
    assert resp.data["manifests"][0]["version"] == 1
    assert resp.data["revoked"] == []

    revoke_manifest(manifest, reason="device lost")
    generate_manifest(setup)  # v2
    resp = api.get(f"/api/v1/operators/{operator.id}/sync/pull", {"device_key": "scanner-01"})
    assert resp.data["manifests"][0]["version"] == 2
    assert resp.data["revoked"] == [{"trip_id": str(setup.id), "version": 1}]


@pytest.mark.django_db
def test_revoked_device_cant_sync(api, operator, setup, ticket, device):
    d = SyncDevice.objects.for_operator(operator).get(device_key="scanner-01")
    d.status = "revoked"
    d.save()
    transition(setup, "boarding")
    resp = push(api, operator, [scan_event(ticket)])
    assert resp.status_code == 400
    resp = api.get(f"/api/v1/operators/{operator.id}/sync/pull", {"device_key": "scanner-01"})
    assert resp.status_code == 400


@pytest.mark.django_db
def test_unregistered_device_rejected(api, operator, setup, ticket, device):
    resp = push(api, operator, [scan_event(ticket)], device_key="ghost-device")
    assert resp.status_code == 400
