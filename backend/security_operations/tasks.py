"""Celery beat tasks — overdue sweep runs every minute in production."""

from celery import shared_task

from .services import detect_overdue


@shared_task
def sweep_overdue_trips() -> int:
    """Detect overdue departed trips and raise alerts. Returns count."""
    return len(detect_overdue())
