"""docs/backend/05 — terminals, routes, schedules, fare rules."""

import pytest

from routes.models import FareRule, Route
from schedules.models import ScheduleException, ServiceSchedule
from terminals.models import Terminal
from tests.conftest import confirmed_totp, login


@pytest.fixture
def terminals(operator):
    a = Terminal.objects.create(operator=operator, name="Marina")
    b = Terminal.objects.create(operator=operator, name="Ikorodu")
    return a, b


@pytest.fixture
def route(operator, terminals):
    a, b = terminals
    return Route.objects.create(
        operator=operator,
        origin=a,
        destination=b,
        name="Marina-Ikorodu",
        estimated_duration_minutes=45,
    )


def as_role(api, member, role):
    user, _ = member(role, email=f"{role}-net@test.dev")
    if role == "owner":
        confirmed_totp(user)
    login(api, user.email)


# --- terminals -------------------------------------------------------------


@pytest.mark.django_db
def test_terminal_crud_role_matrix(api, operator, member):
    url = f"/api/v1/operators/{operator.id}/terminals"

    as_role(api, member, "agent")
    assert api.get(url).status_code == 200  # reads open
    assert api.post(url, {"name": "Badagry"}, format="json").status_code == 403

    as_role(api, member, "dispatcher")
    resp = api.post(url, {"name": "Badagry", "region": "south_west"}, format="json")
    assert resp.status_code == 201
    assert resp.data["name"] == "Badagry"


# --- routes -----------------------------------------------------------------


@pytest.mark.django_db
def test_route_create_and_endpoint_validation(api, operator, other_operator, member):
    as_role(api, member, "dispatcher")
    url = f"/api/v1/operators/{operator.id}/routes"
    t1 = Terminal.objects.create(operator=operator, name="T1")
    t2 = Terminal.objects.create(operator=operator, name="T2")

    resp = api.post(
        url,
        {"origin": str(t1.id), "destination": str(t2.id), "name": "T1-T2"},
        format="json",
    )
    assert resp.status_code == 201
    assert resp.data["public_ref"].startswith("rt_")

    # same origin/destination rejected
    resp = api.post(
        url,
        {"origin": str(t1.id), "destination": str(t1.id), "name": "X"},
        format="json",
    )
    assert resp.status_code == 400

    # foreign terminal rejected
    foreign = Terminal.objects.create(operator=other_operator, name="F")
    resp = api.post(
        url,
        {"origin": str(t1.id), "destination": str(foreign.id), "name": "Y"},
        format="json",
    )
    assert resp.status_code == 400


@pytest.mark.django_db
def test_route_duplicate_endpoints_rejected(api, operator, terminals, member):
    a, b = terminals
    as_role(api, member, "dispatcher")
    url = f"/api/v1/operators/{operator.id}/routes"
    payload = {"origin": str(a.id), "destination": str(b.id), "name": "R1"}
    assert api.post(url, payload, format="json").status_code == 201
    payload["name"] = "R1 again"
    resp = api.post(url, payload, format="json")
    assert resp.status_code == 400  # unique (operator, origin, destination)


@pytest.mark.django_db
def test_route_detail_cross_tenant_404(api, operator, other_operator, route, member):
    crew, _ = member("crew", op=other_operator, email="c-beta@test.dev")
    login(api, crew.email)
    resp = api.get(f"/api/v1/operators/{other_operator.id}/routes/{route.id}")
    assert resp.status_code == 404


# --- fare rules --------------------------------------------------------------


@pytest.mark.django_db
def test_fare_rule_create_and_overlap_rejected(api, operator, route, member):
    as_role(api, member, "dispatcher")
    url = f"/api/v1/operators/{operator.id}/routes/{route.id}/fare-rules"

    resp = api.post(
        url,
        {
            "passenger_category": "adult",
            "amount_minor": 150000,
            "currency": "NGN",
            "effective_from": "2026-03-01",
        },
        format="json",
    )
    assert resp.status_code == 201

    # overlapping open-ended window for same category
    resp = api.post(
        url,
        {
            "passenger_category": "adult",
            "amount_minor": 160000,
            "currency": "NGN",
            "effective_from": "2026-04-01",
        },
        format="json",
    )
    assert resp.status_code == 400

    # a different category may share the window
    resp = api.post(
        url,
        {
            "passenger_category": "child",
            "amount_minor": 75000,
            "currency": "NGN",
            "effective_from": "2026-03-01",
        },
        format="json",
    )
    assert resp.status_code == 201
    assert FareRule.objects.filter(route=route).count() == 2


# --- schedules ---------------------------------------------------------------


@pytest.mark.django_db
def test_schedule_create_and_days_validation(api, operator, route, member):
    as_role(api, member, "dispatcher")
    url = f"/api/v1/operators/{operator.id}/schedules"

    resp = api.post(
        url,
        {
            "route": str(route.id),
            "departure_time": "07:30",
            "days_of_week": [0, 1, 2, 3, 4],
            "effective_from": "2026-03-02",
        },
        format="json",
    )
    assert resp.status_code == 201
    assert resp.data["sales_cutoff_minutes"] == 30

    resp = api.post(
        url,
        {
            "route": str(route.id),
            "departure_time": "09:00",
            "days_of_week": [7],
            "effective_from": "2026-03-02",
        },
        format="json",
    )
    assert resp.status_code == 400


@pytest.mark.django_db
def test_schedule_exception_add(api, operator, route, member):
    schedule = ServiceSchedule.objects.create(
        operator=operator,
        route=route,
        departure_time="07:30",
        days_of_week=[0, 1],
        effective_from="2026-03-02",
    )
    as_role(api, member, "dispatcher")
    url = f"/api/v1/operators/{operator.id}/schedules/{schedule.id}/exceptions"

    resp = api.post(url, {"date": "2026-04-01", "reason": "Public holiday"}, format="json")
    assert resp.status_code == 201

    # duplicate date rejected
    assert api.post(url, {"date": "2026-04-01"}, format="json").status_code == 400
    assert ScheduleException.objects.filter(schedule=schedule).count() == 1
