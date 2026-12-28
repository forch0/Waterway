"""Async delivery — queued notifications never block requests."""

from celery import shared_task

from .models import Notification
from .services import deliver


@shared_task
def deliver_notification(notification_id: str) -> str:
    notification = Notification.objects.get(pk=notification_id)
    return deliver(notification).status
