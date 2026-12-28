"""Notification orchestration (14 doc): template resolution (operator
override → built-in), quiet-content rendering, delivery with channel
fallback."""

import re

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .channels import active_channel, get_channel
from .defaults import DEFAULT_TEMPLATES, FALLBACK_ORDER
from .models import Notification, NotificationTemplate

_PLACEHOLDER = re.compile(r"\{\{\s*(\w+)\s*\}\}")


def resolve_template(operator, code: str) -> dict:
    """Operator override wins; otherwise the built-in default. Unknown
    codes are refused — the registry is the quiet-content boundary."""
    override = (
        NotificationTemplate.objects.for_operator(operator)
        .filter(code=code, is_active=True)
        .first()
    )
    if override is not None:
        return {"channel": override.channel, "subject": override.subject, "body": override.body}
    try:
        return DEFAULT_TEMPLATES[code]
    except KeyError:
        raise ValidationError(f"Unknown notification template '{code}'.") from None


def render(text: str, context: dict) -> str:
    def replace(match):
        key = match.group(1)
        if key not in context:
            raise ValidationError(f"Template variable '{{{{{key}}}}}' missing from context.")
        return str(context[key])

    return _PLACEHOLDER.sub(replace, text)


def brand_name(operator) -> str:
    branding = getattr(operator, "branding", None)
    return getattr(branding, "display_name", "") or operator.name


@transaction.atomic
def queue_notification(
    *,
    operator,
    code: str,
    context: dict,
    recipient_phone: str = "",
    recipient_email: str = "",
    related=None,
) -> Notification:
    """Create the notification record — delivery is separate (task or
    eager call) so queuing never blocks the request that triggered it."""
    template = resolve_template(operator, code)
    context = {"brand": brand_name(operator), **context}
    notification = Notification.objects.create(
        operator=operator,
        template_code=code,
        channel=template["channel"],
        subject=render(template["subject"], context) if template["subject"] else "",
        body=render(template["body"], context),
        recipient_phone=recipient_phone,
        recipient_email=recipient_email,
        context=context,
        related_object_type=(
            f"{related._meta.app_label}.{related._meta.model_name}" if related else ""
        ),
        related_object_id=str(related.pk) if related else "",
    )
    return notification


@transaction.atomic
def deliver(notification: Notification) -> Notification:
    """Try the preferred channel, then fall back through the rest —
    the Nigerian DND problem (PRD §7.11): SMS silently filtered → try
    email if we have one. Every attempt is journaled."""
    if notification.status == Notification.Status.SENT:
        return notification
    backend = get_channel(active_channel())

    # preferred channel first, then the rest — e.g. SMS filtered by the
    # carrier's DND rules falls through to email if we have an address.
    order = [notification.channel] + [c for c in FALLBACK_ORDER if c != notification.channel]
    for channel in order:
        reachable = bool(
            notification.recipient_phone if channel == "sms" else notification.recipient_email
        )
        if not reachable:
            continue
        notification.channel = channel
        result = backend.send(notification)
        notification.attempts = [
            *notification.attempts,
            {
                "channel": channel,
                "ok": result["ok"],
                "detail": result.get("detail", ""),
                "at": timezone.now().isoformat(),
            },
        ]
        if result["ok"]:
            notification.status = Notification.Status.SENT
            notification.sent_at = timezone.now()
            notification.save(
                update_fields=["status", "channel", "attempts", "sent_at", "updated_at"]
            )
            return notification

    notification.status = (
        Notification.Status.FAILED if notification.attempts else Notification.Status.SKIPPED
    )
    notification.save(update_fields=["status", "channel", "attempts", "updated_at"])
    return notification


def notify(
    *,
    operator,
    code: str,
    context: dict,
    recipient_phone: str = "",
    recipient_email: str = "",
    related=None,
) -> Notification:
    """Queue + deliver through Celery (eager under tests)."""
    from .tasks import deliver_notification

    notification = queue_notification(
        operator=operator,
        code=code,
        context=context,
        recipient_phone=recipient_phone,
        recipient_email=recipient_email,
        related=related,
    )
    deliver_notification.delay(str(notification.id))
    notification.refresh_from_db()
    return notification
