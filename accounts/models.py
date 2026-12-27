"""Staff identity, platform roles, operator membership and invitations.

Implements docs/backend/03. No passenger accounts — guest checkout only
(PRD §9.3).
"""

from typing import ClassVar

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils import timezone

from core.models import PublicIdMixin, TenantScopedModel, TimeStampedModel


class UserManager(BaseUserManager["User"]):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required")
        user = self.model(email=self.normalize_email(email), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    """Staff identity. Login identifier is email; phone is optional."""

    username = None  # type: ignore[assignment]
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=32, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects: ClassVar[UserManager] = UserManager()

    @property
    def platform_role(self) -> str | None:
        try:
            return self.platform_profile.role
        except PlatformUser.DoesNotExist:
            return None

    def __str__(self) -> str:
        return self.email


class PlatformUser(TimeStampedModel):
    """Waterway staff — support and operations administrators (PRD §13)."""

    class Role(models.TextChoices):
        SUPPORT = "support", "Support"
        OPS_ADMIN = "ops_admin", "Operations admin"

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="platform_profile")
    role = models.CharField(max_length=16, choices=Role.choices, default=Role.SUPPORT)

    def __str__(self) -> str:
        return f"{self.user.email} ({self.role})"


class OperatorMembership(TenantScopedModel):
    """A user's role inside an operator. Unique per (user, operator)."""

    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        DISPATCHER = "dispatcher", "Dispatcher"
        AGENT = "agent", "Counter agent"
        CREW = "crew", "Crew"
        READONLY = "readonly", "Read-only"

    class Status(models.TextChoices):
        INVITED = "invited", "Invited"
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=16, choices=Role.choices)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.INVITED)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "operator"], name="uniq_membership_user_operator"
            )
        ]

    def __str__(self) -> str:
        return f"{self.user.email} @ {self.operator.slug} ({self.role})"


class TerminalAssignment(TenantScopedModel):
    """Restricts a staff member to specific terminals/loading points."""

    membership = models.ForeignKey(
        OperatorMembership, on_delete=models.CASCADE, related_name="terminal_assignments"
    )
    terminal = models.ForeignKey(
        "terminals.Terminal", on_delete=models.CASCADE, related_name="assignments"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["membership", "terminal"], name="uniq_assignment_member_terminal"
            )
        ]


class StaffInvitation(TenantScopedModel, PublicIdMixin):
    """Operator staff invite — token-delivered, time-bound."""

    PUBLIC_REF_PREFIX = "inv_"

    email = models.EmailField()
    role = models.CharField(max_length=16, choices=OperatorMembership.Role.choices)
    invited_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name="sent_invitations"
    )
    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["email", "operator"])]

    @property
    def is_accepted(self) -> bool:
        return self.accepted_at is not None

    @property
    def is_expired(self) -> bool:
        return timezone.now() > self.expires_at
