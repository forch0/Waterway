"""docs/backend/14 — template resolution + operator overrides, quiet-
content boundary, delivery with channel fallback (DND scenario)."""

import datetime

import pytest
from django.core.exceptions import ValidationError
from django.test import override_settings
from django.utils import timezone

from bookings.services import confirm_booking, create_booking
from notifications.models import Notification
from notifications.services import deliver, queue_notification
from routes.models import Route
from terminals.models import Terminal
from tests.conftest import login
from trips.services import create_trip
from vessels.models import Vessel


@pytest.fixture
def trip(operator):
    a = Terminal.objects.create(operator=operator, name="Marina")
    b = Terminal.objects.create(operator=operator, name="Ikorodu")
    route = Route.objects.create(
        operator=operator, origin=a, destination=b, name="M-IKD", estimated_duration_minutes=45
    )
    vessel = Vessel.objects.create(operator=operator, name="MV A", capacity=50)
    return create_trip(
        operator=operator,
        route=route,
        vessel=vessel,
        departure_at=timezone.now() + datetime.timedelta(hours=4),
    )


def dispatcher(api, member):
    user, _ = member("dispatcher", email="disp-ntf@test.dev")
    login(api, user.email)
    return user


@pytest.mark.django_db
def test_default_template_renders_and_delivers(api, operator, member):
    dispatcher(api, member)
    resp = api.post(
        f"/api/v1/operators/{operator.id}/notifications/test",
        {
            "code": "booking_confirmed",
            "recipient_phone": "+234800",
            "context": {"booking_ref": "bk_x", "departure": "tomorrow 7am", "tickets": "2"},
        },
        format="json",
    )
    assert resp.status_code == 201
    assert resp.data["status"] == "sent"
    assert "Alpha Ferries" in resp.data["body"]  # brand injected
    assert "bk_x" in resp.data["body"]


@pytest.mark.django_db
def test_operator_template_override(api, operator, member):
    dispatcher(api, member)
    resp = api.put(
        f"/api/v1/operators/{operator.id}/notification-templates",
        {
            "code": "booking_confirmed",
            "channel": "sms",
            "body": "Hello from {{brand}} — see you at {{departure}}!",
        },
        format="json",
    )
    assert resp.status_code == 201

    resp = api.post(
        f"/api/v1/operators/{operator.id}/notifications/test",
        {
            "code": "booking_confirmed",
            "recipient_phone": "+234800",
            "context": {"departure": "6am", "booking_ref": "x", "tickets": "1"},
        },
        format="json",
    )
    assert "Hello from Alpha Ferries" in resp.data["body"]


@pytest.mark.django_db
def test_unknown_template_code_refused(operator):
    # the registry is the quiet-content boundary — no invented codes
    with pytest.raises(ValidationError):
        queue_notification(
            operator=operator, code="leak_manifest_data", context={}, recipient_phone="1"
        )


@pytest.mark.django_db
@override_settings(NOTIFICATION_CHANNEL="fail_sms")
def test_channel_fallback_on_carrier_rejection(operator):
    """SMS silently filtered (DND) → falls back to email — the Nigeria
    deliverability scenario from the PRD."""
    notification = queue_notification(
        operator=operator,
        code="booking_confirmed",
        context={"booking_ref": "bk_y", "departure": "x", "tickets": "1"},
        recipient_phone="+234800",
        recipient_email="ada@example.com",
    )
    notification = deliver(notification)
    assert notification.status == "sent"
    assert notification.channel == "email"
    assert len(notification.attempts) == 2
    assert notification.attempts[0]["channel"] == "sms"
    assert notification.attempts[0]["ok"] is False


@pytest.mark.django_db
@override_settings(NOTIFICATION_CHANNEL="fail")
def test_no_reachable_channel_marks_failed(operator):
    notification = queue_notification(
        operator=operator,
        code="booking_confirmed",
        context={"booking_ref": "b", "departure": "x", "tickets": "1"},
        recipient_phone="+234800",
    )
    notification = deliver(notification)
    assert notification.status == "failed"


@pytest.mark.django_db
def test_booking_confirmation_fires_notification(api, operator, trip):
    booking = create_booking(
        operator=operator,
        trip=trip,
        passengers=[{"full_name": "Ada"}],
        channel="online",
        contact_name="Ada",
        contact_phone="+234999",
    )
    confirm_booking(booking)
    notification = Notification.objects.for_operator(operator).get()
    assert notification.template_code == "booking_confirmed"
    assert notification.status == "sent"
    assert notification.recipient_phone == "+234999"
    assert notification.related_object_id == str(booking.pk)
