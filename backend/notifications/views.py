"""Notification endpoints (14 doc): delivery log, template overrides,
test-send. All restricted to owner/dispatcher — templates are brand
surface and the log holds contact details."""

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.services import audit
from core.permissions import OperatorScopedPermission

from .models import Notification, NotificationTemplate
from .serializers import (
    NotificationSerializer,
    NotificationTemplateSerializer,
    SendTestSerializer,
)
from .services import notify

OPS_ROLES = ("owner", "dispatcher")


def _domain_errors(fn):
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except DjangoValidationError as exc:
            payload = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            raise ValidationError(payload) from exc

    return wrapper


class NotificationListView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = OPS_ROLES
    read_roles = OPS_ROLES

    def get(self, request, operator_id):
        notifications = Notification.objects.for_operator(request.operator)
        if s := request.query_params.get("status"):
            notifications = notifications.filter(status=s)
        return Response({"results": NotificationSerializer(notifications[:200], many=True).data})


class NotificationTemplateListView(APIView):
    """Upsert overrides — one per (operator, code). Unknown codes are
    refused by the service layer (quiet-content boundary)."""

    permission_classes = [OperatorScopedPermission]
    required_roles = OPS_ROLES
    read_roles = OPS_ROLES

    def get(self, request, operator_id):
        templates = NotificationTemplate.objects.for_operator(request.operator)
        return Response({"results": NotificationTemplateSerializer(templates, many=True).data})

    @_domain_errors
    def put(self, request, operator_id):
        serializer = NotificationTemplateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        code = serializer.validated_data["code"]
        template, created = NotificationTemplate.objects.update_or_create(
            operator=request.operator,
            code=code,
            defaults={
                "channel": serializer.validated_data["channel"],
                "subject": serializer.validated_data.get("subject", ""),
                "body": serializer.validated_data["body"],
                "is_active": serializer.validated_data.get("is_active", True),
            },
        )
        audit(
            "notification_template.saved",
            actor=request.user,
            operator=request.operator,
            obj=template,
            request=request,
            extra={"code": code},
        )
        return Response(
            NotificationTemplateSerializer(template).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class NotificationTestView(APIView):
    """Send a real notification to a chosen recipient — operator tooling
    for validating templates before go-live."""

    permission_classes = [OperatorScopedPermission]
    required_roles = OPS_ROLES
    read_roles = ()

    @_domain_errors
    def post(self, request, operator_id):
        serializer = SendTestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        notification = notify(
            operator=request.operator,
            code=data["code"],
            context=data.get("context", {}),
            recipient_phone=data.get("recipient_phone", ""),
            recipient_email=data.get("recipient_email", ""),
        )
        return Response(NotificationSerializer(notification).data, status=status.HTTP_201_CREATED)
