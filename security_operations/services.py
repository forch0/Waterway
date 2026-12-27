"""Trip-monitoring orchestration (12 doc).

Overdue rule (PRD §7.10): only DEPARTED trips past ``arrival_est`` + the
operator's configured grace can alert — a trip that never departed never
fires a false "overdue". An ``arrived_safe`` crew check-in auto-resolves
the open alert; otherwise ack/resolve are manual — no auto-dispatch.
"""

import datetime

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from operators.models import OperatorSetting
from trips.models import Trip, TripCrewAssignment

from .models import OverdueAlert, TripCheckIn

DEFAULT_GRACE_MINUTES = 15


def overdue_grace_minutes(operator) -> int:
    """Per-operator grace after arrival_est — OperatorSetting, not code."""
    try:
        setting = OperatorSetting.objects.get(operator=operator, key="overdue_grace_minutes")
        return int(setting.value.get("minutes", DEFAULT_GRACE_MINUTES))
    except (OperatorSetting.DoesNotExist, AttributeError, TypeError, ValueError):
        return DEFAULT_GRACE_MINUTES


@transaction.atomic
def record_checkin(
    *,
    operator,
    trip: Trip,
    kind: str,
    method: str,
    reported_by=None,
    assignment=None,
    reported_phone: str = "",
    note: str = "",
    occurred_at=None,
) -> TripCheckIn:
    if trip.operator_id != operator.id:
        raise ValidationError("Trip belongs to another operator.")
    if trip.status not in (Trip.Status.DEPARTED, Trip.Status.ARRIVED):
        raise ValidationError(f"Check-ins only apply to underway trips ({trip.status}).")
    checkin = TripCheckIn.objects.create(
        operator=operator,
        trip=trip,
        assignment=assignment,
        kind=kind,
        method=method,
        reported_by=reported_by,
        reported_phone=reported_phone,
        note=note,
        occurred_at=occurred_at or timezone.now(),
    )
    if kind == TripCheckIn.Kind.ARRIVED_SAFE:
        # The crew themselves confirmed arrival — resolve the open alert.
        trip.overdue_alerts.filter(
            status__in=(OverdueAlert.Status.OPEN, OverdueAlert.Status.ACKNOWLEDGED)
        ).update(
            status=OverdueAlert.Status.RESOLVED,
            resolution=OverdueAlert.Resolution.ARRIVED,
            resolved_at=timezone.now(),
        )
    return checkin


@transaction.atomic
def record_sms_checkin(*, code: str, kind: str, phone: str = "", body: str = "") -> TripCheckIn:
    """Feature-phone path: crew texts e.g. ``ARRIVED <sms_code>``."""
    assignment = (
        TripCrewAssignment.objects.filter(sms_code=code.upper().strip())
        .select_related("trip", "trip__operator", "crew_member")
        .first()
    )
    if assignment is None:
        raise ValidationError("Unknown check-in code.")
    if phone and assignment.crew_member.phone and phone != assignment.crew_member.phone:
        # Not a hard failure — SIMs are shared — but keep the mismatch.
        reported_phone = phone
    else:
        reported_phone = phone or assignment.crew_member.phone
    return record_checkin(
        operator=assignment.trip.operator,
        trip=assignment.trip,
        kind=kind,
        method=TripCheckIn.Method.SMS,
        assignment=assignment,
        reported_phone=reported_phone,
        note=body[:255],
    )


@transaction.atomic
def detect_overdue(now=None) -> list[OverdueAlert]:
    """Scan for departed trips past arrival_est + grace. Beat calls this
    every minute; it is also reachable via the staff ``scan`` endpoint
    for on-demand checks and drills."""
    now = now or timezone.now()
    alerts = []
    trips = (
        Trip.objects.filter(status=Trip.Status.DEPARTED, arrival_est__lt=now)
        .select_related("operator")
        .exclude(checkins__kind=TripCheckIn.Kind.ARRIVED_SAFE)
    )
    for trip in trips:
        deadline = trip.arrival_est + datetime.timedelta(
            minutes=overdue_grace_minutes(trip.operator)
        )
        if now < deadline:
            continue
        if trip.overdue_alerts.filter(
            status__in=(OverdueAlert.Status.OPEN, OverdueAlert.Status.ACKNOWLEDGED)
        ).exists():
            continue
        alert = OverdueAlert.objects.create(operator=trip.operator, trip=trip)
        _notify_escalation_contacts(trip, alert)
        alerts.append(alert)
    return alerts


def _notify_escalation_contacts(trip: Trip, alert: OverdueAlert) -> None:
    """Ping the operator's escalation contacts — human-in-the-loop: we
    alert *people*, we never auto-dispatch (PRD §7.10)."""
    from notifications.services import notify

    for contact in trip.operator.escalation_contacts.all():
        try:
            notify(
                operator=trip.operator,
                code="overdue_alert",
                context={
                    "trip_ref": trip.public_ref,
                    "contact_name": contact.name,
                },
                recipient_phone=contact.phone,
                recipient_email=contact.email,
                related=alert,
            )
        except Exception:
            import logging

            logging.getLogger(__name__).exception("overdue_alert notify failed")


@transaction.atomic
def acknowledge_alert(alert: OverdueAlert, *, user) -> OverdueAlert:
    if alert.status != OverdueAlert.Status.OPEN:
        raise ValidationError(f"Alert is {alert.status}, not open.")
    alert.status = OverdueAlert.Status.ACKNOWLEDGED
    alert.acknowledged_by = user
    alert.acknowledged_at = timezone.now()
    alert.save(update_fields=["status", "acknowledged_by", "acknowledged_at", "updated_at"])
    return alert


@transaction.atomic
def resolve_alert(alert: OverdueAlert, *, user, resolution: str, notes: str = "") -> OverdueAlert:
    if alert.status == OverdueAlert.Status.RESOLVED:
        raise ValidationError("Alert already resolved.")
    alert.status = OverdueAlert.Status.RESOLVED
    alert.resolution = resolution
    alert.resolved_by = user
    alert.resolved_at = timezone.now()
    alert.notes = notes
    alert.save(
        update_fields=["status", "resolution", "resolved_by", "resolved_at", "notes", "updated_at"]
    )
    return alert
