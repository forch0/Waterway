"""Trip orchestration — creation, schedule materialisation, state
transitions, crew assignment, dispatch readiness (07 doc)."""

import datetime
import zoneinfo

from django.core.exceptions import ValidationError
from django.utils import timezone

from core.models import ReferenceData
from crew.models import CrewMember
from schedules.models import ServiceSchedule
from vessels.models import Vessel

from .models import LIVE_TRIP_STATUSES, Trip, TripCrewAssignment

CREW_CAPACITY_ROLES = "crew_role"


def skipper_role_codes() -> set[str]:
    """Crew roles flagged as required-for-departure — ReferenceData,
    not code (FR-16)."""
    return set(
        ReferenceData.objects.filter(
            kind=CREW_CAPACITY_ROLES,
            is_active=True,
            metadata__requires_for_departure=True,
        ).values_list("code", flat=True)
    )


def readiness_errors(trip: Trip) -> list[str]:
    """Why ``trip`` can't go to ``departed`` (PRD §7.4/§7.5): dispatchable
    vessel, required crew, passed pre-departure checklist, no open hold."""
    errors = []
    if not trip.vessel.is_dispatchable:
        errors.append("vessel_not_dispatchable")
    required = skipper_role_codes()
    if required:
        assigned = set(
            trip.crew_assignments.filter(crew_member__status=CrewMember.Status.ACTIVE).values_list(
                "crew_member__crew_role", flat=True
            )
        )
        missing = required - assigned
        if missing:
            errors.append("missing_required_crew:" + ",".join(sorted(missing)))

    # Safety gates (docs/backend/08). A checklist is required only when the
    # operator has configured a template for the vessel; an open hold
    # always blocks departure.
    from safety.services import resolve_template

    if resolve_template(trip.operator, trip.vessel) is not None:
        run = getattr(trip, "checklist_run", None)
        if run is None:
            errors.append("checklist_not_started")
        elif run.status != "passed":
            errors.append(f"checklist_{run.status}")
    if trip.holds.filter(status="open").exists():
        errors.append("safety_hold_open")
    return errors


def create_trip(
    *,
    operator,
    route,
    vessel,
    departure_at,
    arrival_est=None,
    schedule=None,
    capacity=None,
    sales_cutoff_minutes=30,
) -> Trip:
    """Create a trip; the vessel-overlap exclusion constraint rejects
    double-booking at the DB level."""
    if route.operator_id != operator.id or vessel.operator_id != operator.id:
        raise ValidationError("Route and vessel must belong to this operator.")
    if arrival_est is None:
        if not route.estimated_duration_minutes:
            raise ValidationError("arrival_est required — route has no estimated duration.")
        arrival_est = departure_at + datetime.timedelta(minutes=route.estimated_duration_minutes)
    if capacity is None:
        capacity = (
            schedule.capacity_override
            if schedule and schedule.capacity_override
            else vessel.capacity
        )
    if capacity > vessel.capacity:
        raise ValidationError("capacity cannot exceed vessel capacity.")
    return Trip.objects.create(
        operator=operator,
        route=route,
        vessel=vessel,
        schedule=schedule,
        departure_at=departure_at,
        arrival_est=arrival_est,
        capacity=capacity,
        sales_cutoff_minutes=sales_cutoff_minutes,
    )


def transition(trip: Trip, to_status: str, *, actor=None, reason="") -> Trip:
    """Apply a state-machine transition; readiness is enforced for
    ``departed`` (PRD §7.5)."""
    allowed = Trip.TRANSITIONS.get(trip.status, set())
    if to_status not in allowed:
        raise ValidationError(f"Cannot transition {trip.status} → {to_status}.")

    # Update only transition-owned fields — a full-instance save here
    # could clobber concurrent writes like booking's sold_count bump.
    fields = ["status", "updated_at"]
    if to_status == Trip.Status.DEPARTED:
        errors = readiness_errors(trip)
        if errors:
            raise ValidationError({"readiness": errors})
        trip.departed_at = timezone.now()
        fields.append("departed_at")
    elif to_status == Trip.Status.ARRIVED:
        trip.arrived_at = timezone.now()
        fields.append("arrived_at")
    elif to_status == Trip.Status.CLOSED:
        trip.closed_at = timezone.now()
        fields.append("closed_at")
    elif to_status == Trip.Status.CANCELLED:
        trip.cancel_reason = reason
        fields.append("cancel_reason")

    trip.status = to_status
    trip.save(update_fields=fields)
    return trip


def assign_crew(trip: Trip, crew_member: CrewMember, *, actor=None) -> TripCrewAssignment:
    """Bind crew to a trip — rejects overlap with other live trips."""
    if crew_member.operator_id != trip.operator_id:
        raise ValidationError("Crew member belongs to another operator.")
    if crew_member.status != CrewMember.Status.ACTIVE:
        raise ValidationError("Crew member is not active.")

    overlapping = (
        Trip.objects.for_operator(trip.operator)
        .filter(window__overlap=trip.window, status__in=LIVE_TRIP_STATUSES)
        .exclude(pk=trip.pk)
    )
    if TripCrewAssignment.objects.filter(crew_member=crew_member, trip__in=overlapping).exists():
        raise ValidationError("Crew member is already assigned to an overlapping trip.")
    return TripCrewAssignment.objects.create(
        operator=trip.operator, trip=trip, crew_member=crew_member
    )


def generate_trips(schedule: ServiceSchedule, start_date, end_date) -> list[Trip]:
    """Materialise trips from a schedule for a date range, honouring
    days_of_week and ScheduleException cancellations."""
    if not schedule.is_active:
        raise ValidationError("Schedule is inactive.")
    exceptions = set(schedule.exceptions.values_list("date", flat=True))
    vessel = _default_vessel(schedule)
    if vessel is None:
        raise ValidationError(
            "No vessel available — pass a vessel or set one on the schedule's route."
        )

    trips = []
    day = start_date
    while day <= end_date:
        if day.weekday() in schedule.days_of_week and day not in exceptions:
            if schedule.effective_from and day < schedule.effective_from:
                day += datetime.timedelta(days=1)
                continue
            if schedule.effective_until and day > schedule.effective_until:
                break
            # departure_time is local to the operator's configured tz;
            # unrefreshed instances may still hold the raw string.
            dep_time = schedule.departure_time
            if isinstance(dep_time, str):
                dep_time = datetime.time.fromisoformat(dep_time)
            local_dt = datetime.datetime.combine(day, dep_time)
            departure_at = local_dt.replace(tzinfo=zoneinfo.ZoneInfo(schedule.operator.timezone))
            if not Trip.objects.filter(schedule=schedule, departure_at=departure_at).exists():
                trips.append(
                    create_trip(
                        operator=schedule.operator,
                        route=schedule.route,
                        vessel=vessel,
                        departure_at=departure_at,
                        schedule=schedule,
                        sales_cutoff_minutes=schedule.sales_cutoff_minutes,
                    )
                )
        day += datetime.timedelta(days=1)
    return trips


def _default_vessel(schedule: ServiceSchedule) -> Vessel | None:
    """Prefer the vessel homed at the route origin; else any dispatchable
    vessel for the operator."""
    origin = schedule.route.origin
    candidates = Vessel.objects.for_operator(schedule.operator).filter(status=Vessel.Status.ACTIVE)
    homed = candidates.filter(home_terminal=origin).first()
    return homed or candidates.first()
