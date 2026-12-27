from django.urls import path

from .views import (
    FareRuleDetailView,
    FareRuleListView,
    RouteDetailView,
    RouteListView,
)

urlpatterns = [
    path("operators/<uuid:operator_id>/routes", RouteListView.as_view()),
    path(
        "operators/<uuid:operator_id>/routes/<uuid:pk>",
        RouteDetailView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/routes/<uuid:route_id>/fare-rules",
        FareRuleListView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/fare-rules/<uuid:pk>",
        FareRuleDetailView.as_view(),
    ),
]
