"""Celery application — broker/backend from CELERY_* settings."""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("waterway")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
