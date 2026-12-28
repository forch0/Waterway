"""Terminal — a jetty, landing point or authorised operating location.

Minimal model now (FK target for TerminalAssignment); extended in
docs/backend/05 with geo, type and route links.
"""

from django.db import models

from core.models import TenantScopedModel


class Terminal(TenantScopedModel):
    class TerminalType(models.TextChoices):
        JETTY = "jetty", "Jetty"
        LOADING_POINT = "loading_point", "Loading point"
        TERMINAL = "terminal", "Terminal"

    name = models.CharField(max_length=255)
    terminal_type = models.CharField(
        max_length=32, choices=TerminalType.choices, default=TerminalType.TERMINAL
    )
    address = models.CharField(max_length=255, blank=True)
    # kind=region row in core.ReferenceData — jurisdiction data, not enum
    region = models.CharField(max_length=64, blank=True)
    # Decimal lat/lng keeps dev GDAL-free; PostGIS PointField is the
    # upgrade path if proximity search is ever needed.
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name
