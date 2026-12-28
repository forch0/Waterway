"""Operational endpoints: health, version and metrics."""

import redis
from django.conf import settings
from django.db import connections
from django.db.utils import OperationalError
from django.http import HttpResponse, JsonResponse

from core.observability import render_prometheus


def healthz(request):
    """Liveness/readiness probe reporting per-dependency status."""
    try:
        connections["default"].cursor().execute("SELECT 1")
        db = "ok"
    except OperationalError:
        db = "down"

    try:
        redis.Redis.from_url(settings.REDIS_URL, socket_timeout=1).ping()
        redis_status = "ok"
    except redis.RedisError:
        redis_status = "down"

    healthy = db == "ok" and redis_status == "ok"
    return JsonResponse(
        {"status": "ok" if healthy else "degraded", "db": db, "redis": redis_status},
        status=200 if healthy else 503,
    )


def version(request):
    """API version metadata."""
    return JsonResponse({"name": "waterway", "version": settings.APP_VERSION, "api": "v1"})


def metrics(request):
    """Prometheus scrape endpoint (per-process metrics — see ADR-0008)."""
    return HttpResponse(
        render_prometheus(), content_type="text/plain; version=0.0.4; charset=utf-8"
    )
