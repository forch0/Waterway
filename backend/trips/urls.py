from django.urls import path

from .views import (
    ScheduleGenerateTripsView,
    TripCrewAssignmentView,
    TripDetailView,
    TripListView,
    TripTransitionView,
)

urlpatterns = [
    path("operators/<uuid:operator_id>/trips", TripListView.as_view()),
    path(
        "operators/<uuid:operator_id>/trips/<uuid:pk>",
        TripDetailView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/trips/<uuid:pk>/transition",
        TripTransitionView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/trips/<uuid:pk>/assignments",
        TripCrewAssignmentView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/schedules/<uuid:schedule_id>/generate-trips",
        ScheduleGenerateTripsView.as_view(),
    ),
]
