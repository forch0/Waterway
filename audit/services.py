"""The only supported way to write AuditEvent rows.

Usage::

    audit("trip.departed", actor=user, obj=trip, request=request,
          reason="on time")
"""

from .models import AuditEvent


def audit(
    action: str,
    *,
    actor=None,
    obj=None,
    operator=None,
    request=None,
    **metadata,
) -> AuditEvent:
    """Record a sensitive action. All context is inferred where possible."""
    if actor is None and request is not None:
        user = getattr(request, "user", None)
        actor = user if getattr(user, "is_authenticated", False) else None
    if operator is None:
        if obj is not None:
            operator = getattr(obj, "operator", None) or (
                obj if obj.__class__.__name__ == "Operator" else None
            )
        if operator is None and request is not None:
            operator = getattr(request, "operator", None)

    return AuditEvent.objects.create(
        actor=actor,
        operator=operator,
        action=action,
        object_type=(f"{obj._meta.app_label}.{obj._meta.model_name}" if obj is not None else ""),
        object_id=str(obj.pk) if obj is not None else "",
        metadata=metadata,
        request_id=getattr(request, "request_id", "") or "",
        ip=_client_ip(request),
    )


def _client_ip(request) -> str | None:
    if request is None:
        return None
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")
