"""Throttles that do not trust a forgeable X-Forwarded-For, plus a per-account login throttle.

settings.py:
    TRUSTED_PROXY_COUNT = 1          # proxies you control in front of Django (0 = use REMOTE_ADDR only)
    REST_FRAMEWORK = {
        "DEFAULT_THROTTLE_CLASSES": ["config.throttles.TrustedProxyScopedRateThrottle"],
        "DEFAULT_THROTTLE_RATES": {"auth_login": "10/min", "auth_login_account": "10/hour", "auth_register": "5/hour"},
    }
Views opt in with `throttle_scope = "auth_login"` (ScopedRateThrottle semantics: views without a scope are not throttled
by this class, so also keep AnonRateThrottle/UserRateThrottle in the defaults for a global floor).

Reminder: DRF throttling is cache-based and non-atomic, and LocMemCache is per process. Use a shared cache (Redis) and enforce
hard limits at the reverse proxy/WAF too.
"""
import hashlib

from django.conf import settings
from rest_framework.throttling import ScopedRateThrottle, SimpleRateThrottle


class TrustedProxyScopedRateThrottle(ScopedRateThrottle):
    """Client IP = the X-Forwarded-For entry appended by the Nth trusted proxy, never what the client claims."""

    def get_ident(self, request):
        proxies = getattr(settings, "TRUSTED_PROXY_COUNT", 0)
        if proxies > 0:
            forwarded = [p.strip() for p in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if p.strip()]
            if len(forwarded) >= proxies:
                return forwarded[-proxies]
        return request.META.get("REMOTE_ADDR", "")


class LoginAccountThrottle(SimpleRateThrottle):
    """Brute force of ONE account regardless of origin. Only a digest of the identifier is used as cache key."""

    scope = "auth_login_account"
    identifier_fields = ("email", "username")

    def get_cache_key(self, request, view):
        data = getattr(request, "data", None)
        raw = ""
        if hasattr(data, "get"):
            for f in self.identifier_fields:
                raw = str(data.get(f, "")).strip().lower()
                if raw:
                    break
        if not raw:
            return None
        return self.cache_format % {"scope": self.scope, "ident": hashlib.sha256(raw.encode()).hexdigest()}
