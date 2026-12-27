"""Service schedule + exception endpoints (05 doc)."""

from rest_framework import status
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.services import audit
from core.permissions import OperatorScopedPermission

from .models import ScheduleException, ServiceSchedule
from .serializers import ScheduleExceptionSerializer, ServiceScheduleSerializer

WRITERS = ("owner", "dispatcher")


def scoped_schedule(request, pk):
    return get_object_or_404(ServiceSchedule.objects.for_operator(request.operator), pk=pk)


class ScheduleListView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def get(self, request, operator_id):
        schedules = ServiceSchedule.objects.for_operator(request.operator).select_related("route")
        return Response({"results": ServiceScheduleSerializer(schedules, many=True).data})

    def post(self, request, operator_id):
        serializer = ServiceScheduleSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        schedule = serializer.save(operator=request.operator)
        audit(
            "schedule.created",
            actor=request.user,
            operator=request.operator,
            obj=schedule,
            request=request,
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class ScheduleDetailView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def get(self, request, operator_id, pk):
        return Response(ServiceScheduleSerializer(scoped_schedule(request, pk)).data)

    def patch(self, request, operator_id, pk):
        schedule = scoped_schedule(request, pk)
        serializer = ServiceScheduleSerializer(
            schedule,
            data=request.data,
            partial=True,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        audit(
            "schedule.updated",
            actor=request.user,
            operator=request.operator,
            obj=schedule,
            request=request,
        )
        return Response(serializer.data)


class ScheduleExceptionListView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def post(self, request, operator_id, schedule_id):
        schedule = scoped_schedule(request, schedule_id)
        if ScheduleException.objects.filter(
            schedule=schedule, date=request.data.get("date")
        ).exists():
            from rest_framework.exceptions import ValidationError

            raise ValidationError({"date": "Exception already exists for this date."})
        serializer = ScheduleExceptionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        exception = serializer.save(operator=request.operator, schedule=schedule)
        audit(
            "schedule.exception_added",
            actor=request.user,
            operator=request.operator,
            obj=exception,
            request=request,
            extra={"date": str(exception.date)},
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def get(self, request, operator_id, schedule_id):
        schedule = scoped_schedule(request, schedule_id)
        exceptions = schedule.exceptions.all()
        return Response({"results": ScheduleExceptionSerializer(exceptions, many=True).data})
