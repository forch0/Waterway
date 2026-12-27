"""Request middleware: request IDs and operator context resolution."""

import uuid

from operators.models import Operator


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


def models_or_slug(ident: str):
    """Build a Q matching UUID id or slug."""
    from django.db.models import Q

    try:
        return Q(id=uuid.UUID(str(ident)))
    except (ValueError, AttributeError):
        return Q(slug=ident)
