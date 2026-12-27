"""Payment endpoints (10 doc): record/initiate, refunds, cash tills,
provider webhooks."""

import json

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from audit.services import audit
from bookings.models import Booking
from core.permissions import OperatorScopedPermission

from .models import CashSession, Payment, Refund
from .providers import get_provider
from .serializers import (
    CashSessionCloseSerializer,
    CashSessionOpenSerializer,
    CashSessionSerializer,
    PaymentCreateSerializer,
    PaymentSerializer,
    RefundCreateSerializer,
    RefundSerializer,
)
from .services import (
    close_till,
    open_till,
    process_refund,
    process_webhook,
    record_payment,
    request_refund,
)

SELLERS = ("owner", "dispatcher", "agent")
APPROVERS = ("owner", "dispatcher")


def _domain_errors(fn):
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except DjangoValidationError as exc:
            payload = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            raise ValidationError(payload) from exc

    return wrapper


class BookingPaymentListView(APIView):
    """Record (cash) or initiate (online) a payment against a booking."""

    permission_classes = [OperatorScopedPermission]
    required_roles = SELLERS
    read_roles = ()

    def get(self, request, operator_id, booking_id):
        booking = get_object_or_404(Booking.objects.for_operator(request.operator), pk=booking_id)
        return Response({"results": PaymentSerializer(booking.payments.all(), many=True).data})

    @_domain_errors
    def post(self, request, operator_id, booking_id):
        serializer = PaymentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking = get_object_or_404(Booking.objects.for_operator(request.operator), pk=booking_id)
        payment = record_payment(
            operator=request.operator,
            booking=booking,
            provider_code=serializer.validated_data["provider"],
            recorded_by=request.user,
        )
        audit(
            "payment.initiated",
            actor=request.user,
            operator=request.operator,
            obj=payment,
            request=request,
            extra={"provider": payment.provider},
        )
        return Response(PaymentSerializer(payment).data, status=status.HTTP_201_CREATED)


class RefundListView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = SELLERS
    read_roles = ()

    def get(self, request, operator_id, payment_id):
        payment = get_object_or_404(Payment.objects.for_operator(request.operator), pk=payment_id)
        return Response({"results": RefundSerializer(payment.refunds.all(), many=True).data})

    @_domain_errors
    def post(self, request, operator_id, payment_id):
        payment = get_object_or_404(Payment.objects.for_operator(request.operator), pk=payment_id)
        serializer = RefundCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        refund = request_refund(
            operator=request.operator,
            payment=payment,
            amount_minor=serializer.validated_data["amount_minor"],
            reason=serializer.validated_data.get("reason", ""),
            requested_by=request.user,
        )
        audit(
            "refund.requested",
            actor=request.user,
            operator=request.operator,
            obj=refund,
            request=request,
        )
        return Response(RefundSerializer(refund).data, status=status.HTTP_201_CREATED)


class RefundProcessView(APIView):
    """Approve + settle — gated to owner/dispatcher (cash leaves the till)."""

    permission_classes = [OperatorScopedPermission]
    required_roles = APPROVERS
    read_roles = ()

    @_domain_errors
    def post(self, request, operator_id, pk):
        refund = get_object_or_404(Refund.objects.for_operator(request.operator), pk=pk)
        refund = process_refund(refund, approved_by=request.user)
        audit(
            f"refund.{refund.status}",
            actor=request.user,
            operator=request.operator,
            obj=refund,
            request=request,
        )
        return Response(RefundSerializer(refund).data)


class CashSessionListView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = SELLERS
    read_roles = ()

    def get(self, request, operator_id):
        sessions = CashSession.objects.for_operator(request.operator)
        if request.query_params.get("mine"):
            sessions = sessions.filter(agent=request.user)
        return Response({"results": CashSessionSerializer(sessions[:100], many=True).data})

    @_domain_errors
    def post(self, request, operator_id):
        serializer = CashSessionOpenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        terminal = None
        if tid := serializer.validated_data.get("terminal"):
            from terminals.models import Terminal

            terminal = get_object_or_404(Terminal.objects.for_operator(request.operator), pk=tid)
        session = open_till(
            operator=request.operator,
            agent=request.user,
            terminal=terminal,
            opening_float_minor=serializer.validated_data["opening_float_minor"],
        )
        audit(
            "cash_session.opened",
            actor=request.user,
            operator=request.operator,
            obj=session,
            request=request,
        )
        return Response(CashSessionSerializer(session).data, status=status.HTTP_201_CREATED)


class CashSessionCloseView(APIView):
    permission_classes = [OperatorScopedPermission]
    required_roles = SELLERS
    read_roles = ()

    @_domain_errors
    def post(self, request, operator_id, pk):
        session = get_object_or_404(CashSession.objects.for_operator(request.operator), pk=pk)
        serializer = CashSessionCloseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session = close_till(session, serializer.validated_data["declared_closing_minor"])
        audit(
            "cash_session.closed",
            actor=request.user,
            operator=request.operator,
            obj=session,
            request=request,
            extra={"variance_minor": session.variance_minor},
        )
        return Response(CashSessionSerializer(session).data)


class PaymentWebhookView(APIView):
    """Provider callback — signature-verified, replay-safe (unique
    provider_ref). Unauthenticated by design."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "booking"

    @_domain_errors
    def post(self, request, provider):
        try:
            adapter = get_provider(provider)
        except NotImplementedError:
            return Response(status=status.HTTP_404_NOT_FOUND)
        body = request.body
        if not adapter.verify_webhook(request.headers, body):
            return Response(
                {"detail": "Invalid signature."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        event = json.loads(body or b"{}")
        process_webhook(provider, event)
        return Response(status=status.HTTP_204_NO_CONTENT)
