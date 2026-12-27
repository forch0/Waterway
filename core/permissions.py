"""Tenant-scoped DRF permission — the anti-IDOR gate (FR-01).

Every operator endpoint inherits ``OperatorScopedPermission``. It resolves
``request.operator`` (from OperatorContextMiddleware or an ``operator_id``
URL kwarg), requires an *active* membership in that operator — or platform
staff — and enforces ``required_roles`` against the membership role.
"""

from rest_framework.permissions import SAFE_METHODS, BasePermission

from operators.models import Operator


class OperatorScopedPermission(BasePermission):
    # e.g. ("owner", "dispatcher") — may also be set on the view class.
    # ``read_roles`` overrides ``required_roles`` for safe methods, letting
    # views open reads to all members while gating writes. If a view does
    # not define ``read_roles``, ``required_roles`` applies to all methods.
    required_roles: tuple[str, ...] = ()

    def has_permission(self, request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        operator = self._resolve_operator(request, view)
        if operator is None:
            return False
        request.operator = operator
        membership = self._membership(request)
        if membership is None and getattr(request.user, "platform_role", None) is None:
            return False
        return self._role_ok(request, view, membership)

    def has_object_permission(self, request, view, obj) -> bool:
        if not self.has_permission(request, view):
            return False
        return self._obj_operator_id(obj) == request.operator.id

    def _resolve_operator(self, request, view):
        operator = getattr(request, "operator", None)
        if operator is not None:
            return operator
        operator_id = getattr(view, "kwargs", {}).get("operator_id")
        if operator_id is None:
            return None
        return Operator.objects.filter(pk=operator_id).first()

    def _membership(self, request):
        if "membership" not in request.__dict__:
            from accounts.models import OperatorMembership

            request.membership = OperatorMembership.objects.filter(
                operator=request.operator,
                user=request.user,
                status=OperatorMembership.Status.ACTIVE,
            ).first()
        return request.membership

    def _role_ok(self, request, view, membership) -> bool:
        fallback = getattr(view, "required_roles", None) or self.required_roles
        if request.method in SAFE_METHODS:
            required = getattr(view, "read_roles", fallback)
        else:
            required = fallback
        if not required:
            return True
        if getattr(request.user, "platform_role", None) is not None:
            return True
        return membership is not None and membership.role in required

    @staticmethod
    def _obj_operator_id(obj):
        if isinstance(obj, Operator):
            return obj.id
        return getattr(obj, "operator_id", None)
