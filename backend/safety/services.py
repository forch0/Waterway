"""Checklist run logic — template resolution, result submission,
pass/fail computation, corrective-action spawning (08 doc)."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import (
    ChecklistResult,
    ChecklistTemplate,
    CorrectiveAction,
    SafetyChecklistRun,
)


def resolve_template(operator, vessel) -> ChecklistTemplate | None:
    """Prefer a template scoped to the vessel's type, else the generic
    (blank vessel_type) one."""
    templates = ChecklistTemplate.objects.for_operator(operator).filter(is_active=True)
    if vessel.vessel_type:
        scoped = templates.filter(vessel_type=vessel.vessel_type).first()
        if scoped:
            return scoped
    return templates.filter(vessel_type="").first()


def start_run(trip, template, *, performed_by=None) -> SafetyChecklistRun:
    if hasattr(trip, "checklist_run"):
        raise ValidationError("A checklist run already exists for this trip.")
    run = SafetyChecklistRun.objects.create(
        operator=trip.operator,
        trip=trip,
        template=template,
        performed_by=performed_by,
    )
    return run


@transaction.atomic
def submit_results(run: SafetyChecklistRun, results: list[dict]) -> SafetyChecklistRun:
    """Bulk-submit item results; compute run status; spawn corrective
    actions for failed items."""
    if run.status != SafetyChecklistRun.Status.IN_PROGRESS:
        raise ValidationError("Run is already completed.")

    items = {str(i.id): i for i in run.template.items.all()}
    seen = set()
    for entry in results:
        item = items.get(str(entry["item"]))
        if item is None:
            raise ValidationError(f"Item {entry['item']} not on this template.")
        if not entry.get("passed") and item.requires_note_on_fail and not entry.get("note"):
            raise ValidationError(f"Item '{item.label}' failed — a note is required.")
        ChecklistResult.objects.create(
            operator=run.operator,
            run=run,
            item=item,
            passed=entry["passed"],
            note=entry.get("note", ""),
        )
        seen.add(item.id)

    missing = set(items) - {str(i) for i in seen}
    if missing:
        raise ValidationError(f"Missing results for {len(missing)} item(s).")

    all_passed = all(e["passed"] for e in results)
    run.status = (
        SafetyChecklistRun.Status.PASSED if all_passed else SafetyChecklistRun.Status.FAILED
    )
    run.completed_at = timezone.now()
    run.save(update_fields=["status", "completed_at", "updated_at"])

    if not all_passed:
        for entry in results:
            if not entry["passed"]:
                CorrectiveAction.objects.create(
                    operator=run.operator,
                    trip=run.trip,
                    result=run.results.get(item_id=entry["item"]),
                    description=entry.get("note") or "Checklist item failed",
                )
    return run
