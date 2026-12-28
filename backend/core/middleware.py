"""Request middleware: request IDs and operator context resolution."""

import logging
import time
import uuid

from operators.models import Operator

from .observability import REQUEST_COUNT, REQUEST_DURATION, normalize_path

request_logger = logging.getLogger("waterway.request")

_UNINSTRUMENTED = ("/healthz", "/metrics")


class RequestIDMiddleware:
    """Attach ``request.request_id`` and echo it as ``X-Request-Id``."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.request_id = request.headers.get("X-Request-Id") or uuid.uuid4().hex
        response = self.get_response(request)
        response["X-Request-Id"] = request.request_id
        return response


class OperatorContextMiddleware:
    """Resolve ``request.operator`` from an explicit identifier.

    Accepted sources (in order): ``X-Operator-Id`` header (UUID or slug),
    ``?operator=`` query param. Membership/permission validation is *not*
    done here — that is the job of ``OperatorScopedPermission`` (and the
    accounts membership model, docs/backend/03). Domain/subdomain-based
    resolution for the white-label booking UI is added in 04.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.operator = self._resolve(request)
        return self.get_response(request)

    @staticmethod
    def _resolve(request) -> Operator | None:
        ident = request.headers.get("X-Operator-Id") or request.GET.get("operator")
        if not ident:
            return None
        try:
            return Operator.objects.filter(models_or_slug(ident)).first()
        except ValueError:
            return None


class RequestObservabilityMiddleware:
    """One structured log line + latency histogram per request.

    Runs outermost so timings include the whole middleware stack;
    ``/healthz`` and ``/metrics`` are excluded — probes are noise.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = time.perf_counter()
        response = self.get_response(request)
        if request.path in _UNINSTRUMENTED:
            return response
        elapsed = time.perf_counter() - start
        route = normalize_path(request.path)
        REQUEST_COUNT.labels(
            method=request.method, route=route, status=str(response.status_code)
        ).inc()
        REQUEST_DURATION.labels(route=route).observe(elapsed)
        request_logger.info(
            "request",
            extra={
                "context": {
                    "request_id": getattr(request, "request_id", ""),
                    "method": request.method,
                    "route": route,
                    "status": response.status_code,
                    "duration_ms": round(elapsed * 1000, 2),
                    "operator": getattr(getattr(request, "operator", None), "slug", None),
                    "user_id": getattr(getattr(request, "user", None), "pk", None),
                }
            },
        )
        return response


def models_or_slug(ident: str):
    """Build a Q matching UUID id or slug."""
    from django.db.models import Q

    try:
        return Q(id=uuid.UUID(str(ident)))
    except (ValueError, AttributeError):
        return Q(slug=ident)
