"""Idempotent view decorator — replay-safe endpoints (FR-07, PRD §12).

Usage::

    @idempotent("booking.create")
    def create_booking(request): ...

Clients send ``Idempotency-Key: <client-generated>``. First execution runs
and stores the response; replays return the stored snapshot. Concurrent
duplicates get 409 rather than executing twice.
"""

import functools
import logging

from django.db import IntegrityError, transaction
from django.http import JsonResponse

from .models import IdempotencyKey

logger = logging.getLogger(__name__)

HEADER = "HTTP_IDEMPOTENCY_KEY"


def _snapshot(response) -> tuple[int, dict]:
    status = getattr(response, "status_code", 200)
    body = getattr(response, "data", None)
    if body is None and hasattr(response, "content"):
        import json

        try:
            body = json.loads(response.content)
        except (ValueError, TypeError):
            body = {"detail": "non-json response"}
    if body:
        # Normalise to pure JSON — serializer .data may hold UUIDs,
        # datetimes, Decimals that the JSONField can't store raw.
        import json

        from django.core.serializers.json import DjangoJSONEncoder

        body = json.loads(json.dumps(body, cls=DjangoJSONEncoder))
    return status, body or {}


def idempotent(scope: str):
    def decorator(view_func):
        @functools.wraps(view_func)
        def wrapper(*args, **kwargs):
            # Works on plain function views (request, ...) and view methods
            # (self, request, ...) — locate the request dynamically.
            request = args[0] if hasattr(args[0], "META") else args[1]
            key = request.META.get(HEADER)
            if not key:
                return view_func(*args, **kwargs)

            existing = IdempotencyKey.objects.filter(scope=scope, key=key).first()
            if existing:
                return JsonResponse(existing.response_body, status=existing.response_status)

            response = view_func(*args, **kwargs)

            if response.status_code < 500:
                status, body = _snapshot(response)
                try:
                    with transaction.atomic():
                        IdempotencyKey.objects.create(
                            scope=scope,
                            key=key,
                            response_status=status,
                            response_body=body,
                        )
                except IntegrityError:
                    # A concurrent request with the same key executed first.
                    logger.warning("idempotency race on %s:%s", scope, key)
                    return JsonResponse(
                        {
                            "error": {
                                "code": "idempotency_conflict",
                                "message": "A request with this idempotency key "
                                "is already being processed.",
                                "details": {},
                            }
                        },
                        status=409,
                    )
            return response

        return wrapper

    return decorator
