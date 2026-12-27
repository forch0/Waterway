from django.urls import path

from .views import (
    VesselDefectListView,
    VesselDefectResolveView,
    VesselDetailView,
    VesselDocumentListView,
    VesselDocumentReviewView,
    VesselListView,
)

urlpatterns = [
    path("operators/<uuid:operator_id>/vessels", VesselListView.as_view()),
    path(
        "operators/<uuid:operator_id>/vessels/<uuid:pk>",
        VesselDetailView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/vessels/<uuid:vessel_id>/documents",
        VesselDocumentListView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/vessel-documents/<uuid:pk>/review",
        VesselDocumentReviewView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/vessels/<uuid:vessel_id>/defects",
        VesselDefectListView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/defects/<uuid:pk>/resolve",
        VesselDefectResolveView.as_view(),
    ),
]
