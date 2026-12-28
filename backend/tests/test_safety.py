"""docs/backend/08 — checklists, holds, corrective actions, departure gate."""

import datetime

import pytest
from django.utils import timezone

from crew.models import CrewMember
from routes.models import Route
from safety.models import (
    ChecklistTemplate,
    ChecklistTemplateItem,
    CorrectiveAction,
    SafetyHold,
)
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
    vessel = Vessel.objects.create(operator=operator, name="MV X", capacity=30)
    captain = CrewMember.objects.create(
        operator=operator, full_name="Capt", phone="1", crew_role="captain"
    )
    template = ChecklistTemplate.objects.create(operator=operator, name="Pre-departure")
    item1 = ChecklistTemplateItem.objects.create(
        operator=operator, template=template, label="Life jackets", sequence=1
    )
    item2 = ChecklistTemplateItem.objects.create(
        operator=operator, template=template, label="Bilge check", sequence=2
    )
    trip = create_trip(
        operator=operator,
        route=route,
        vessel=vessel,
        departure_at=timezone.now() + datetime.timedelta(hours=2),
    )
    trip.crew_assignments.create(operator=operator, trip=trip, crew_member=captain)
    return {
        "trip": trip,
        "template": template,
        "items": [item1, item2],
        "captain": captain,
    }


def as_role(api, member, role):
    user, _ = member(role, email=f"{role}-safety@test.dev")
    if role == "owner":
        confirmed_totp(user)
    login(api, user.email)


def transition(api, operator, trip, to):
    return api.post(
        f"/api/v1/operators/{operator.id}/trips/{trip.id}/transition",
        {"to": to},
        format="json",
    )


def run_checklist(api, operator, trip, items, pass_all=True):
    api.post(f"/api/v1/operators/{operator.id}/trips/{trip.id}/checklist")
    run = trip.checklist_run
    api.post(
        f"/api/v1/operators/{operator.id}/checklist-runs/{run.id}/submit",
        {
            "results": [
                {"item": str(i.id), "passed": pass_all, "note": "ok" if pass_all else "bad"}
                for i in items
            ]
        },
        format="json",
    )
    trip.refresh_from_db()


@pytest.mark.django_db
def test_checklist_gates_departure(api, operator, setup, member):
    trip, items = setup["trip"], setup["items"]
    as_role(api, member, "dispatcher")

    transition(api, operator, trip, "boarding")
    transition(api, operator, trip, "ready")
    resp = transition(api, operator, trip, "departed")
    assert resp.status_code == 400
    assert "checklist_not_started" in str(resp.data)

    run_checklist(api, operator, trip, items)
    resp = transition(api, operator, trip, "departed")
    assert resp.status_code == 200


@pytest.mark.django_db
def test_failed_run_blocks_and_spawns_corrective_action(api, operator, setup, member):
    trip, items = setup["trip"], setup["items"]
    as_role(api, member, "dispatcher")

    api.post(f"/api/v1/operators/{operator.id}/trips/{trip.id}/checklist")
    run = trip.checklist_run
    api.post(
        f"/api/v1/operators/{operator.id}/checklist-runs/{run.id}/submit",
        {
            "results": [
                {"item": str(items[0].id), "passed": True},
                {"item": str(items[1].id), "passed": False, "note": "Bilge water"},
            ]
        },
        format="json",
    )
    run.refresh_from_db()
    assert run.status == "failed"
    assert CorrectiveAction.objects.filter(trip=trip).count() == 1

    transition(api, operator, trip, "boarding")
    transition(api, operator, trip, "ready")
    resp = transition(api, operator, trip, "departed")
    assert "checklist_failed" in str(resp.data)


@pytest.mark.django_db
def test_fail_without_note_rejected(api, operator, setup, member):
    trip, items = setup["trip"], setup["items"]
    as_role(api, member, "crew")
    api.post(f"/api/v1/operators/{operator.id}/trips/{trip.id}/checklist")
    run = trip.checklist_run
    resp = api.post(
        f"/api/v1/operators/{operator.id}/checklist-runs/{run.id}/submit",
        {"results": [{"item": str(i.id), "passed": False} for i in items]},
        format="json",
    )
    assert resp.status_code == 400


@pytest.mark.django_db
def test_hold_blocks_until_lifted(api, operator, setup, member):
    trip, items = setup["trip"], setup["items"]
    as_role(api, member, "dispatcher")

    api.post(
        f"/api/v1/operators/{operator.id}/trips/{trip.id}/holds",
        {"reason": "Weather hold"},
        format="json",
    )
    run_checklist(api, operator, trip, items)

    transition(api, operator, trip, "boarding")
    transition(api, operator, trip, "ready")
    resp = transition(api, operator, trip, "departed")
    assert "safety_hold_open" in str(resp.data)

    hold = SafetyHold.objects.get(trip=trip)
    api.post(f"/api/v1/operators/{operator.id}/holds/{hold.id}/lift")
    resp = transition(api, operator, trip, "departed")
    assert resp.status_code == 200


@pytest.mark.django_db
def test_no_template_configured_skips_gate(operator, member):
    """Operators without checklist config aren't forced through one."""
    a = Terminal.objects.create(operator=operator, name="X")
    b = Terminal.objects.create(operator=operator, name="Y")
    route = Route.objects.create(
        operator=operator,
        origin=a,
        destination=b,
        name="r",
        estimated_duration_minutes=30,
    )
    vessel = Vessel.objects.create(operator=operator, name="V", capacity=10)
    captain = CrewMember.objects.create(
        operator=operator, full_name="c", phone="1", crew_role="captain"
    )
    trip = create_trip(
        operator=operator,
        route=route,
        vessel=vessel,
        departure_at=timezone.now() + datetime.timedelta(hours=1),
    )
    trip.crew_assignments.create(operator=operator, trip=trip, crew_member=captain)
    assert trip.readiness_errors() == []
