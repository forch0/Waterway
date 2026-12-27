"""Root URL configuration."""

from django.contrib import admin
from django.urls import path

from config import views

urlpatterns = [
    path("healthz", views.healthz, name="healthz"),
    path("api/v1/version", views.version, name="api-version"),
    path("admin/", admin.site.urls),
]
