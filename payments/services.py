"""Payment orchestration — record/initiate, webhooks, refunds, tills."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from bookings.models import Booking
from bookings.services import confirm_booking

from .models import CashSession, Payment, Refund
from .providers import get_provider


@transaction.atomic
def record_payment(*, operator, booking: Booking, provider_code: str, recorded_by=None) -> Payment:
    """Initiate a payment for a pending booking.

    Cash requires an open till for the agent; online providers return
    ``next_action`` metadata for the client to complete.
    """
    if booking.status != Booking.Status.PENDING:
        raise ValidationError("Booking is not awaiting payment.")
    provider = get_provider(provider_code)

    session = None
    if provider_code == "cash":
        if recorded_by is None:
            raise ValidationError("Cash payments need a recording agent.")
        session = CashSession.objects.filter(
            operator=operator,
            agent=recorded_by,
            status=CashSession.Status.OPEN,
        ).first()
        if session is None:
            raise ValidationError("No open cash session — open a till before taking cash.")

    payment = Payment.objects.create(
        operator=operator,
        booking=booking,
        provider=provider_code,
        amount_minor=booking.total_minor,
        currency=booking.currency,
        recorded_by=recorded_by,
        cash_session=session,
    )
    result = provider.initiate(payment)
    payment.provider_ref = result.get("provider_ref", "")
    if result.get("success") and provider_code == "cash":
        # Cash settles immediately on receipt.
        _succeed(payment)
        confirm_booking(booking)
    payment.save()
    return payment


def _succeed(payment: Payment) -> None:
    payment.status = Payment.Status.SUCCEEDED
    payment.confirmed_at = timezone.now()


@transaction.atomic
def process_webhook(provider_code: str, event: dict) -> Payment | None:
    """Apply a verified webhook — idempotent via unique provider_ref."""
    provider_ref = event.get("provider_ref", "")
    if not provider_ref:
        raise ValidationError("Webhook missing provider_ref.")
    payment = Payment.objects.filter(provider_ref=provider_ref).first()
    if payment is None:
        return None  # unknown transaction — acknowledge, ignore
    if payment.status != Payment.Status.INITIATED:
        return payment  # replay — already final
    if event.get("status") == "succeeded":
        _succeed(payment)
        confirm_booking(payment.booking)
    else:
        payment.status = Payment.Status.FAILED
    payment.save()
    return payment


@transaction.atomic
def request_refund(
    *, operator, payment: Payment, amount_minor: int, reason="", requested_by=None
) -> Refund:
    if payment.status not in (Payment.Status.SUCCEEDED, Payment.Status.PARTIALLY_REFUNDED):
        raise ValidationError("Only succeeded payments can be refunded.")
    refunded = sum(
        payment.refunds.filter(status=Refund.Status.SUCCEEDED).values_list(
            "amount_minor", flat=True
        )
    )
    if amount_minor <= 0 or refunded + amount_minor > payment.amount_minor:
        raise ValidationError("Refund exceeds the refundable balance.")
    return Refund.objects.create(
        operator=operator,
        payment=payment,
        booking=payment.booking,
        amount_minor=amount_minor,
        reason=reason,
        requested_by=requested_by,
    )


@transaction.atomic
def process_refund(refund: Refund, *, approved_by) -> Refund:
    """Approve + settle a refund through the original provider."""
    if refund.status not in (Refund.Status.REQUESTED, Refund.Status.APPROVED):
        raise ValidationError("Refund already processed.")
    provider = get_provider(refund.payment.provider)
    result = provider.refund(refund.payment, refund.amount_minor)
    refund.approved_by = approved_by
    refund.processed_at = timezone.now()
    if result.get("success"):
        refund.status = Refund.Status.SUCCEEDED
        refund.provider_ref = result.get("provider_ref", "")
        payment = refund.payment
        refunded_total = (
            sum(
                payment.refunds.filter(status=Refund.Status.SUCCEEDED)
                .exclude(pk=refund.pk)
                .values_list("amount_minor", flat=True)
            )
            + refund.amount_minor
        )
        payment.status = (
            Payment.Status.REFUNDED
            if refunded_total >= payment.amount_minor
            else Payment.Status.PARTIALLY_REFUNDED
        )
        payment.save(update_fields=["status", "updated_at"])
    else:
        refund.status = Refund.Status.FAILED
    refund.save()
    return refund


@transaction.atomic
def open_till(*, operator, agent, terminal=None, opening_float_minor=0) -> CashSession:
    if CashSession.objects.filter(
        operator=operator, agent=agent, status=CashSession.Status.OPEN
    ).exists():
        raise ValidationError("Agent already has an open session.")
    return CashSession.objects.create(
        operator=operator,
        agent=agent,
        terminal=terminal,
        opening_float_minor=opening_float_minor,
    )


@transaction.atomic
def close_till(session: CashSession, declared_closing_minor: int) -> CashSession:
    """Close a till and compute the reconciliation variance."""
    if session.status == CashSession.Status.CLOSED:
        raise ValidationError("Session already closed.")
    collected = sum(
        session.payments.filter(
            status__in=(
                Payment.Status.SUCCEEDED,
                Payment.Status.PARTIALLY_REFUNDED,
                Payment.Status.REFUNDED,
            )
        ).values_list("amount_minor", flat=True)
    )
    refunded = sum(
        session.payments.filter(
            status__in=(
                Payment.Status.PARTIALLY_REFUNDED,
                Payment.Status.REFUNDED,
            )
        ).values_list("refunds__amount_minor", flat=True)
    )
    session.expected_closing_minor = session.opening_float_minor + collected - (refunded or 0)
    session.declared_closing_minor = declared_closing_minor
    session.variance_minor = declared_closing_minor - session.expected_closing_minor
    session.status = CashSession.Status.CLOSED
    session.closed_at = timezone.now()
    session.save()
    return session
