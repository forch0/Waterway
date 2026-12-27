from django.urls import path

from .views import (
    ChecklistTemplateItemView,
    ChecklistTemplateListView,
    CorrectiveActionCloseView,
    CorrectiveActionListView,
    HoldLiftView,
    HoldListView,
    RunSubmitView,
    TripChecklistRunView,
)

urlpatterns = [
    path(
        "operators/<uuid:operator_id>/checklist-templates",
        ChecklistTemplateListView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/checklist-templates/<uuid:template_id>/items",
        ChecklistTemplateItemView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/trips/<uuid:trip_id>/checklist",
        TripChecklistRunView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/checklist-runs/<uuid:pk>/submit",
        RunSubmitView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/trips/<uuid:trip_id>/holds",
        HoldListView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/holds/<uuid:pk>/lift",
        HoldLiftView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/corrective-actions",
        CorrectiveActionListView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/corrective-actions/<uuid:pk>/close",
        CorrectiveActionCloseView.as_view(),
    ),
]
