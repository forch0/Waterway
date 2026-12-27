"""Tenant-scoped DRF permission — the anti-IDOR gate (FR-01).

Every operator endpoint inherits ``OperatorScopedPermission``. It requires
``request.operator`` (set by OperatorContextMiddleware or the domain
resolver in 04) and verifies object ownership on every object access.

Role enforcement plugs into the accounts membership model in
docs/backend/03: set ``required_roles`` on a subclass and provide
``request.membership``.
"""

from rest_framework.permissions import BasePermission

from operators.models import Operator


class OperatorScopedPermission(BasePermission):
    # e.g. ("owner", "dispatcher") — enforced once memberships exist (03)
    required_roles: tuple[str, ...] = ()

    def has_permission(self, request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        if getattr(request, "operator", None) is None:
            return False
        return self._role_ok(request)

    def has_object_permission(self, request, view, obj) -> bool:
        operator = getattr(request, "operator", None)
        if operator is None:
            return False
        obj_operator_id = self._obj_operator_id(obj)
        if obj_operator_id != operator.id:
            return False
        return self._role_ok(request)

    def _role_ok(self, request) -> bool:
        if not self.required_roles:
            return True
        membership = getattr(request, "membership", None)
        return membership is not None and membership.role in self.required_roles

    @staticmethod
    def _obj_operator_id(obj):
        if isinstance(obj, Operator):
            return obj.id
        return getattr(obj, "operator_id", None)
