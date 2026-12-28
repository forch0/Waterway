from django.urls import path

from .views import (
    ManifestDownloadView,
    ManifestRevokeView,
    TripBoardingListView,
    TripManifestListView,
)

urlpatterns = [
    path(
        "operators/<uuid:operator_id>/trips/<uuid:trip_id>/boardings",
        TripBoardingListView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/trips/<uuid:trip_id>/manifests",
        TripManifestListView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/manifests/<uuid:pk>/download",
        ManifestDownloadView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/manifests/<uuid:pk>/revoke",
        ManifestRevokeView.as_view(),
    ),
]
