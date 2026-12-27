from django.urls import path

from .views import (
    OverdueAlertAcknowledgeView,
    OverdueAlertListView,
    OverdueAlertResolveView,
    SmsCheckInView,
    TripCheckInListView,
)

urlpatterns = [
    path(
        "operators/<uuid:operator_id>/trips/<uuid:trip_id>/checkins",
        TripCheckInListView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/overdue-alerts",
        OverdueAlertListView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/overdue-alerts/<uuid:pk>/acknowledge",
        OverdueAlertAcknowledgeView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/overdue-alerts/<uuid:pk>/resolve",
        OverdueAlertResolveView.as_view(),
    ),
    path("checkins/sms", SmsCheckInView.as_view()),
]
