"""OpenAPI schema generation tuned for this codebase's view style.

Views here are ``APIView`` subclasses that instantiate serializers inside
methods — ``XSerializer(data=…, context=…)`` for requests and
``Response(XSerializer(obj).data)`` for responses — rather than the
``GenericAPIView.serializer_class`` convention drf-spectacular expects.
``WaterwayAutoSchema`` recovers request/response serializers by reading
the bound view method's source, so every endpoint gets a real schema
without annotating ~90 views by hand.
"""

import ast
import inspect
import re
import textwrap

from drf_spectacular.openapi import AutoSchema

_REQUEST_RE = re.compile(r"(?P<cls>\w+Serializer)\(\s*data=")
_RESPONSE_RE = re.compile(r"(?P<cls>\w+Serializer)\((?P<args>[^()]*)\)\.data")
_MANY_RE = re.compile(r"many\s*=\s*True")


class WaterwayAutoSchema(AutoSchema):
    """AutoSchema that discovers in-method serializer usage."""

    def _view_module_attr(self, name):
        module = inspect.getmodule(type(self.view))
        obj = getattr(module, name, None) if module else None
        return obj if inspect.isclass(obj) else None

    def _method_source(self) -> str:
        # Read the view *class* source and extract the method segment via
        # AST — bound-method inspection sees decorator wrappers instead
        # of the real body (e.g. @_domain_errors, @idempotent).
        try:
            class_src = inspect.getsource(type(self.view))
        except (OSError, TypeError):
            return ""
        dedented = textwrap.dedent(class_src)
        target = self.method.lower()
        try:
            tree = ast.parse(dedented)
        except SyntaxError:
            return ""
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name == target:
                return ast.get_source_segment(dedented, node) or ""
        return ""

    def _super_serializer(self, getter: str):
        """Defer to the default resolution only for GenericAPIView-style
        views — for plain APIViews it logs 'unable to guess' noise."""
        if not hasattr(self.view, "get_serializer"):
            return None
        try:
            return getattr(super(), getter)()
        except Exception:
            return None

    def get_request_serializer(self):
        serializer = self._super_serializer("get_request_serializer")
        if serializer is not None:
            return serializer
        match = _REQUEST_RE.search(self._method_source())
        cls = self._view_module_attr(match.group("cls")) if match else None
        return cls() if cls else None

    def get_response_serializers(self):
        serializer = self._super_serializer("get_response_serializers")
        if serializer is not None:
            return serializer
        match = _RESPONSE_RE.search(self._method_source())
        if not match:
            return None
        cls = self._view_module_attr(match.group("cls"))
        if cls is None:
            return None
        return cls(many=True) if _MANY_RE.search(match.group("args")) else cls()
