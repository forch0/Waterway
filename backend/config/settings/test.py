"""Test settings — fast, in-memory, no external services required."""

from .base import *

DEBUG = False

DATABASES = {
    "default": env.db("DATABASE_URL", default="sqlite:///:memory:"),
}

CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
}

CELERY_TASK_ALWAYS_EAGER = True

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# Refuse unscoped .all() on TenantScopedModel querysets during tests.
TENANT_GUARD = True
