"""Incident + notice orchestration (13 doc)."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import Incident, RouteNotice

OPEN_STATUSES = (Incident.Status.REPORTED, Incident.Status.VERIFIED)


@transaction.atomic
def report_incident(
    *, operator, reported_by, trip=None, category, severity, title, description, occurred_at=None
) -> Incident:
    if trip is not None and trip.operator_id != operator.id:
        raise ValidationError("Trip belongs to another operator.")
    return Incident.objects.create(
        operator=operator,
        trip=trip,
        category=category,
        severity=severity,
        title=title,
        description=description,
        occurred_at=occurred_at,
        reported_by=reported_by,
    )


@transaction.atomic
def verify_incident(incident: Incident, *, user) -> Incident:
    """An unverified report becomes a verified incident — explicit human
    confirmation; the record keeps who and when (PRD §11.3)."""
    if incident.status != Incident.Status.REPORTED:
        raise ValidationError(f"Incident is {incident.status}, not awaiting verification.")
    incident.status = Incident.Status.VERIFIED
    incident.verified_by = user
    incident.verified_at = timezone.now()
    incident.save(update_fields=["status", "verified_by", "verified_at", "updated_at"])
    return incident


@transaction.atomic
def resolve_incident(incident: Incident, *, user, notes: str = "") -> Incident:
    if incident.status not in OPEN_STATUSES:
        raise ValidationError(f"Incident is {incident.status}, not open.")
    incident.status = Incident.Status.RESOLVED
    incident.resolved_by = user
    incident.resolved_at = timezone.now()
    incident.resolution_notes = notes
    incident.save(
        update_fields=["status", "resolved_by", "resolved_at", "resolution_notes", "updated_at"]
    )
    return incident


@transaction.atomic
def dismiss_incident(incident: Incident, *, user, notes: str = "") -> Incident:
    """Report doesn't hold up — recorded as dismissed, never deleted."""
    if incident.status != Incident.Status.REPORTED:
        raise ValidationError(f"Only unverified reports can be dismissed ({incident.status}).")
    incident.status = Incident.Status.DISMISSED
    incident.resolved_by = user
    incident.resolved_at = timezone.now()
    incident.resolution_notes = notes
    incident.save(
        update_fields=["status", "resolved_by", "resolved_at", "resolution_notes", "updated_at"]
    )
    return incident


def active_notices(operator, *, route=None, public_only=True):
    """Published, unexpired notices — expired rows never leak into the
    public surface (stale safety claims are worse than none)."""
    qs = RouteNotice.objects.for_operator(operator)
    if public_only:
        qs = qs.filter(is_published=True, expires_at__gt=timezone.now())
    if route is not None:
        from django.db.models import Q

        qs = qs.filter(Q(route=route) | Q(route__isnull=True))
    return qs
