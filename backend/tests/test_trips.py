"""docs/backend/07 — trips: state machine, vessel exclusion constraint,
crew assignment, dispatch readiness, schedule materialisation."""

import datetime

import pytest
from django.db import IntegrityError
from django.utils import timezone

from crew.models import CrewMember
from routes.models import Route
from schedules.models import ScheduleException, ServiceSchedule
from terminals.models import Terminal
from tests.conftest import confirmed_totp, login
from trips.services import create_trip, generate_trips
from vessels.models import Vessel


@pytest.fixture
def network(operator):
    from core.models import ReferenceData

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
    vessel = Vessel.objects.create(operator=operator, name="MV Adija", capacity=50)
    captain = CrewMember.objects.create(
        operator=operator, full_name="Capt. A", phone="1", crew_role="captain"
    )
    return route, vessel, captain


@pytest.fixture
def trip(operator, network):
    route, vessel, _ = network
    return create_trip(
        operator=operator,
        route=route,
        vessel=vessel,
        departure_at=timezone.now() + datetime.timedelta(hours=2),
    )


def as_role(api, member, role):
    user, _ = member(role, email=f"{role}-trips@test.dev")
    if role == "owner":
        confirmed_totp(user)
    login(api, user.email)


def transition(api, operator, trip, to, **extra):
    return api.post(
        f"/api/v1/operators/{operator.id}/trips/{trip.id}/transition",
        {"to": to, **extra},
        format="json",
    )


# --- creation + capacity -----------------------------------------------------


@pytest.mark.django_db
def test_create_trip_via_api(api, operator, network, member):
    route, vessel, _ = network
    as_role(api, member, "dispatcher")

    resp = api.post(
        f"/api/v1/operators/{operator.id}/trips",
        {
            "route": str(route.id),
            "vessel": str(vessel.id),
            "departure_at": (timezone.now() + datetime.timedelta(hours=3)).isoformat(),
        },
        format="json",
    )
    assert resp.status_code == 201
    assert resp.data["public_ref"].startswith("trp_")
    assert resp.data["capacity"] == 50  # vessel cap snapshot
    assert resp.data["status"] == "scheduled"
    # arrival estimated from route duration
    assert resp.data["arrival_est"]


@pytest.mark.django_db
def test_capacity_cannot_exceed_vessel(api, operator, network, member):
    route, vessel, _ = network
    as_role(api, member, "dispatcher")
    resp = api.post(
        f"/api/v1/operators/{operator.id}/trips",
        {
            "route": str(route.id),
            "vessel": str(vessel.id),
            "departure_at": (timezone.now() + datetime.timedelta(hours=3)).isoformat(),
            "capacity": 999,
        },
        format="json",
    )
    assert resp.status_code == 400


@pytest.mark.django_db(transaction=True)
def test_vessel_overlap_rejected_by_db(operator, network):
    """The exclusion constraint is the concurrency backstop — overlapping
    windows on the same vessel raise IntegrityError at the DB layer."""
    route, vessel, _ = network
    dep = timezone.now() + datetime.timedelta(hours=2)
    create_trip(operator=operator, route=route, vessel=vessel, departure_at=dep)
    with pytest.raises(IntegrityError):
        create_trip(
            operator=operator,
            route=route,
            vessel=vessel,
            departure_at=dep + datetime.timedelta(minutes=20),
        )


@pytest.mark.django_db
def test_vessel_overlap_allowed_when_cancelled(operator, network, trip):
    route, vessel, _ = network
    trip.status = "cancelled"
    trip.save()
    # same slot, same vessel — free because the first trip is cancelled
    create_trip(
        operator=operator,
        route=route,
        vessel=vessel,
        departure_at=trip.departure_at,
    )


# --- state machine -----------------------------------------------------------


