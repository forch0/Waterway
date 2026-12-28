"""Root URL configuration."""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from config import views

urlpatterns = [
    path("healthz", views.healthz, name="healthz"),
    path("metrics", views.metrics, name="metrics"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    path("api/v1/version", views.version, name="api-version"),
    path("api/v1/", include("accounts.urls")),
    path("api/v1/", include("operators.urls")),
    path("api/v1/", include("terminals.urls")),
    path("api/v1/", include("routes.urls")),
    path("api/v1/", include("schedules.urls")),
    path("api/v1/", include("vessels.urls")),
    path("api/v1/", include("crew.urls")),
    path("api/v1/", include("trips.urls")),
    path("api/v1/", include("safety.urls")),
    path("api/v1/", include("bookings.urls")),
    path("api/v1/", include("payments.urls")),
    path("api/v1/", include("manifests.urls")),
    path("api/v1/", include("security_operations.urls")),
    path("api/v1/", include("incidents.urls")),
    path("api/v1/", include("notifications.urls")),
    path("api/v1/", include("offline.urls")),
    path("api/v1/", include("reporting.urls")),
    path("admin/", admin.site.urls),
]
