"""Operator configuration endpoints (04 doc).

Surfaces:
- platform onboarding: create operator, review documents, status transitions
- owner config: profile, branding (sudo), settings, escalation contacts (sudo)
"""

from django.utils import timezone
from rest_framework import status
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsPlatformRole, RequireSudo
from audit.services import audit
from core.permissions import OperatorScopedPermission

from .models import (
    EscalationContact,
    Operator,
    OperatorBranding,
    OperatorDocument,
    OperatorSetting,
)
from .serializers import (
    BrandingSerializer,
    DocumentReviewSerializer,
    DocumentSerializer,
    EscalationContactSerializer,
    OperatorCreateSerializer,
    OperatorSerializer,
    SettingSerializer,
)

OWNER = "owner"
OWNER_DISPATCHER = ("owner", "dispatcher")


class OperatorListCreateView(APIView):
    """Platform surface: list operators, onboard new ones."""

    permission_classes = [IsAuthenticated, IsPlatformRole]

    def get(self, request):
        return Response({"results": OperatorSerializer(Operator.objects.all(), many=True).data})

    def post(self, request):
        serializer = OperatorCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        operator = serializer.save()
        audit("operator.created", actor=request.user, obj=operator, request=request)
        return Response(OperatorSerializer(operator).data, status=status.HTTP_201_CREATED)


class OperatorDetailView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = OWNER_DISPATCHER

    def get(self, request, operator_id):
        return Response(OperatorSerializer(request.operator).data)

    def patch(self, request, operator_id):
        serializer = OperatorSerializer(request.operator, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        audit(
            "operator.updated",
            actor=request.user,
            operator=request.operator,
            obj=request.operator,
            request=request,
            extra={k: str(v) for k, v in serializer.validated_data.items()},
        )
        return Response(serializer.data)


class OperatorStatusView(APIView):
    """Platform verification queue: onboarding → active ↔ suspended."""

    permission_classes = [IsAuthenticated, IsPlatformRole]

    def post(self, request, operator_id):
        operator = get_object_or_404(Operator, pk=operator_id)
        target = request.data.get("status")
        if target not in Operator.Status.values:
            return Response({"detail": "Invalid status."}, status=status.HTTP_400_BAD_REQUEST)
        if not operator.can_transition_to(target):
            return Response(
                {"detail": f"Cannot transition {operator.status} → {target}."},
                status=status.HTTP_409_CONFLICT,
            )
        operator.status = target
        operator.save(update_fields=["status", "updated_at"])
        audit(
            "operator.status_changed",
            actor=request.user,
            operator=operator,
            obj=operator,
            request=request,
            extra={"status": target},
        )
        return Response(OperatorSerializer(operator).data)


class DocumentListView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = OWNER_DISPATCHER

    def get(self, request, operator_id):
        docs = OperatorDocument.objects.for_operator(request.operator)
        return Response({"results": DocumentSerializer(docs, many=True).data})

    def post(self, request, operator_id):
        serializer = DocumentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        doc = serializer.save(operator=request.operator, uploaded_by=request.user)
        audit(
            "operator.document_uploaded",
            actor=request.user,
            operator=request.operator,
            obj=doc,
            request=request,
            extra={"document_type": doc.document_type},
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class DocumentReviewView(APIView):
    """Platform staff verify/reject onboarding documents."""

    permission_classes = [IsAuthenticated, IsPlatformRole]

    def post(self, request, operator_id, pk):
        doc = get_object_or_404(OperatorDocument.objects.for_operator(operator_id), pk=pk)
        serializer = DocumentReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        doc.status = serializer.validated_data["outcome"]
        doc.notes = serializer.validated_data.get("notes", doc.notes)
        doc.reviewed_by = request.user
        doc.reviewed_at = timezone.now()
        doc.save(update_fields=["status", "notes", "reviewed_by", "reviewed_at"])
        audit(
            f"operator.document_{doc.status}",
            actor=request.user,
            operator=doc.operator,
            obj=doc,
            request=request,
        )
        return Response(DocumentSerializer(doc).data)


class SudoForMutationsMixin(APIView):
    """GET is free; unsafe methods additionally require a sudo window."""

    def get_permissions(self):
        permissions = [IsAuthenticated(), OperatorScopedPermission()]
        if self.request.method not in ("GET", "HEAD", "OPTIONS"):
            permissions.insert(1, RequireSudo())
        return permissions


class BrandingView(SudoForMutationsMixin, APIView):
    """White-label branding — mutation requires sudo (high-impact surface)."""

    required_roles = (OWNER,)

    def get(self, request, operator_id):
        branding, _ = OperatorBranding.objects.get_or_create(operator=request.operator)
        return Response(BrandingSerializer(branding).data)

    def patch(self, request, operator_id):
        branding, _ = OperatorBranding.objects.get_or_create(operator=request.operator)
        serializer = BrandingSerializer(branding, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        audit(
            "operator.branding_updated",
            actor=request.user,
            operator=request.operator,
            obj=branding,
            request=request,
            extra={k: str(v) for k, v in serializer.validated_data.items()},
        )
        return Response(serializer.data)


class SettingListView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = (OWNER,)

    def get(self, request, operator_id):
        settings_qs = OperatorSetting.objects.for_operator(request.operator)
        return Response({"results": SettingSerializer(settings_qs, many=True).data})

    def put(self, request, operator_id):
        """Bulk upsert: [{key, value}, ...]."""
        items = request.data.get("settings", [])
        if not isinstance(items, list):
            return Response(
                {"detail": "settings must be a list."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        results = []
        for item in items:
            serializer = SettingSerializer(data=item)
            serializer.is_valid(raise_exception=True)
            setting, _ = OperatorSetting.objects.update_or_create(
                operator=request.operator,
                key=serializer.validated_data["key"],
                defaults={"value": serializer.validated_data["value"]},
            )
            results.append(setting)
        audit(
            "operator.settings_updated",
            actor=request.user,
            operator=request.operator,
            obj=request.operator,
            request=request,
            extra={"keys": [s.key for s in results]},
        )
        return Response({"results": SettingSerializer(results, many=True).data})


class EscalationContactListView(SudoForMutationsMixin, APIView):
    required_roles = (OWNER,)

    def get(self, request, operator_id):
        contacts = EscalationContact.objects.for_operator(request.operator)
        return Response({"results": EscalationContactSerializer(contacts, many=True).data})

    def post(self, request, operator_id):
        serializer = EscalationContactSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        contact = serializer.save(operator=request.operator)
        audit(
            "escalation_contact.added",
            actor=request.user,
            operator=request.operator,
            obj=contact,
            request=request,
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class EscalationContactDetailView(SudoForMutationsMixin, APIView):
    required_roles = (OWNER,)

    def patch(self, request, operator_id, pk):
        contact = get_object_or_404(EscalationContact.objects.for_operator(request.operator), pk=pk)
        serializer = EscalationContactSerializer(contact, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        audit(
            "escalation_contact.updated",
            actor=request.user,
            operator=request.operator,
            obj=contact,
            request=request,
        )
        return Response(serializer.data)

    def delete(self, request, operator_id, pk):
        contact = get_object_or_404(EscalationContact.objects.for_operator(request.operator), pk=pk)
        audit(
            "escalation_contact.removed",
            actor=request.user,
            operator=request.operator,
            obj=contact,
            request=request,
        )
        contact.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
