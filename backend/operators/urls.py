from django.urls import path

from .views import (
    BrandingView,
    DocumentListView,
    DocumentReviewView,
    EscalationContactDetailView,
    EscalationContactListView,
    OperatorDetailView,
    OperatorListCreateView,
    OperatorStatusView,
    SettingListView,
)

urlpatterns = [
    path("operators", OperatorListCreateView.as_view()),
    path("operators/<uuid:operator_id>", OperatorDetailView.as_view()),
    path("operators/<uuid:operator_id>/status", OperatorStatusView.as_view()),
    path("operators/<uuid:operator_id>/documents", DocumentListView.as_view()),
    path(
        "operators/<uuid:operator_id>/documents/<uuid:pk>/review",
        DocumentReviewView.as_view(),
    ),
    path("operators/<uuid:operator_id>/branding", BrandingView.as_view()),
    path("operators/<uuid:operator_id>/settings", SettingListView.as_view()),
    path(
        "operators/<uuid:operator_id>/escalation-contacts",
        EscalationContactListView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/escalation-contacts/<uuid:pk>",
        EscalationContactDetailView.as_view(),
    ),
]
