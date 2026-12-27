"""Operational endpoints: health and version."""

import redis
from django.conf import settings
from django.db import connections
from django.db.utils import OperationalError
from django.http import JsonResponse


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
