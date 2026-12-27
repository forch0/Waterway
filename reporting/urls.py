from django.urls import path

from .views import AuditLogView, OperationsSummaryView, TripCloseoutView

urlpatterns = [
    path(
        "operators/<uuid:operator_id>/reports/operations",
        OperationsSummaryView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/trips/<uuid:trip_id>/closeout",
        TripCloseoutView.as_view(),
    ),
    path("operators/<uuid:operator_id>/audit-log", AuditLogView.as_view()),
]
