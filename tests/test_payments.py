"""docs/backend/10 — payments: cash sessions, refunds, webhooks,
booking confirmation."""

import datetime
import hmac
import json
from hashlib import sha256

import pytest
from django.utils import timezone

from bookings.services import create_booking
from payments.services import close_till, open_till, record_payment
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
    vessel = Vessel.objects.create(operator=operator, name="MV A", capacity=50)
    trip = create_trip(
        operator=operator,
        route=route,
        vessel=vessel,
        departure_at=timezone.now() + datetime.timedelta(hours=4),
    )
    return trip


@pytest.fixture
def booking(operator, setup):
    return create_booking(
        operator=operator,
        trip=setup,
        passengers=[{"full_name": "Ada", "category": "adult"}],
        channel="counter",
        contact_name="Ada",
        contact_phone="1",
    )


def agent(api, member):
    user, _ = member("agent", email="agent-pay@test.dev")
    login(api, user.email)
    return user


def owner(api, member):
    user, _ = member("owner", email="owner-pay@test.dev")
    confirmed_totp(user)
    login(api, user.email)
    return user


# --- cash session ------------------------------------------------------------


@pytest.mark.django_db
def test_cash_payment_requires_open_till(api, operator, booking, member):
    agent(api, member)
    resp = api.post(
        f"/api/v1/operators/{operator.id}/bookings/{booking.id}/payments",
        {"provider": "cash"},
        format="json",
    )
    assert resp.status_code == 400

    # open till → pay succeeds → booking confirmed
    api.post(
        f"/api/v1/operators/{operator.id}/cash-sessions",
        {"opening_float_minor": 50000},
        format="json",
    )
    resp = api.post(
        f"/api/v1/operators/{operator.id}/bookings/{booking.id}/payments",
        {"provider": "cash"},
        format="json",
    )
    assert resp.status_code == 201
    assert resp.data["status"] == "succeeded"
    booking.refresh_from_db()
    assert booking.status == "confirmed"


@pytest.mark.django_db
def test_one_open_session_per_agent(api, operator, member):
    agent(api, member)
    url = f"/api/v1/operators/{operator.id}/cash-sessions"
    assert api.post(url, {"opening_float_minor": 0}, format="json").status_code == 201
    assert api.post(url, {"opening_float_minor": 0}, format="json").status_code == 400


@pytest.mark.django_db
def test_till_reconciliation_variance(api, operator, booking, member):
    user = agent(api, member)
    session = open_till(operator=operator, agent=user, opening_float_minor=50000)
    record_payment(
        operator=operator,
        booking=booking,
        provider_code="cash",
        recorded_by=user,
    )

    resp = api.post(
        f"/api/v1/operators/{operator.id}/cash-sessions/{session.id}/close",
        {"declared_closing_minor": 200000},
        format="json",
    )
    assert resp.status_code == 200
    # expected = 50000 float + 150000 fare; declared 200000 → exact
    assert resp.data["expected_closing_minor"] == 200000
    assert resp.data["variance_minor"] == 0


@pytest.mark.django_db
def test_till_variance_flagged(api, operator, member):
    user = agent(api, member)
    session = open_till(operator=operator, agent=user, opening_float_minor=50000)
    session = close_till(session, declared_closing_minor=40000)
    assert session.variance_minor == -10000  # short


# --- refunds -------------------------------------------------------------------


@pytest.mark.django_db
def test_refund_request_and_process(api, operator, booking, member):
    user = agent(api, member)
    open_till(operator=operator, agent=user)
    payment = record_payment(
        operator=operator,
        booking=booking,
        provider_code="cash",
        recorded_by=user,
    )

    resp = api.post(
        f"/api/v1/operators/{operator.id}/payments/{payment.id}/refunds",
        {"amount_minor": 50000, "reason": "Passenger no-show"},
        format="json",
    )
    assert resp.status_code == 201
    refund_id = resp.data["id"]

    # agent can't process — owner must approve
    assert (
        api.post(f"/api/v1/operators/{operator.id}/refunds/{refund_id}/process").status_code == 403
    )

    owner(api, member)
    resp = api.post(f"/api/v1/operators/{operator.id}/refunds/{refund_id}/process")
    assert resp.status_code == 200
    assert resp.data["status"] == "succeeded"
    payment.refresh_from_db()
    assert payment.status == "partially_refunded"

    # over-refunding rejected
    resp = api.post(
        f"/api/v1/operators/{operator.id}/payments/{payment.id}/refunds",
        {"amount_minor": 200000},
        format="json",
    )
    assert resp.status_code == 400


# --- webhooks -------------------------------------------------------------------


@pytest.mark.django_db
def test_sandbox_webhook_confirms_booking(api, operator, booking, member):
    user = agent(api, member)
    payment = record_payment(
        operator=operator,
        booking=booking,
        provider_code="sandbox",
        recorded_by=user,
    )
    assert payment.status == "initiated"
    booking.refresh_from_db()
    assert booking.status == "pending"

    body = json.dumps({"provider_ref": payment.provider_ref, "status": "succeeded"}).encode()
    sig = hmac.new(b"test-secret", body, sha256).hexdigest()
    resp = api.post(
        "/api/v1/webhooks/payments/sandbox",
        body,
        content_type="application/json",
        HTTP_X_SIGNATURE=sig,
    )
    assert resp.status_code == 204
    payment.refresh_from_db()
    assert payment.status == "succeeded"
    booking.refresh_from_db()
    assert booking.status == "confirmed"

    # replay — no-op
    api.post(
        "/api/v1/webhooks/payments/sandbox",
        body,
        content_type="application/json",
        HTTP_X_SIGNATURE=sig,
    )


@pytest.mark.django_db
def test_webhook_bad_signature_rejected(api, operator, booking, member):
    user = agent(api, member)
    payment = record_payment(
        operator=operator,
        booking=booking,
        provider_code="sandbox",
        recorded_by=user,
    )
    body = json.dumps({"provider_ref": payment.provider_ref, "status": "succeeded"}).encode()
    resp = api.post(
        "/api/v1/webhooks/payments/sandbox",
        body,
        content_type="application/json",
        HTTP_X_SIGNATURE="deadbeef",
    )
    assert resp.status_code == 401
    payment.refresh_from_db()
    assert payment.status == "initiated"
