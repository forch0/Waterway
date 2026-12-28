from django.urls import path

from .views import (
    SyncDeviceListView,
    SyncDeviceRevokeView,
    SyncPullView,
    SyncPushView,
)

urlpatterns = [
    path("operators/<uuid:operator_id>/sync/devices", SyncDeviceListView.as_view()),
    path(
        "operators/<uuid:operator_id>/sync/devices/<uuid:pk>/revoke",
        SyncDeviceRevokeView.as_view(),
    ),
    path("operators/<uuid:operator_id>/sync/push", SyncPushView.as_view()),
    path("operators/<uuid:operator_id>/sync/pull", SyncPullView.as_view()),
]
