"""Offline sync endpoints (15 doc).

- devices: register + revoke (remote invalidation, PRD §12).
- push: upload a batch of captured events — batch_id idempotent.
- pull: manifest feed + revocation list for device refresh.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.services import audit
from core.permissions import OperatorScopedPermission

from .models import SyncDevice
from .serializers import (
    SyncBatchSerializer,
    SyncDeviceSerializer,
    SyncPushSerializer,
)
from .services import push_batch, sync_feed

STAFF = ("owner", "dispatcher", "agent")
MANAGERS = ("owner", "dispatcher")


def _domain_errors(fn):
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except DjangoValidationError as exc:
            payload = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            raise ValidationError(payload) from exc

    return wrapper


class SyncDeviceListView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = MANAGERS
    read_roles = STAFF

    def get(self, request, operator_id):
        devices = SyncDevice.objects.for_operator(request.operator)
        return Response({"results": SyncDeviceSerializer(devices, many=True).data})

    def post(self, request, operator_id):
        serializer = SyncDeviceSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        device = serializer.save(operator=request.operator, registered_by=request.user)
        audit(
            "device.registered",
            actor=request.user,
            operator=request.operator,
            obj=device,
            request=request,
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class SyncDeviceRevokeView(APIView):
    """Remote invalidation — a lost device stops being able to pull
    manifests and its pushes are rejected (PRD §12)."""

    permission_classes = [OperatorScopedPermission]
    required_roles = MANAGERS
    read_roles = ()

    def post(self, request, operator_id, pk):
        device = get_object_or_404(SyncDevice.objects.for_operator(request.operator), pk=pk)
        device.status = SyncDevice.Status.REVOKED
        device.save(update_fields=["status", "updated_at"])
        audit(
            "device.revoked",
            actor=request.user,
            operator=request.operator,
            obj=device,
            request=request,
        )
        return Response(SyncDeviceSerializer(device).data)


class SyncPushView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = STAFF
    read_roles = ()

    @_domain_errors
    def post(self, request, operator_id):
        serializer = SyncPushSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        batch, created = push_batch(
            operator=request.operator,
            device_key=data["device_key"],
            batch_id=data["batch_id"],
            events=data["events"],
        )
        if created:
            audit(
                "sync.batch_pushed",
                actor=request.user,
                operator=request.operator,
                obj=batch,
                request=request,
                extra={"events": len(data["events"]), "status": batch.status},
            )
        return Response(
            SyncBatchSerializer(batch).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class SyncPullView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = STAFF
    read_roles = STAFF

    @_domain_errors
    def get(self, request, operator_id):
        device_key = request.query_params.get("device_key", "")
        if not device_key:
            raise ValidationError({"device_key": "required."})
        return Response(sync_feed(request.operator, device_key=device_key))
