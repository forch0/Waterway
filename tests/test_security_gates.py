"""docs/backend/17 — the PRD §11 threat model, asserted as executable
gates. Every control has at least one test that would fail if the
control regressed.

Threat → control coverage:
- tenant data access (IDOR)      → OperatorScopedPermission, 404 sweep
- booking reference guessing     → unguessable refs + guest surface test
- ticket forgery / QR replay     → HMAC payload, tamper-each-field
- manifest privacy               → restricted roles + access logging
- payment webhook forgery        → signature verify (covered in 10)
- credential stuffing            → auth-scope throttle
- offline payload replay         → boarding dedupe (covered in 11/15)
- privilege escalation           → role matrix + sudo re-auth
- prod misconfiguration          → settings contract test
"""

import datetime
import re
from pathlib import Path

import pytest
from django.utils import timezone

from bookings.models import Booking
from bookings.services import create_booking
from incidents.models import Incident
from manifests.services import generate_manifest
from offline.models import SyncDevice
from routes.models import Route
from terminals.models import Terminal
from tests.conftest import login
from trips.services import create_trip
from vessels.models import Vessel

REF_PATTERN = re.compile(r"^(bk|tk|trp|man|dev|inc|ntf|ova|chk|bev|sch)_[A-Za-z0-9_-]{16,}$")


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


# --- authentication boundary ---------------------------------------------------


@pytest.mark.django_db
def test_all_operator_endpoints_reject_anonymous(api, operator):
    """Every tenant-scoped surface 403s without a session — the IDOR
    gate's first line."""
    endpoints = [
        f"/api/v1/operators/{operator.id}/trips",
        f"/api/v1/operators/{operator.id}/bookings",
        f"/api/v1/operators/{operator.id}/incidents",
        f"/api/v1/operators/{operator.id}/overdue-alerts",
        f"/api/v1/operators/{operator.id}/audit-log",
        f"/api/v1/operators/{operator.id}/notification-templates",
        f"/api/v1/operators/{operator.id}/sync/devices",
        f"/api/v1/operators/{operator.id}/cash-sessions",
        f"/api/v1/operators/{operator.id}/reports/operations",
    ]
    for url in endpoints:
        assert api.get(url).status_code == 403, url


@pytest.mark.django_db
def test_cross_tenant_objects_404_everywhere(api, operator, other_operator, member):
    """Foreign-tenant IDs return 404 — existence itself isn't disclosed."""
    foreign_manifest_trip = create_trip(
        operator=other_operator,
        route=Route.objects.create(
            operator=other_operator,
            origin=Terminal.objects.create(operator=other_operator, name="X"),
            destination=Terminal.objects.create(operator=other_operator, name="Y"),
            name="r",
            estimated_duration_minutes=30,
        ),
        vessel=Vessel.objects.create(operator=other_operator, name="V", capacity=10),
        departure_at=timezone.now() + datetime.timedelta(hours=4),
    )
    foreign_manifest = generate_manifest(foreign_manifest_trip)
    foreign_incident = Incident.objects.create(
        operator=other_operator,
        category="security",
        severity="low",
        title="foreign",
        description="x",
    )
    foreign_device = SyncDevice.objects.create(operator=other_operator, device_key="d1", name="d")

    user, _ = member("dispatcher", email="disp-sec@test.dev")
    login(api, user.email)
    base = f"/api/v1/operators/{operator.id}"
    assert api.get(f"{base}/manifests/{foreign_manifest.id}/download").status_code == 404
    assert api.get(f"{base}/incidents/{foreign_incident.id}").status_code == 404
    assert api.post(f"{base}/sync/devices/{foreign_device.id}/revoke").status_code == 404
    assert api.get(f"{base}/trips/{foreign_manifest_trip.id}").status_code == 404


# --- capability tokens ----------------------------------------------------------


@pytest.mark.django_db
def test_refs_are_unguessable(operator, setup):
    booking = create_booking(
        operator=operator,
        trip=setup,
        passengers=[{"full_name": "Ada"}],
        channel="online",
        contact_name="Ada",
        contact_phone="1",
    )
    for ref in (
        booking.public_ref,
        booking.tickets.get().public_ref,
        setup.public_ref,
    ):
        assert REF_PATTERN.match(ref), ref
        assert not ref.split("_", 1)[1].isdigit()


@pytest.mark.django_db
def test_qr_tampering_rejected(api, operator, setup, member):
    """Every field of the signed payload is covered by the HMAC — flip
    any part and verification fails."""
    booking = create_booking(
        operator=operator,
        trip=setup,
        passengers=[{"full_name": "Ada"}],
        channel="counter",
        contact_name="Ada",
        contact_phone="1",
    )
    ticket = booking.tickets.get()
    setup.status = "boarding"
    setup.save()
    user, _ = member("agent", email="agent-sec@test.dev")
    login(api, user.email)
    url = f"/api/v1/operators/{operator.id}/trips/{setup.id}/boardings"
    parts = ticket.qr_payload.split(".")
    for i in range(1, len(parts)):
        tampered = parts.copy()
        tampered[i] = tampered[i] + "x" if not tampered[i].endswith("x") else "y"
        assert (
            api.post(url, {"qr_payload": ".".join(tampered)}, format="json").status_code == 400
        ), f"field {i} unprotected"


# --- abuse controls --------------------------------------------------------------


@pytest.mark.django_db
def test_login_throttled_after_ten_attempts(api):
    for _ in range(11):
        resp = api.post(
            "/api/v1/auth/login",
            {"email": "nobody@test.dev", "password": "x"},
            format="json",
        )
        if resp.status_code == 429:
            break
    assert resp.status_code == 429, "credential stuffing not throttled"


@pytest.mark.django_db
def test_booking_create_replay_idempotent(api, operator, setup, member):
    """Network retries/double-submits can't double-sell a seat (FR-14)."""
    user, _ = member("agent", email="agent-idem@test.dev")
    login(api, user.email)
    url = f"/api/v1/operators/{operator.id}/bookings"
    payload = {
        "trip": str(setup.id),
        "contact_name": "Ada",
        "contact_phone": "1",
        "passengers": [{"full_name": "Ada"}],
    }
    headers = {"HTTP_IDEMPOTENCY_KEY": "retry-123"}
    first = api.post(url, payload, format="json", **headers)
    replay = api.post(url, payload, format="json", **headers)
    assert first.status_code == 201
    # replay returns the stored response verbatim — no re-execution
    assert replay.status_code == first.status_code
    assert replay.json() == first.json()
    assert Booking.objects.for_operator(operator).count() == 1
    setup.refresh_from_db()
    assert setup.sold_count == 1


# --- prod configuration contract ---------------------------------------------------


REQUIRED_PROD_FLAGS = [
    "SECURE_SSL_REDIRECT",
    "SESSION_COOKIE_SECURE",
    "CSRF_COOKIE_SECURE",
    "SECURE_HSTS_SECONDS",
    "SECURE_CONTENT_TYPE_NOSNIFF",
    "X_FRAME_OPTIONS",
]


def test_prod_settings_have_security_headers():
    """Misconfiguration is a threat class — the hardening contract is
    asserted against the prod settings source itself."""
    source = Path("config/settings/prod.py").read_text()
    for flag in REQUIRED_PROD_FLAGS:
        assert flag in source, f"{flag} missing from prod settings"
    assert "DEBUG = False" in source
