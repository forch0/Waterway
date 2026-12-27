"""Boarding scan + manifest endpoints (11 doc).

Manifest access is restricted per PRD §11.3 — reads and downloads are
owner/dispatcher only and every download is audit-logged.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.services import audit
from core.permissions import OperatorScopedPermission
from trips.models import Trip

from .models import Manifest
from .serializers import (
    BoardingEventSerializer,
    BoardingScanSerializer,
    ManifestSerializer,
)
from .services import generate_manifest, record_boarding, revoke_manifest

GATE_STAFF = ("owner", "dispatcher", "agent")
MANIFEST_READERS = ("owner", "dispatcher")


def _domain_errors(fn):
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except DjangoValidationError as exc:
            payload = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            raise ValidationError(payload) from exc

    return wrapper


class TripBoardingListView(APIView):
    """Scan a ticket onboard, or list this trip's boarding activity."""

    permission_classes = [OperatorScopedPermission]
    required_roles = GATE_STAFF
    read_roles = GATE_STAFF

    def get(self, request, operator_id, trip_id):
        trip = get_object_or_404(Trip.objects.for_operator(request.operator), pk=trip_id)
        events = trip.boarding_events.select_related("ticket__passenger", "scanned_by")
        return Response({"results": BoardingEventSerializer(events, many=True).data})

    @_domain_errors
    def post(self, request, operator_id, trip_id):
        serializer = BoardingScanSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        trip = get_object_or_404(Trip.objects.for_operator(request.operator), pk=trip_id)
        data = serializer.validated_data
        event, created = record_boarding(
            operator=request.operator,
            qr_payload=data["qr_payload"],
            trip=trip,
            kind=data["kind"],
            scanned_by=request.user,
            device_id=data.get("device_id", ""),
            client_event_id=data.get("client_event_id"),
            occurred_at=data.get("occurred_at"),
        )
        if created:
            audit(
                f"boarding.{event.kind}",
                actor=request.user,
                operator=request.operator,
                obj=event,
                request=request,
            )
        return Response(
            BoardingEventSerializer(event).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class TripManifestListView(APIView):
    """List manifest versions, or generate a new snapshot."""

    permission_classes = [OperatorScopedPermission]
    required_roles = MANIFEST_READERS
    read_roles = MANIFEST_READERS

    def get(self, request, operator_id, trip_id):
        trip = get_object_or_404(Trip.objects.for_operator(request.operator), pk=trip_id)
        return Response({"results": ManifestSerializer(trip.manifests.all(), many=True).data})

    @_domain_errors
    def post(self, request, operator_id, trip_id):
        trip = get_object_or_404(Trip.objects.for_operator(request.operator), pk=trip_id)
        manifest = generate_manifest(trip, generated_by=request.user)
        audit(
            "manifest.generated",
            actor=request.user,
            operator=request.operator,
            obj=manifest,
            request=request,
            extra={"version": manifest.version},
        )
        return Response(ManifestSerializer(manifest).data, status=status.HTTP_201_CREATED)


class ManifestDownloadView(APIView):
    """The signed payload offline scanners pin to — every fetch is
    access-logged (PRD §11.3)."""

    permission_classes = [OperatorScopedPermission]
    required_roles = MANIFEST_READERS
    read_roles = MANIFEST_READERS

    def get(self, request, operator_id, pk):
        manifest = get_object_or_404(Manifest.objects.for_operator(request.operator), pk=pk)
        if manifest.status == Manifest.Status.REVOKED:
            return Response(
                {"detail": "Manifest revoked.", "version": manifest.version},
                status=status.HTTP_410_GONE,
            )
        audit(
            "manifest.downloaded",
            actor=request.user,
            operator=request.operator,
            obj=manifest,
            request=request,
            extra={"version": manifest.version},
        )
        return Response(
            {
                "id": str(manifest.id),
                "version": manifest.version,
                "checksum": manifest.checksum,
                "payload": manifest.payload,
            }
        )


class ManifestRevokeView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = MANIFEST_READERS
    read_roles = ()

    @_domain_errors
    def post(self, request, operator_id, pk):
        manifest = get_object_or_404(Manifest.objects.for_operator(request.operator), pk=pk)
        manifest = revoke_manifest(manifest, reason=request.data.get("reason", ""))
        audit(
            "manifest.revoked",
            actor=request.user,
            operator=request.operator,
            obj=manifest,
            request=request,
            extra={"reason": manifest.revoked_reason},
        )
        return Response(ManifestSerializer(manifest).data)
