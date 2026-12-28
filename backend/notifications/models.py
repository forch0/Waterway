"""Notifications (14 doc).

- ``NotificationTemplate`` — per-operator override of a registered
  template code (``notifications/defaults.py``). White-label: wording,
  not behaviour, is what's configurable (FR-16).
- ``Notification`` — one delivery attempt chain per message. Tracks
  every channel tried in ``attempts`` (JSON log) so SMS failures under
  carrier DND filtering fall back to email visibly (PRD §7.11).
"""

from django.db import models

from core.models import PublicIdMixin, TenantScopedModel


class NotificationTemplate(TenantScopedModel):
    """Operator's branded override for a built-in template code."""

    code = models.SlugField(max_length=64)
    channel = models.CharField(max_length=8)  # sms | email
    subject = models.CharField(max_length=255, blank=True)
    body = models.TextField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]
        constraints = [
            models.UniqueConstraint(fields=["operator", "code"], name="uniq_template_op_code")
        ]

    def __str__(self) -> str:
        return f"{self.operator.slug}:{self.code}"


class Notification(TenantScopedModel, PublicIdMixin):
    PUBLIC_REF_PREFIX = "ntf_"

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed — all channels exhausted"
        SKIPPED = "skipped", "Skipped — no reachable channel"

    template_code = models.CharField(max_length=64)
    channel = models.CharField(max_length=8)  # channel that succeeded/last tried
    subject = models.CharField(max_length=255, blank=True)
    body = models.TextField()
    # Both are stored so a failed SMS can fall back to email.
    recipient_phone = models.CharField(max_length=32, blank=True)
    recipient_email = models.EmailField(blank=True)
    context = models.JSONField(default=dict)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.QUEUED)
    # [{channel, ok, detail, at}] — the full delivery history.
    attempts = models.JSONField(default=list)
    sent_at = models.DateTimeField(null=True, blank=True)
    # Loose link back to what triggered it (booking, trip, …).
    related_object_type = models.CharField(max_length=64, blank=True)
    related_object_id = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["operator", "status"])]

    def __str__(self) -> str:
        return f"{self.template_code} → {self.channel} ({self.status})"
