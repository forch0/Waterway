"""Terminal CRUD — reads open to members, writes owner/dispatcher."""

from rest_framework import status
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.services import audit
from core.permissions import OperatorScopedPermission

from .models import Terminal
from .serializers import TerminalSerializer

WRITERS = ("owner", "dispatcher")


class TerminalListView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def get(self, request, operator_id):
        terminals = Terminal.objects.for_operator(request.operator)
        return Response({"results": TerminalSerializer(terminals, many=True).data})

    def post(self, request, operator_id):
        serializer = TerminalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        terminal = serializer.save(operator=request.operator)
        audit(
            "terminal.created",
            actor=request.user,
            operator=request.operator,
            obj=terminal,
            request=request,
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class TerminalDetailView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def get_object(self, request, pk):
        return get_object_or_404(Terminal.objects.for_operator(request.operator), pk=pk)

    def get(self, request, operator_id, pk):
        return Response(TerminalSerializer(self.get_object(request, pk)).data)

    def patch(self, request, operator_id, pk):
        terminal = self.get_object(request, pk)
        serializer = TerminalSerializer(terminal, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        audit(
            "terminal.updated",
            actor=request.user,
            operator=request.operator,
            obj=terminal,
            request=request,
        )
        return Response(serializer.data)
