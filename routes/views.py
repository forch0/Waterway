"""Route + fare rule endpoints (05 doc)."""

from rest_framework import status
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.services import audit
from core.permissions import OperatorScopedPermission

from .models import FareRule, Route
from .serializers import FareRuleSerializer, RouteSerializer

WRITERS = ("owner", "dispatcher")


def scoped_route(request, pk):
    return get_object_or_404(Route.objects.for_operator(request.operator), pk=pk)


class RouteListView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def get(self, request, operator_id):
        routes = Route.objects.for_operator(request.operator).select_related(
            "origin", "destination"
        )
        return Response({"results": RouteSerializer(routes, many=True).data})

    def post(self, request, operator_id):
        serializer = RouteSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        route = serializer.save(operator=request.operator)
        audit(
            "route.created",
            actor=request.user,
            operator=request.operator,
            obj=route,
            request=request,
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class RouteDetailView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def get(self, request, operator_id, pk):
        return Response(RouteSerializer(scoped_route(request, pk)).data)

    def patch(self, request, operator_id, pk):
        route = scoped_route(request, pk)
        serializer = RouteSerializer(
            route,
            data=request.data,
            partial=True,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        audit(
            "route.updated",
            actor=request.user,
            operator=request.operator,
            obj=route,
            request=request,
        )
        return Response(serializer.data)


class FareRuleListView(APIView):
    """Nested under a route: /routes/{route_id}/fare-rules."""

    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def get(self, request, operator_id, route_id):
        route = scoped_route(request, route_id)
        rules = route.fare_rules.all()
        return Response({"results": FareRuleSerializer(rules, many=True).data})

    def post(self, request, operator_id, route_id):
        route = scoped_route(request, route_id)
        serializer = FareRuleSerializer(
            data=request.data, context={"request": request, "route": route}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save(operator=request.operator, route=route)
        audit(
            "fare_rule.created",
            actor=request.user,
            operator=request.operator,
            obj=route,
            request=request,
            extra={"passenger_category": serializer.validated_data["passenger_category"]},
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class FareRuleDetailView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def patch(self, request, operator_id, pk):
        rule = get_object_or_404(FareRule.objects.for_operator(request.operator), pk=pk)
        serializer = FareRuleSerializer(
            rule,
            data=request.data,
            partial=True,
            context={"request": request, "route": rule.route},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        audit(
            "fare_rule.updated",
            actor=request.user,
            operator=request.operator,
            obj=rule,
            request=request,
        )
        return Response(serializer.data)