@pytest.mark.django_db
def test_full_lifecycle_and_timestamps(api, operator, network, trip, member):
    _, _, captain = network
    as_role(api, member, "dispatcher")

    # assign captain → readiness clears
    api.post(
        f"/api/v1/operators/{operator.id}/trips/{trip.id}/assignments",
        {"crew_member": str(captain.id)},
        format="json",
    )

    for to in ("boarding", "ready", "departed", "arrived", "closed"):
        resp = transition(api, operator, trip, to)
        assert resp.status_code == 200, resp.data
        assert resp.data["status"] == to

    trip.refresh_from_db()
    assert trip.departed_at and trip.arrived_at and trip.closed_at
    # terminal state — nothing allowed
    assert transition(api, operator, trip, "boarding").status_code == 400


@pytest.mark.django_db
def test_illegal_transition_rejected(api, operator, trip, member):
    as_role(api, member, "dispatcher")
    assert transition(api, operator, trip, "departed").status_code == 400
    trip.refresh_from_db()
    assert trip.status == "scheduled"


@pytest.mark.django_db
def test_departure_blocked_without_captain(api, operator, network, trip, member):
    as_role(api, member, "dispatcher")
    assert transition(api, operator, trip, "boarding").status_code == 200
    assert transition(api, operator, trip, "ready").status_code == 200
    resp = transition(api, operator, trip, "departed")
    assert resp.status_code == 400
    assert "missing_required_crew" in str(resp.data)


@pytest.mark.django_db
def test_departure_blocked_on_critical_defect(api, operator, network, trip, member):
    _, vessel, captain = network
    vessel.defects.create(operator=operator, description="crack", severity="critical")
    as_role(api, member, "dispatcher")
    api.post(
        f"/api/v1/operators/{operator.id}/trips/{trip.id}/assignments",
        {"crew_member": str(captain.id)},
        format="json",
    )
    transition(api, operator, trip, "boarding")
    transition(api, operator, trip, "ready")
    resp = transition(api, operator, trip, "departed")
    assert "vessel_not_dispatchable" in str(resp.data)


# --- crew assignment ---------------------------------------------------------


@pytest.mark.django_db(transaction=True)
def test_crew_overlap_rejected(operator, network, member):
    route, vessel, captain = network
    dep = timezone.now() + datetime.timedelta(hours=2)
    vessel2 = Vessel.objects.create(operator=operator, name="MV2", capacity=20)
    t1 = create_trip(operator=operator, route=route, vessel=vessel, departure_at=dep)
    t2 = create_trip(
        operator=operator,
        route=route,
        vessel=vessel2,
        departure_at=dep + datetime.timedelta(minutes=15),
    )
    from trips.services import assign_crew

    assign_crew(t1, captain)
    from django.core.exceptions import ValidationError

    with pytest.raises(ValidationError):
        assign_crew(t2, captain)


# --- schedule materialisation -------------------------------------------------


@pytest.mark.django_db
def test_generate_trips_honours_days_and_exceptions(operator, network):
    route, vessel, _ = network
    monday = datetime.date(2026, 4, 6)  # a Monday
    schedule = ServiceSchedule.objects.create(
        operator=operator,
        route=route,
        departure_time="07:30",
        days_of_week=[0],
        effective_from=monday,
    )
    # skip the second Monday via exception
    skip = monday + datetime.timedelta(days=7)
    ScheduleException.objects.create(
        operator=operator, schedule=schedule, date=skip, reason="holiday"
    )

    trips = generate_trips(schedule, monday, monday + datetime.timedelta(days=21))
    assert len(trips) == 3  # 4 Mondays, one excepted
    assert all(t.vessel == vessel for t in trips)
    # idempotent — no duplicates on re-run
    assert generate_trips(schedule, monday, monday + datetime.timedelta(days=21)) == []


@pytest.mark.django_db
def test_generate_trips_endpoint(api, operator, network, member):
    route, _, _ = network
    monday = datetime.date(2026, 4, 6)
    schedule = ServiceSchedule.objects.create(
        operator=operator,
        route=route,
        departure_time="07:30",
        days_of_week=[0],
        effective_from=monday,
    )
    as_role(api, member, "dispatcher")
    resp = api.post(
        f"/api/v1/operators/{operator.id}/schedules/{schedule.id}/generate-trips",
        {"start_date": str(monday), "end_date": str(monday)},
        format="json",
    )
    assert resp.status_code == 201
    assert resp.data["created"] == 1
