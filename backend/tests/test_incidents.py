"""docs/backend/13 — restricted incident lifecycle (reported → verified →
resolved/dismissed) and expiring route notices."""

import datetime

import pytest
from django.utils import timezone

from incidents.models import Incident, RouteNotice
from routes.models import Route
from terminals.models import Terminal
from tests.conftest import confirmed_totp, login


def as_role(api, member, role, email=None):
    user, _ = member(role, email=email or f"{role}-inc@test.dev")
    if role == "owner":
        confirmed_totp(user)
    login(api, user.email)
    return user


@pytest.fixture
def route(operator):
    a = Terminal.objects.create(operator=operator, name="Marina")
    b = Terminal.objects.create(operator=operator, name="Ikorodu")
    return Route.objects.create(operator=operator, origin=a, destination=b, name="M-IKD")


def url(operator):
    return f"/api/v1/operators/{operator.id}/incidents"


def report(api, operator, **over):
    payload = {
        "category": "security",
        "severity": "high",
        "title": "Suspicious boat trailed vessel",
        "description": "Small craft followed MV A for ~10 minutes.",
    }
    payload.update(over)
    return api.post(url(operator), payload, format="json")


@pytest.mark.django_db
def test_agent_can_report_but_not_read(api, operator, member):
    as_role(api, member, "agent")
    resp = report(api, operator)
    assert resp.status_code == 201
    assert resp.data["status"] == "reported"
    assert resp.data["restricted"] is True
    # restricted surface — the reporting agent can't read it back
    assert api.get(url(operator)).status_code == 403


@pytest.mark.django_db
def test_verify_then_resolve(api, operator, member):
    as_role(api, member, "agent")
    incident_id = report(api, operator).data["id"]

    as_role(api, member, "dispatcher")
    resp = api.post(f"{url(operator)}/{incident_id}/verify")
    assert resp.status_code == 200
    assert resp.data["status"] == "verified"
    assert resp.data["verified_by_email"] is not None

    resp = api.post(
        f"{url(operator)}/{incident_id}/resolve",
        {"notes": "Reported to marine police"},
        format="json",
    )
    assert resp.status_code == 200
    assert resp.data["status"] == "resolved"

    # already resolved — can't resolve again or verify
    assert api.post(f"{url(operator)}/{incident_id}/resolve").status_code == 400
    assert api.post(f"{url(operator)}/{incident_id}/verify").status_code == 400


@pytest.mark.django_db
def test_dismiss_only_unverified(api, operator, member):
    as_role(api, member, "dispatcher")
    incident_id = report(api, operator).data["id"]
    resp = api.post(
        f"{url(operator)}/{incident_id}/dismiss",
        {"notes": "Confirmed it was a fishing charter"},
        format="json",
    )
    assert resp.status_code == 200
    incident = Incident.objects.for_operator(operator).get(pk=incident_id)
    assert incident.status == "dismissed"
    assert incident.resolution_notes != ""


@pytest.mark.django_db
def test_cross_tenant_incident_hidden(api, operator, other_operator, member):
    foreign = Incident.objects.create(
        operator=other_operator,
        category="security",
        severity="critical",
        title="other op incident",
        description="x",
        reported_by=None,
    )
    as_role(api, member, "dispatcher")
    assert api.get(f"{url(operator)}/{foreign.id}").status_code == 404
    resp = api.get(url(operator))
    assert all(r["id"] != str(foreign.id) for r in resp.data["results"])


# --- route notices -------------------------------------------------------------


@pytest.mark.django_db
def test_notice_publish_and_public_feed(api, operator, route, member):
    as_role(api, member, "dispatcher")
    resp = api.post(
        f"/api/v1/operators/{operator.id}/route-notices",
        {
            "route": str(route.id),
            "title": "Jetty maintenance Sunday",
            "body": "Expect 30min delays.",
            "severity": "warning",
            "is_published": True,
            "expires_at": (timezone.now() + datetime.timedelta(days=3)).isoformat(),
        },
        format="json",
    )
    assert resp.status_code == 201

    # public feed — no auth
    api.logout()
    resp = api.get(f"/api/v1/public/operators/{operator.id}/notices")
    assert resp.status_code == 200
    assert resp.data["results"][0]["title"] == "Jetty maintenance Sunday"


@pytest.mark.django_db
def test_expired_and_unpublished_notices_hidden_publicly(api, operator, member):
    RouteNotice.objects.create(
        operator=operator,
        title="Old notice",
        body="x",
        is_published=True,
        expires_at=timezone.now() - datetime.timedelta(hours=1),
    )
    RouteNotice.objects.create(
        operator=operator,
        title="Draft notice",
        body="x",
        is_published=False,
        expires_at=timezone.now() + datetime.timedelta(days=1),
    )
    resp = api.get(f"/api/v1/public/operators/{operator.id}/notices")
    assert resp.status_code == 200
    assert resp.data["results"] == []


@pytest.mark.django_db
def test_notice_requires_expiry(api, operator, member):
    as_role(api, member, "dispatcher")
    resp = api.post(
        f"/api/v1/operators/{operator.id}/route-notices",
        {"title": "No expiry", "body": "x", "is_published": True},
        format="json",
    )
    assert resp.status_code == 400
