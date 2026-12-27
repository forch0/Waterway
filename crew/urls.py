from django.urls import path

from .views import (
    CrewCredentialListView,
    CrewCredentialReviewView,
    CrewDetailView,
    CrewListView,
)

urlpatterns = [
    path("operators/<uuid:operator_id>/crew", CrewListView.as_view()),
    path(
        "operators/<uuid:operator_id>/crew/<uuid:pk>",
        CrewDetailView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/crew/<uuid:crew_id>/credentials",
        CrewCredentialListView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/crew-credentials/<uuid:pk>/review",
        CrewCredentialReviewView.as_view(),
    ),
]
