from django.urls import path

from .views import (
    BookingPaymentListView,
    CashSessionCloseView,
    CashSessionListView,
    PaymentWebhookView,
    RefundListView,
    RefundProcessView,
)

urlpatterns = [
    path(
        "operators/<uuid:operator_id>/bookings/<uuid:booking_id>/payments",
        BookingPaymentListView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/payments/<uuid:payment_id>/refunds",
        RefundListView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/refunds/<uuid:pk>/process",
        RefundProcessView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/cash-sessions",
        CashSessionListView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/cash-sessions/<uuid:pk>/close",
        CashSessionCloseView.as_view(),
    ),
    path("webhooks/payments/<str:provider>", PaymentWebhookView.as_view()),
]
