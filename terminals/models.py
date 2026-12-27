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
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name
