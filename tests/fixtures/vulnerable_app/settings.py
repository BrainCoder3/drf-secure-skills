"""DELIBERATELY INSECURE fixture used by the scanner tests. Never copy.  # drf-security: ignore-file[DJ999]"""
from datetime import timedelta

SECRET_KEY = "super-secret-hardcoded-key-123"
DEBUG = True
ALLOWED_HOSTS = ["*"]
CORS_ALLOW_ALL_ORIGINS = True

INSTALLED_APPS = ["rest_framework", "corsheaders"]

REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(days=7),
    "ALGORITHM": "none",
    "SIGNING_KEY": "hardcoded-signing-key",
}

DATABASES = {"default": {"ENGINE": "django.db.backends.postgresql", "OPTIONS": {"sslmode": "disable"}}}
