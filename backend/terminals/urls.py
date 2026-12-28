from django.urls import path

from .views import TerminalDetailView, TerminalListView

urlpatterns = [
    path("operators/<uuid:operator_id>/terminals", TerminalListView.as_view()),
    path(
        "operators/<uuid:operator_id>/terminals/<uuid:pk>",
        TerminalDetailView.as_view(),
    ),
]
