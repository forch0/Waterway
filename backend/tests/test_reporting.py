"""docs/backend/16 — operations summary, trip closeout, queryable audit
log, audit coverage of sensitive actions, PII retention purge."""

import datetime

import pytest
from django.core.management import call_command
from django.utils import timezone

from audit.models import AuditEvent
from bookings.models import PassengerRecord
from bookings.services import confirm_booking, create_booking
from manifests.services import generate_manifest
from routes.models import FareRule, Route
from terminals.models import Terminal
from tests.conftest import login
from trips.models import Trip
from trips.services import create_trip, transition
from vessels.models import Vessel


@pytest.fixture
def setup(operator):
    a = Terminal.objects.create(operator=operator, name="Marina")
    b = Terminal.objects.create(operator=operator, name="Ikorodu")
    route = Route.objects.create(
        operator=operator, origin=a, destination=b, name="M-IKD", estimated_duration_minutes=45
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
    booking = create_booking(
        operator=operator,
        trip=trip,
        passengers=[{"full_name": "Ada", "phone": "1"}],
        channel="counter",
        contact_name="Ada",
        contact_phone="1",
    )
    return trip, booking


def dispatcher(api, member):
    user, _ = member("dispatcher", email="disp-rpt@test.dev")
    login(api, user.email)
    return user


@pytest.mark.django_db
def test_operations_summary(api, operator, setup, member):
    _trip, _booking = setup
    dispatcher(api, member)
    resp = api.get(f"/api/v1/operators/{operator.id}/reports/operations")
    assert resp.status_code == 200
    assert resp.data["trips"]["total"] == 1
    assert resp.data["trips"]["by_status"]["scheduled"] == 1
    assert resp.data["bookings"]["total"] == 1
    assert resp.data["bookings"]["tickets_sold"] == 1
    assert resp.data["revenue_minor"] == 0  # unpaid


@pytest.mark.django_db
def test_trip_closeout_dossier(api, operator, setup, member):
    trip, booking = setup
    confirm_booking(booking)
    generate_manifest(trip)
    transition(trip, "boarding")
    dispatcher(api, member)
    resp = api.get(f"/api/v1/operators/{operator.id}/trips/{trip.id}/closeout")
    assert resp.status_code == 200
    assert resp.data["sold"] == 1
    assert resp.data["manifest_version"] == 1
    assert len(resp.data["manifest_checksum"]) == 64
    assert resp.data["trip"]["status"] == "boarding"


@pytest.mark.django_db
def test_audit_log_query_and_coverage(api, operator, setup, member):
    """Sensitive actions across modules land in AuditEvent — the coverage
    matrix claim made executable."""
    trip, booking = setup
    confirm_booking(booking)
    transition(trip, "boarding")
    dispatcher(api, member)

    api.post(f"/api/v1/operators/{operator.id}/trips/{trip.id}/manifests")
    api.post(
        f"/api/v1/operators/{operator.id}/trips/{trip.id}/boardings",
        {"qr_payload": booking.tickets.get().qr_payload},
        format="json",
    )
    actions = set(AuditEvent.objects.filter(operator=operator).values_list("action", flat=True))
    assert "manifest.generated" in actions
    assert "boarding.boarded" in actions

    resp = api.get(f"/api/v1/operators/{operator.id}/audit-log", {"action": "manifest.generated"})
    assert resp.status_code == 200
    assert resp.data["results"][0]["action"] == "manifest.generated"
    assert resp.data["results"][0]["actor_email"] is not None


@pytest.mark.django_db
def test_audit_log_hidden_from_agents(api, operator, member):
    dispatcher(api, member)  # warm up membership of another user first
    api.logout()
    user, _ = member("agent", email="agent-rpt@test.dev")
    login(api, user.email)
    assert api.get(f"/api/v1/operators/{operator.id}/audit-log").status_code == 403


@pytest.mark.django_db
def test_purge_pii_dry_run_and_apply(api, operator, setup, capsys):
    trip, _booking = setup
    # finish the trip far in the past
    trip.status = Trip.Status.CLOSED
    trip.departure_at = timezone.now() - datetime.timedelta(days=400)
    trip.arrival_est = trip.departure_at + datetime.timedelta(minutes=45)
    trip.save()

    call_command("purge_pii", days=365, dry_run=True)
    assert PassengerRecord.objects.for_operator(operator).get().full_name == "Ada"

    call_command("purge_pii", days=365)
    record = PassengerRecord.objects.for_operator(operator).get()
    assert record.full_name == "[purged]"
    assert record.phone == ""

    # recent trips are untouched
    assert PassengerRecord.objects.for_operator(operator).exclude(full_name="[purged]").count() == 0


@pytest.mark.django_db
def test_purge_respects_window(api, operator, setup):
    trip, _ = setup
    trip.status = Trip.Status.CLOSED
    trip.departure_at = timezone.now() - datetime.timedelta(days=10)  # too recent
    trip.arrival_est = trip.departure_at + datetime.timedelta(minutes=45)
    trip.save()
    call_command("purge_pii", days=365)
    assert PassengerRecord.objects.for_operator(operator).get().full_name == "Ada"
