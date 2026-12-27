"""Crew registry + credential review endpoints (06 doc)."""

from django.utils import timezone
from rest_framework import status
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.services import audit
from core.permissions import OperatorScopedPermission

from .models import CrewCredential, CrewMember
from .serializers import (
    CredentialReviewSerializer,
    CrewCredentialSerializer,
    CrewMemberSerializer,
)

WRITERS = ("owner", "dispatcher")


def scoped_crew(request, pk):
    return get_object_or_404(CrewMember.objects.for_operator(request.operator), pk=pk)


class CrewListView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def get(self, request, operator_id):
        crew = CrewMember.objects.for_operator(request.operator)
        return Response(
            {"results": CrewMemberSerializer(crew, many=True, context={"request": request}).data}
        )

    def post(self, request, operator_id):
        serializer = CrewMemberSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        member = serializer.save(operator=request.operator)
        audit(
            "crew.created",
            actor=request.user,
            operator=request.operator,
            obj=member,
            request=request,
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class CrewDetailView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def get(self, request, operator_id, pk):
        return Response(
            CrewMemberSerializer(scoped_crew(request, pk), context={"request": request}).data
        )

    def patch(self, request, operator_id, pk):
        member = scoped_crew(request, pk)
        serializer = CrewMemberSerializer(
            member,
            data=request.data,
            partial=True,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        audit(
            "crew.updated",
            actor=request.user,
            operator=request.operator,
            obj=member,
            request=request,
        )
        return Response(serializer.data)


class CrewCredentialListView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def get(self, request, operator_id, crew_id):
        member = scoped_crew(request, crew_id)
        return Response(
            {"results": CrewCredentialSerializer(member.credentials.all(), many=True).data}
        )

    def post(self, request, operator_id, crew_id):
        member = scoped_crew(request, crew_id)
        serializer = CrewCredentialSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cred = serializer.save(operator=request.operator, crew_member=member)
        audit(
            "crew.credential_uploaded",
            actor=request.user,
            operator=request.operator,
            obj=cred,
            request=request,
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class CrewCredentialReviewView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = WRITERS
    read_roles = ()

    def post(self, request, operator_id, pk):
        cred = get_object_or_404(CrewCredential.objects.for_operator(request.operator), pk=pk)
        serializer = CredentialReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cred.status = serializer.validated_data["outcome"]
        cred.reviewed_by = request.user
        cred.reviewed_at = timezone.now()
        cred.save(update_fields=["status", "reviewed_by", "reviewed_at"])
        audit(
            f"crew.credential_{cred.status}",
            actor=request.user,
            operator=request.operator,
            obj=cred,
            request=request,
        )
        return Response(CrewCredentialSerializer(cred).data)
