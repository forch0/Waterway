"""Routes, dormant RouteStop segments, and fare rules (05 doc).

MVP is point-to-point; ``RouteStop`` exists in the schema so per-segment
journeys don't require a painful data-model retrofit later (PRD §13).
"""

from django.db import models

from core.models import PublicIdMixin, TenantScopedModel
from core.money import validate_currency


class Route(TenantScopedModel, PublicIdMixin):
    PUBLIC_REF_PREFIX = "rt_"

    origin = models.ForeignKey(
        "terminals.Terminal", on_delete=models.PROTECT, related_name="routes_from"
    )
    destination = models.ForeignKey(
        "terminals.Terminal", on_delete=models.PROTECT, related_name="routes_to"
    )
    name = models.CharField(max_length=255)
    distance_km = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    estimated_duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["operator", "origin", "destination"],
                name="uniq_route_endpoints",
            ),
            models.CheckConstraint(
                condition=~models.Q(origin=models.F("destination")),
                name="route_origin_ne_destination",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.origin.name} → {self.destination.name}"


class RouteStop(TenantScopedModel):
    """Intermediate call on a route. Dormant for MVP — schema reserved so
    per-segment capacity/boarding can layer on later (PRD §13 rule)."""

    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name="stops")
    terminal = models.ForeignKey(
        "terminals.Terminal", on_delete=models.PROTECT, related_name="route_stops"
    )
    sequence = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["sequence"]
        constraints = [
            models.UniqueConstraint(fields=["route", "sequence"], name="uniq_routestop_sequence")
        ]


class FareRule(TenantScopedModel):
    """Effective-dated fare for a route + passenger category.

    ``passenger_category`` references a ``kind=passenger_category`` row in
    ``core.ReferenceData`` — configurable per jurisdiction (FR-16).
    """

    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name="fare_rules")
    passenger_category = models.CharField(max_length=64)
    amount_minor = models.BigIntegerField()
    currency = models.CharField(max_length=3, validators=[validate_currency])
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["route", "passenger_category", "-effective_from"]

    def clean(self):
        """Reject overlapping effective windows for the same
        (route, category) pair."""
        if not self.route_id:
            return
        window = FareRule.objects.filter(
            route=self.route,
            passenger_category=self.passenger_category,
            is_active=True,
        ).exclude(pk=self.pk)
        if self.effective_to:
            window = window.filter(
                models.Q(effective_to__isnull=True)
                | models.Q(effective_to__gt=self.effective_from),
                effective_from__lt=self.effective_to,
            )
        else:
            window = window.filter(
                models.Q(effective_to__isnull=True) | models.Q(effective_to__gt=self.effective_from)
            )
        if window.exists():
            from django.core.exceptions import ValidationError

            raise ValidationError("Overlapping fare window for this route/category.")
