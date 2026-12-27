"""Safety checklists, holds and corrective actions (08 doc).

Mandatory pre-departure checks (PRD §7.4): a trip cannot transition to
``departed`` unless its checklist run passed and no hold is open.
Templates are operator data — the checklist content is configuration,
not code (FR-16).
"""

from django.db import models

from core.models import TenantScopedModel


class ChecklistTemplate(TenantScopedModel):
    """Reusable pre-departure checklist definition."""

    name = models.CharField(max_length=255)
    # Optional scope — blank applies to every vessel.
    vessel_type = models.CharField(max_length=64, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["operator", "name"], name="uniq_checklist_template_name"
            )
        ]

    def __str__(self) -> str:
        return self.name


class ChecklistTemplateItem(TenantScopedModel):
    template = models.ForeignKey(ChecklistTemplate, on_delete=models.CASCADE, related_name="items")
    label = models.CharField(max_length=255)
    sequence = models.PositiveSmallIntegerField(default=0)
    requires_note_on_fail = models.BooleanField(default=True)

    class Meta:
        ordering = ["sequence", "id"]
        constraints = [
            models.UniqueConstraint(fields=["template", "sequence"], name="uniq_checklist_item_seq")
        ]


class SafetyChecklistRun(TenantScopedModel):
    """One executed checklist per departure (unique per trip)."""

    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", "In progress"
        PASSED = "passed", "Passed"
        FAILED = "failed", "Failed"

    trip = models.OneToOneField(
        "trips.Trip", on_delete=models.CASCADE, related_name="checklist_run"
    )
    template = models.ForeignKey(ChecklistTemplate, on_delete=models.PROTECT, related_name="runs")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.IN_PROGRESS)
    performed_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="checklist_runs",
    )
    completed_at = models.DateTimeField(null=True, blank=True)


class ChecklistResult(TenantScopedModel):
    """One row per template item on a run."""

    run = models.ForeignKey(SafetyChecklistRun, on_delete=models.CASCADE, related_name="results")
    item = models.ForeignKey(
        ChecklistTemplateItem, on_delete=models.PROTECT, related_name="results"
    )
    passed = models.BooleanField()
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["item__sequence"]
        constraints = [models.UniqueConstraint(fields=["run", "item"], name="uniq_run_item")]


class SafetyHold(TenantScopedModel):
    """An open hold blocks departure regardless of checklist state —
    weather, inspection, security instruction (PRD §7.4)."""

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        LIFTED = "lifted", "Lifted"

    trip = models.ForeignKey("trips.Trip", on_delete=models.CASCADE, related_name="holds")
    reason = models.CharField(max_length=255)
    raised_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="raised_holds",
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    lifted_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lifted_holds",
    )
    lifted_at = models.DateTimeField(null=True, blank=True)


class CorrectiveAction(TenantScopedModel):
    """Follow-up work spawned by a failed checklist item or a hold."""

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        DONE = "done", "Done"

    trip = models.ForeignKey(
        "trips.Trip",
        on_delete=models.CASCADE,
        related_name="corrective_actions",
    )
    result = models.ForeignKey(
        ChecklistResult,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="corrective_actions",
    )
    description = models.CharField(max_length=255)
    assigned_to = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="corrective_actions",
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    due_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
