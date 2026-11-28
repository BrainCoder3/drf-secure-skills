"""Hardened security settings, env-driven, safe by default. Import at the END of settings.py:

    from .security_settings import *  # noqa: F401,F403

Everything unsafe is an explicit opt-in. Required env vars (fail fast): DJANGO_SECRET_KEY, DJANGO_ALLOWED_HOSTS.
Optional: DJANGO_DEBUG, TRUST_PROXY_SSL_HEADER, SECURE_HSTS_SECONDS, CORS_ALLOWED_ORIGINS, CSRF_TRUSTED_ORIGINS.
See references/settings-hardened.md for the reasoning behind each line (Django 5.2 / DRF 3.17+).
"""
import os
from datetime import timedelta


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


def _list(name: str) -> list:
    return [v.strip() for v in os.getenv(name, "").split(",") if v.strip()]


DEBUG = _bool("DJANGO_DEBUG", False)
IS_PRODUCTION = not DEBUG

SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]                      # KeyError = refuse to start
if IS_PRODUCTION and (len(SECRET_KEY) < 50 or SECRET_KEY.startswith("django-insecure-")):
    raise RuntimeError("DJANGO_SECRET_KEY is too weak for production (>= 50 random chars, not django-insecure-*).")

ALLOWED_HOSTS = _list("DJANGO_ALLOWED_HOSTS")
if IS_PRODUCTION and (not ALLOWED_HOSTS or "*" in ALLOWED_HOSTS):
    raise RuntimeError("DJANGO_ALLOWED_HOSTS must list real hostnames in production.")

# --- Transport -------------------------------------------------------------------------------------------------------
SECURE_SSL_REDIRECT = IS_PRODUCTION
SESSION_COOKIE_SECURE = IS_PRODUCTION
CSRF_COOKIE_SECURE = IS_PRODUCTION
SECURE_HSTS_SECONDS = int(os.getenv("SECURE_HSTS_SECONDS", "3600")) if IS_PRODUCTION else 0   # ramp to 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = _bool("SECURE_HSTS_INCLUDE_SUBDOMAINS", False)
SECURE_HSTS_PRELOAD = _bool("SECURE_HSTS_PRELOAD", False)
if _bool("TRUST_PROXY_SSL_HEADER", False):                          # ONLY behind a proxy that overwrites the header
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# --- Headers ---------------------------------------------------------------------------------------------------------
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"                              # never "no-referrer": breaks CSRF over HTTPS
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
# CSP: Django 6.0 -> add django.middleware.csp.ContentSecurityPolicyMiddleware and:
#   from django.utils.csp import CSP; SECURE_CSP = {"default-src": [CSP.NONE], "frame-ancestors": [CSP.NONE]}   # pure JSON API
# Django 5.x -> django-csp or set the header at the reverse proxy.

# --- Cookies / CSRF / CORS -------------------------------------------------------------------------------------------
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_TRUSTED_ORIGINS = _list("CSRF_TRUSTED_ORIGINS")                # exact origins with scheme
CORS_ALLOWED_ORIGINS = _list("CORS_ALLOWED_ORIGINS")                # exact origins; never allow-all
CORS_ALLOW_CREDENTIALS = bool(CORS_ALLOWED_ORIGINS)

# --- Limits ----------------------------------------------------------------------------------------------------------
DATA_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FIELDS = 1000
DATA_UPLOAD_MAX_NUMBER_FILES = 20
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024

# --- Passwords -------------------------------------------------------------------------------------------------------
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",             # pip install "django[argon2]"
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",             # keep: existing users upgrade at next login
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- DRF -------------------------------------------------------------------------------------------------------------
TRUSTED_PROXY_COUNT = int(os.getenv("TRUSTED_PROXY_COUNT", "0"))    # used by config.throttles
REST_FRAMEWORK = {
    # "DEFAULT_AUTHENTICATION_CLASSES": [...],                      # choose deliberately (cookie-JWT must enforce CSRF)
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"]
    + (["rest_framework.renderers.BrowsableAPIRenderer"] if DEBUG else []),
    "DEFAULT_PAGINATION_CLASS": "config.pagination.SafePageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_THROTTLE_CLASSES": ["config.throttles.TrustedProxyScopedRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"auth_login": "10/min", "auth_login_account": "10/hour", "auth_register": "5/hour"},
    "EXCEPTION_HANDLER": "config.exceptions.safe_exception_handler",
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=10),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "ALGORITHM": "HS256",
    "UPDATE_LAST_LOGIN": False,
}

# --- Logging ---------------------------------------------------------------------------------------------------------
from .logging_config import LOGGING  # noqa: E402,F401  (stdout, request id, redaction)
