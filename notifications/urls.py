from django.urls import path

from .views import (
    NotificationListView,
    NotificationTemplateListView,
    NotificationTestView,
)

urlpatterns = [
    path("operators/<uuid:operator_id>/notifications", NotificationListView.as_view()),
    path(
        "operators/<uuid:operator_id>/notification-templates",
        NotificationTemplateListView.as_view(),
    ),
    path(
        "operators/<uuid:operator_id>/notifications/test",
        NotificationTestView.as_view(),
    ),
]
