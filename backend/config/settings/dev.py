"""Development settings."""

from .base import *

DEBUG = True

SECRET_KEY = env("SECRET_KEY", default="django-insecure-dev-key")

ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
