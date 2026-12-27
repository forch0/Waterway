from django.urls import path

from .views import (
    BookingCancelView,
    BookingDetailView,
    BookingListCreateView,
    PublicBookingCreateView,
    PublicBookingDetailView,
)

urlpatterns = [
    path("operators/<uuid:operator_id>/bookings", BookingListCreateView.as_view()),
    path(
        "operators/<uuid:operator_id>/bookings/<uuid:pk>",
        BookingDetailView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/bookings/<uuid:pk>/cancel",
        BookingCancelView.as_view(),
    ),
    path("public/bookings", PublicBookingCreateView.as_view()),
    path("public/bookings/<str:ref>", PublicBookingDetailView.as_view()),
]
