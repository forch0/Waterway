"""Vessel registry, documents, defects (06 doc)."""

from django.utils import timezone
from rest_framework import status
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.services import audit
from core.permissions import OperatorScopedPermission

from .models import Vessel, VesselDefect, VesselDocument
from .serializers import (
    DefectResolveSerializer,
    VesselDefectSerializer,
    VesselDocumentReviewSerializer,
    VesselDocumentSerializer,
    VesselSerializer,
)

WRITERS = ("owner", "dispatcher")


def scoped_vessel(request, pk):
    return get_object_or_404(Vessel.objects.for_operator(request.operator), pk=pk)


class VesselListView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def get(self, request, operator_id):
        vessels = Vessel.objects.for_operator(request.operator)
        return Response(
            {"results": VesselSerializer(vessels, many=True, context={"request": request}).data}
        )

    def post(self, request, operator_id):
        serializer = VesselSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        vessel = serializer.save(operator=request.operator)
        audit(
            "vessel.created",
            actor=request.user,
            operator=request.operator,
            obj=vessel,
            request=request,
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class VesselDetailView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def get(self, request, operator_id, pk):
        return Response(
            VesselSerializer(scoped_vessel(request, pk), context={"request": request}).data
        )

    def patch(self, request, operator_id, pk):
        vessel = scoped_vessel(request, pk)
        serializer = VesselSerializer(
            vessel,
            data=request.data,
            partial=True,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        audit(
            "vessel.updated",
            actor=request.user,
            operator=request.operator,
            obj=vessel,
            request=request,
        )
        return Response(serializer.data)


class VesselDocumentListView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def get(self, request, operator_id, vessel_id):
        vessel = scoped_vessel(request, vessel_id)
        return Response(
            {"results": VesselDocumentSerializer(vessel.documents.all(), many=True).data}
        )

    def post(self, request, operator_id, vessel_id):
        vessel = scoped_vessel(request, vessel_id)
        serializer = VesselDocumentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        doc = serializer.save(operator=request.operator, vessel=vessel)
        audit(
            "vessel.document_uploaded",
            actor=request.user,
            operator=request.operator,
            obj=doc,
            request=request,
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class VesselDocumentReviewView(APIView):
    """Owner/dispatcher verify vessel documents in-operator
    (unlike operator documents, which are platform-reviewed)."""

    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def post(self, request, operator_id, pk):
        doc = get_object_or_404(VesselDocument.objects.for_operator(request.operator), pk=pk)
        serializer = VesselDocumentReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        doc.status = serializer.validated_data["outcome"]
        doc.reviewed_by = request.user
        doc.reviewed_at = timezone.now()
        doc.save(update_fields=["status", "reviewed_by", "reviewed_at"])
        audit(
            f"vessel.document_{doc.status}",
            actor=request.user,
            operator=request.operator,
            obj=doc,
            request=request,
        )
        return Response(VesselDocumentSerializer(doc).data)


class VesselDefectListView(APIView):
    """Report defects — crew may report too (it's their job)."""

    permission_classes = [OperatorScopedPermission]
    required_roles = ("owner", "dispatcher", "crew")
    read_roles = ()

    def get(self, request, operator_id, vessel_id):
        vessel = scoped_vessel(request, vessel_id)
        return Response({"results": VesselDefectSerializer(vessel.defects.all(), many=True).data})

    def post(self, request, operator_id, vessel_id):
        vessel = scoped_vessel(request, vessel_id)
        serializer = VesselDefectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        defect = serializer.save(operator=request.operator, vessel=vessel, reported_by=request.user)
        audit(
            "vessel.defect_reported",
            actor=request.user,
            operator=request.operator,
            obj=defect,
            request=request,
            extra={"severity": defect.severity},
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class VesselDefectResolveView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def post(self, request, operator_id, pk):
        defect = get_object_or_404(VesselDefect.objects.for_operator(request.operator), pk=pk)
        serializer = DefectResolveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        defect.status = VesselDefect.Status.RESOLVED
        defect.resolution_notes = serializer.validated_data.get("resolution_notes", "")
        defect.resolved_at = timezone.now()
        defect.save(update_fields=["status", "resolution_notes", "resolved_at"])
        audit(
            "vessel.defect_resolved",
            actor=request.user,
            operator=request.operator,
            obj=defect,
            request=request,
        )
        return Response(VesselDefectSerializer(defect).data)
