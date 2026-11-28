"""Describe a CUSTOM authentication class to drf-spectacular (OpenAPI), so the schema declares which operations expect credentials.

Without this, every view using the class logs "could not resolve authenticator ..." and tools that read the schema
(documentation, Schemathesis, the drf-pentest probe) cannot tell protected operations from public ones.

Adapt `target_class`, `name` and the definition, then import this module once at start-up (e.g. from `config/urls.py`):
    import myapp.schema  # noqa: F401
"""
from django.conf import settings
from drf_spectacular.extensions import OpenApiAuthenticationExtension


class CookieJWTAuthenticationScheme(OpenApiAuthenticationExtension):
    target_class = "myapp.authentication.CookieJWTAuthentication"      # <- your class (dotted path)
    name = "cookieJwtAuth"

    def get_security_definition(self, auto_schema):
        return {
            "type": "apiKey",
            "in": "cookie",
            "name": getattr(settings, "JWT_ACCESS_COOKIE_NAME", "access_token"),
            "description": "JWT access token in an HttpOnly cookie. Unsafe methods also require the CSRF token in X-CSRFToken.",
        }

# Bearer-token variant:
#     return {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}
