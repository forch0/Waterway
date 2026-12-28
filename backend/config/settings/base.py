"""Base settings shared by every environment.

Environment-specific overrides live in dev.py, test.py and prod.py.
Secrets and environment values come from the environment / .env file only.
"""

from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, []),
    CSRF_TRUSTED_ORIGINS=(list, []),
    CORS_ALLOWED_ORIGINS=(list, []),
)
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY", default="django-insecure-change-me")
DEBUG = env("DEBUG")
ALLOWED_HOSTS = env("ALLOWED_HOSTS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "corsheaders",
    "rest_framework",
    "drf_spectacular",
    "django_filters",
    "django_otp",
    "django_otp.plugins.otp_totp",
    # Local domain apps are registered here as each docs/backend phase lands.
    "core",
    "operators",
    "accounts",
    "terminals",
    "routes",
    "schedules",
    "vessels",
    "crew",
    "trips",
    "safety",
    "bookings",
    "payments",
    "manifests",
    "security_operations",
    "incidents",
    "notifications",
    "offline",
    "reporting",
    "audit",
]

AUTH_USER_MODEL = "accounts.User"

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "core.middleware.RequestIDMiddleware",
    "core.middleware.RequestObservabilityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_otp.middleware.OTPMiddleware",
    "accounts.middleware.MFAEnforcementMiddleware",
    "core.middleware.OperatorContextMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": env.db("DATABASE_URL", default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}"),
}
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=60)

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# UTC storage; operator-configured display timezones are a data concern.
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Redis / Celery
REDIS_URL = env("REDIS_URL", default="redis://localhost:6379/0")
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
    }
}
# Empty-string env values mean "unset" — .env.example documents leaving
# these blank to inherit REDIS_URL.
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="") or REDIS_URL
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", default="") or REDIS_URL
CELERY_TASK_ALWAYS_EAGER = env.bool("CELERY_TASK_ALWAYS_EAGER", default=False)
CELERY_TASK_TIME_LIMIT = env.int("CELERY_TASK_TIME_LIMIT", default=300)
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_BEAT_SCHEDULE = {
    "sweep-overdue-trips": {
        "task": "security_operations.tasks.sweep_overdue_trips",
        "schedule": 60.0,
    },
}

CORS_ALLOWED_ORIGINS = env("CORS_ALLOWED_ORIGINS")
CSRF_TRUSTED_ORIGINS = env("CSRF_TRUSTED_ORIGINS")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.CursorPagination",
    "PAGE_SIZE": 50,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.ScopedRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "60/minute",
        "user": "600/minute",
        # Named scopes consumed by domain apps (auth, booking,
        # ticket-validation, sensitive) — see docs/backend/02.
        "auth": "10/minute",
        "booking": "30/minute",
        "ticket-validation": "120/minute",
        "sensitive": "20/minute",
    },
    "EXCEPTION_HANDLER": "core.exceptions.waterway_exception_handler",
    "DEFAULT_SCHEMA_CLASS": "core.schema.WaterwayAutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Waterway API",
    "DESCRIPTION": (
        "Multi-tenant passenger water-transport platform — operators, "
        "trips, bookings, payments, boarding, monitoring and offline sync. "
        "Portal endpoints are session-authenticated and tenant-scoped by "
        "operator; the public surface lives under /api/v1/public/."
    ),
    "VERSION": "0.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SCHEMA_PATH_PREFIX": "/api/v1",
    "COMPONENT_SPLIT_REQUEST": True,
    "SERVERS": [
        {"url": "http://localhost:8001", "description": "local dev"},
    ],
    "TAGS": [
        {"name": "auth", "description": "Sessions, MFA, sudo re-auth, invitations"},
        {"name": "public", "description": "Unauthenticated passenger surface"},
        {"name": "operators", "description": "Tenant registry & configuration"},
        {"name": "trips", "description": "Dispatch state machine"},
        {"name": "bookings", "description": "Bookings & tickets"},
        {"name": "payments", "description": "Payments, refunds, cash sessions"},
        {"name": "manifests", "description": "Versioned boarding manifests"},
        {"name": "offline", "description": "Device sync — push/pull"},
        {"name": "reporting", "description": "Sales, reconciliation, closeouts"},
    ],
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {"()": "core.observability.JsonFormatter"},
    },
    "handlers": {
        "json_console": {
            "class": "logging.StreamHandler",
            "formatter": "json",
        },
    },
    "loggers": {
        # One JSON line per HTTP request — the metrics-free queryable
        # tail for anything Prometheus can't express (user, tenant, path).
        "waterway.request": {
            "handlers": ["json_console"],
            "level": "INFO",
            "propagate": False,
        },
    },
}

APP_VERSION = env("APP_VERSION", default="0.1.0")
