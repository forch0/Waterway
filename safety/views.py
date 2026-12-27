"""Safety endpoints (08 doc): templates, per-trip runs, holds,
corrective actions."""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.services import audit
from core.permissions import OperatorScopedPermission
from trips.models import Trip

from .models import (
    ChecklistTemplate,
    CorrectiveAction,
    SafetyChecklistRun,
    SafetyHold,
)
from .serializers import (
    ChecklistItemSerializer,
    ChecklistTemplateSerializer,
    CorrectiveActionSerializer,
    HoldSerializer,
    RunResultEntrySerializer,
    RunSerializer,
)
from .services import resolve_template, start_run, submit_results

WRITERS = ("owner", "dispatcher")
PERFORMERS = ("owner", "dispatcher", "crew")


def _domain_errors(fn):
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except DjangoValidationError as exc:
            payload = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            raise ValidationError(payload) from exc

    return wrapper


class ChecklistTemplateListView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def get(self, request, operator_id):
        templates = ChecklistTemplate.objects.for_operator(request.operator)
        return Response({"results": ChecklistTemplateSerializer(templates, many=True).data})

    def post(self, request, operator_id):
        serializer = ChecklistTemplateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        template = serializer.save(operator=request.operator)
        audit(
            "checklist_template.created",
            actor=request.user,
            operator=request.operator,
            obj=template,
            request=request,
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class ChecklistTemplateItemView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def post(self, request, operator_id, template_id):
        template = get_object_or_404(
            ChecklistTemplate.objects.for_operator(request.operator),
            pk=template_id,
        )
        serializer = ChecklistItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = serializer.save(operator=request.operator, template=template)
        return Response(ChecklistItemSerializer(item).data, status=status.HTTP_201_CREATED)


class TripChecklistRunView(APIView):
    """Start or fetch the checklist run for a trip."""

    permission_classes = [OperatorScopedPermission]
    required_roles = PERFORMERS
    read_roles = ()

    def get(self, request, operator_id, trip_id):
        trip = get_object_or_404(Trip.objects.for_operator(request.operator), pk=trip_id)
        run = getattr(trip, "checklist_run", None)
        if run is None:
            return Response({"run": None})
        return Response(RunSerializer(run).data)

    @_domain_errors
    def post(self, request, operator_id, trip_id):
        trip = get_object_or_404(Trip.objects.for_operator(request.operator), pk=trip_id)
        template = resolve_template(request.operator, trip.vessel)
        if template is None:
            raise ValidationError("No active checklist template for this vessel.")
        run = start_run(trip, template, performed_by=request.user)
        audit(
            "checklist_run.started",
            actor=request.user,
            operator=request.operator,
            obj=run,
            request=request,
        )
        return Response(RunSerializer(run).data, status=status.HTTP_201_CREATED)


class RunSubmitView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = PERFORMERS
    read_roles = ()

    @_domain_errors
    def post(self, request, operator_id, pk):
        run = get_object_or_404(SafetyChecklistRun.objects.for_operator(request.operator), pk=pk)
        entries = RunResultEntrySerializer(data=request.data.get("results", []), many=True)
        entries.is_valid(raise_exception=True)
        run = submit_results(run, entries.validated_data)
        audit(
            f"checklist_run.{run.status}",
            actor=request.user,
            operator=request.operator,
            obj=run,
            request=request,
        )
        return Response(RunSerializer(run).data)


class HoldListView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def get(self, request, operator_id, trip_id):
        trip = get_object_or_404(Trip.objects.for_operator(request.operator), pk=trip_id)
        return Response({"results": HoldSerializer(trip.holds.all(), many=True).data})

    def post(self, request, operator_id, trip_id):
        trip = get_object_or_404(Trip.objects.for_operator(request.operator), pk=trip_id)
        reason = request.data.get("reason", "")
        if not reason:
            raise ValidationError({"reason": "This field is required."})
        hold = SafetyHold.objects.create(
            operator=request.operator,
            trip=trip,
            reason=reason,
            raised_by=request.user,
        )
        audit(
            "safety_hold.raised",
            actor=request.user,
            operator=request.operator,
            obj=hold,
            request=request,
        )
        return Response(HoldSerializer(hold).data, status=status.HTTP_201_CREATED)


class HoldLiftView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def post(self, request, operator_id, pk):
        hold = get_object_or_404(SafetyHold.objects.for_operator(request.operator), pk=pk)
        if hold.status == SafetyHold.Status.LIFTED:
            raise ValidationError("Hold already lifted.")
        hold.status = SafetyHold.Status.LIFTED
        hold.lifted_by = request.user
        hold.lifted_at = timezone.now()
        hold.save(update_fields=["status", "lifted_by", "lifted_at"])
        audit(
            "safety_hold.lifted",
            actor=request.user,
            operator=request.operator,
            obj=hold,
            request=request,
        )
        return Response(HoldSerializer(hold).data)


class CorrectiveActionListView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def get(self, request, operator_id):
        actions = CorrectiveAction.objects.for_operator(request.operator)
        if status_param := request.query_params.get("status"):
            actions = actions.filter(status=status_param)
        return Response({"results": CorrectiveActionSerializer(actions[:200], many=True).data})


class CorrectiveActionCloseView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def post(self, request, operator_id, pk):
        action = get_object_or_404(CorrectiveAction.objects.for_operator(request.operator), pk=pk)
        action.status = CorrectiveAction.Status.DONE
        action.closed_at = timezone.now()
        action.save(update_fields=["status", "closed_at"])
        audit(
            "corrective_action.closed",
            actor=request.user,
            operator=request.operator,
            obj=action,
            request=request,
        )
        return Response(CorrectiveActionSerializer(action).data)
