"""Shared base models — docs/backend/02.

Every domain model inherits from TimeStampedModel; every operator-owned
model additionally inherits TenantScopedModel so tenant isolation is
structural rather than conventional.
"""

import uuid

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import models

from .refs import generate_public_ref


class TimeStampedModel(models.Model):
    """UUID primary key + created/updated timestamps."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class TenantScopedQuerySet(models.QuerySet):
    """Queryset that refuses unscoped *evaluation* in guarded environments.

    When ``settings.TENANT_GUARD`` is on (tests), evaluating an unfiltered
    queryset — iterating, slicing, counting — raises instead of silently
    leaking across tenants. Filtering is unaffected because the check fires
    at evaluation, not at query construction.
    """

    def for_operator(self, operator):
        return self.filter(operator=operator)

    def _unscoped(self) -> bool:
        return getattr(settings, "TENANT_GUARD", False) and not self.query.where.children

    def _fetch_all(self):
        if self._unscoped():
            raise ImproperlyConfigured(
                f"Unscoped query on tenant model {self.model.__name__}; "
                "use .for_operator(...) or filter() first."
            )
        return super()._fetch_all()

    def count(self, *args, **kwargs):
        if self._unscoped():
            raise ImproperlyConfigured(f"Unscoped .count() on tenant model {self.model.__name__}.")
        return super().count(*args, **kwargs)

    def exists(self):
        if self._unscoped():
            raise ImproperlyConfigured(f"Unscoped .exists() on tenant model {self.model.__name__}.")
        return super().exists()


class TenantScopedModel(TimeStampedModel):
    """Base for every record owned by an operator (PRD §13 rule)."""

    operator = models.ForeignKey(
        "operators.Operator",
        on_delete=models.CASCADE,
        related_name="%(app_label)s_%(class)s_set",
    )

    objects = TenantScopedQuerySet.as_manager()

    class Meta:
        abstract = True


class PublicIdMixin(models.Model):
    """Adds an unguessable public reference (PRD §13: no sequential IDs).

    Set ``PUBLIC_REF_PREFIX`` on the subclass to namespace references
    (e.g. ``bk_`` for bookings).
    """

    PUBLIC_REF_PREFIX = ""

    public_ref = models.CharField(max_length=48, unique=True, editable=False)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self.public_ref:
            self.public_ref = generate_public_ref(self.PUBLIC_REF_PREFIX)
        super().save(*args, **kwargs)


class IdempotencyKey(TimeStampedModel):
    """Stored response for a client-generated idempotency key.

    Replayed requests return the snapshot instead of re-executing.
    """

    scope = models.CharField(max_length=64)
    key = models.CharField(max_length=128)
    response_status = models.PositiveSmallIntegerField(default=200)
    response_body = models.JSONField(default=dict, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["scope", "key"], name="uniq_idempotency_scope_key")
        ]
        indexes = [models.Index(fields=["scope", "key"])]

    def __str__(self) -> str:
        return f"{self.scope}:{self.key}"


class ReferenceData(TimeStampedModel):
    """Jurisdictional lookup data — configuration, never code (FR-16).

    ``kind`` discriminates the registry: document_type, region,
    passenger_category, vessel_type, crew_role, incident_category,
    notification_channel, payment_provider, ...
    """

    kind = models.CharField(max_length=48)
    code = models.SlugField(max_length=64)
    label = models.CharField(max_length=255)
    jurisdiction = models.CharField(max_length=8, default="NG")
    metadata = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["kind", "code", "jurisdiction"],
                name="uniq_reference_data",
            )
        ]
        indexes = [models.Index(fields=["kind", "jurisdiction", "is_active"])]

    def __str__(self) -> str:
        return f"{self.kind}:{self.code} ({self.jurisdiction})"
