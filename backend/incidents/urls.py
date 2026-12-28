from django.urls import path

from .views import (
    IncidentDetailView,
    IncidentDismissView,
    IncidentListView,
    IncidentResolveView,
    IncidentVerifyView,
    PublicNoticeListView,
    RouteNoticeDetailView,
    RouteNoticeListView,
)

urlpatterns = [
    path("operators/<uuid:operator_id>/incidents", IncidentListView.as_view()),
    path("operators/<uuid:operator_id>/incidents/<uuid:pk>", IncidentDetailView.as_view()),
    path(
        "operators/<uuid:operator_id>/incidents/<uuid:pk>/verify",
        IncidentVerifyView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/incidents/<uuid:pk>/resolve",
        IncidentResolveView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/incidents/<uuid:pk>/dismiss",
        IncidentDismissView.as_view(),
    ),
    path("operators/<uuid:operator_id>/route-notices", RouteNoticeListView.as_view()),
    path(
        "operators/<uuid:operator_id>/route-notices/<uuid:pk>",
        RouteNoticeDetailView.as_view(),
    ),
    path("public/operators/<uuid:operator_id>/notices", PublicNoticeListView.as_view()),
]
