"""Role-based permissions for platform and operator surfaces."""

from rest_framework.permissions import BasePermission

from .services import sudo_active


class IsPlatformRole(BasePermission):
    """Allow only Waterway platform staff with one of ``roles``."""

    roles: tuple[str, ...] = ("ops_admin",)

    def has_permission(self, request, view) -> bool:
        role = getattr(request.user, "platform_role", None)
        return role is not None and role in self.roles


class RequireSudo(BasePermission):
    """Requires a fresh password confirmation (accounts.services.grant_sudo).

    Combine with OperatorScopedPermission on high-risk endpoints
    (escalation contacts, branding, role changes).
    """

    message = "This action requires recent re-authentication."

    def has_permission(self, request, view) -> bool:
        return bool(request.user and request.user.is_authenticated and sudo_active(request))
