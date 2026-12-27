from django.urls import path

from .views import (
    ScheduleDetailView,
    ScheduleExceptionListView,
    ScheduleListView,
)

urlpatterns = [
    path("operators/<uuid:operator_id>/schedules", ScheduleListView.as_view()),
    path(
        "operators/<uuid:operator_id>/schedules/<uuid:pk>",
        ScheduleDetailView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/schedules/<uuid:schedule_id>/exceptions",
        ScheduleExceptionListView.as_view(),
    ),
]
