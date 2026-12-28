"""docs/backend/12 — check-ins (web + SMS codes), overdue detection,
acknowledge/resolve, never-departed trips never alert."""

import datetime

import pytest
from django.utils import timezone

from crew.models import CrewMember
from operators.models import OperatorSetting
from routes.models import Route
from security_operations.models import TripCheckIn
from security_operations.services import detect_overdue, record_sms_checkin
from terminals.models import Terminal
from tests.conftest import login
from trips.services import assign_crew, create_trip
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
    vessel = Vessel.objects.create(operator=operator, name="MV A", capacity=50)
    captain = CrewMember.objects.create(
        operator=operator, full_name="Capt Amadi", phone="+234801", crew_role="captain"
    )
    trip = create_trip(
        operator=operator,
        route=route,
        vessel=vessel,
        departure_at=timezone.now() + datetime.timedelta(hours=4),
    )
    assignment = assign_crew(trip, captain)
    return trip, assignment


def dispatcher(api, member):
    user, _ = member("dispatcher", email="disp-mon@test.dev")
    login(api, user.email)
    return user


def depart(trip):
    """Force a trip to departed, bypassing readiness (not what we test)."""
    trip.status = "departed"
    trip.departed_at = timezone.now()
    trip.save()


def past_arrival(trip, minutes=30):
    # window must stay a valid range — pull departure back as well
    trip.departure_at = timezone.now() - datetime.timedelta(hours=2)
    trip.arrival_est = timezone.now() - datetime.timedelta(minutes=minutes)
    trip.save()


# --- check-ins -----------------------------------------------------------------


@pytest.mark.django_db
def test_web_checkin(api, operator, setup, member):
    trip, _ = setup
    depart(trip)
    dispatcher(api, member)
    resp = api.post(
        f"/api/v1/operators/{operator.id}/trips/{trip.id}/checkins",
        {"kind": "position", "note": "mid-channel"},
        format="json",
    )
    assert resp.status_code == 201
    assert resp.data["method"] == "web"


@pytest.mark.django_db
def test_checkin_rejected_for_scheduled_trip(api, operator, setup, member):
    trip, _ = setup
    dispatcher(api, member)
    resp = api.post(
        f"/api/v1/operators/{operator.id}/trips/{trip.id}/checkins",
        {"kind": "position"},
        format="json",
    )
    assert resp.status_code == 400


@pytest.mark.django_db
def test_sms_checkin_via_assignment_code(api, operator, setup):
    trip, assignment = setup
    depart(trip)
    resp = api.post(
        "/api/v1/checkins/sms",
        {"body": f"ARRIVED {assignment.sms_code}", "phone": "+234801"},
        format="json",
    )
    assert resp.status_code == 201
    checkin = TripCheckIn.objects.for_operator(operator).get()
    assert checkin.method == "sms"
    assert checkin.assignment == assignment
    assert checkin.kind == "arrived_safe"


@pytest.mark.django_db
def test_sms_checkin_bad_code(api, operator, setup):
    trip, _ = setup
    depart(trip)
    resp = api.post(
        "/api/v1/checkins/sms",
        {"body": "ARRIVED ZZZZZZZZ"},
        format="json",
    )
    assert resp.status_code == 400


# --- overdue detection -----------------------------------------------------------


@pytest.mark.django_db
def test_overdue_detected_only_for_departed(api, operator, setup):
    trip, _ = setup
    past_arrival(trip)  # past arrival_est but still "scheduled" — no alert
    assert detect_overdue() == []

    depart(trip)
    alerts = detect_overdue()
    assert len(alerts) == 1
    assert alerts[0].trip == trip
    assert alerts[0].status == "open"
    # second sweep dedupes
    assert detect_overdue() == []


@pytest.mark.django_db
def test_overdue_respects_operator_grace(api, operator, setup):
    trip, _ = setup
    depart(trip)
    past_arrival(trip, minutes=10)  # 10 min past — inside default 15
    assert detect_overdue() == []

    # operator tightens grace to 5 minutes via config — not code
    OperatorSetting.objects.create(
        operator=operator, key="overdue_grace_minutes", value={"minutes": 5}
    )
    assert len(detect_overdue()) == 1


@pytest.mark.django_db
def test_arrived_safe_checkin_suppresses_and_resolves(api, operator, setup):
    trip, assignment = setup
    depart(trip)
    past_arrival(trip)
    alert = detect_overdue()[0]

    record_sms_checkin(code=assignment.sms_code, kind="arrived_safe")
    alert.refresh_from_db()
    assert alert.status == "resolved"
    assert alert.resolution == "arrived"
    # and a fresh sweep raises nothing new
    assert detect_overdue() == []


@pytest.mark.django_db
def test_alert_acknowledge_resolve_flow(api, operator, setup, member):
    trip, _ = setup
    depart(trip)
    past_arrival(trip)
    detect_overdue()

    dispatcher(api, member)
    resp = api.get(f"/api/v1/operators/{operator.id}/overdue-alerts?status=open")
    assert len(resp.data["results"]) == 1
    alert_id = resp.data["results"][0]["id"]

    base = f"/api/v1/operators/{operator.id}/overdue-alerts/{alert_id}"
    resp = api.post(f"{base}/acknowledge")
    assert resp.status_code == 200
    assert resp.data["status"] == "acknowledged"

    resp = api.post(
        f"{base}/resolve",
        {"resolution": "contact_made", "notes": "Captain phoned — at berth"},
        format="json",
    )
    assert resp.status_code == 200
    assert resp.data["status"] == "resolved"
    assert resp.data["resolution"] == "contact_made"

    # resolving twice errors
    assert api.post(f"{base}/resolve", {"resolution": "arrived"}, format="json").status_code == 400


@pytest.mark.django_db
def test_agents_cant_see_alert_queue(api, operator, setup, member):
    trip, _ = setup
    depart(trip)
    past_arrival(trip)
    detect_overdue()
    user, _ = member("agent", email="agent-mon@test.dev")
    login(api, user.email)
    resp = api.get(f"/api/v1/operators/{operator.id}/overdue-alerts")
    assert resp.status_code == 403
