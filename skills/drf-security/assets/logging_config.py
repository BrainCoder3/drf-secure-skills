"""Secure, debuggable LOGGING (12-factor: stdout; request ids; no secrets). `from config.logging_config import LOGGING`.

What to log (OWASP Logging): auth success/failure, 401/403, throttling, validation floods, uploads, admin/role changes.
What never to log: passwords, tokens, Authorization/Cookie headers, session ids, full PII/payment data.
"""
import os
import re

SENSITIVE = re.compile(r"(?i)(password|passwd|secret|token|authorization|api[_-]?key|cookie|set-cookie)(['\"]?\s*[:=]\s*)(['\"]?)[^\s,'\"}&]+")


class RedactFilter:
    """Masks obvious secrets in already-formatted messages (a safety net, not a substitute for not logging them)."""

    def filter(self, record):
        try:
            msg = record.getMessage()
        except Exception:
            return True
        record.msg, record.args = SENSITIVE.sub(r"\1\2\3[REDACTED]", msg), ()
        return True


LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,          # True would silently disable Django's own loggers
    "filters": {
        "request_id": {"()": "config.request_id.RequestIdFilter"},
        "redact": {"()": "config.logging_config.RedactFilter"},
    },
    "formatters": {
        "std": {"format": "%(asctime)s %(levelname)s %(name)s [%(request_id)s] %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "stream": "ext://sys.stdout",
                    "filters": ["request_id", "redact"], "formatter": "std"},
    },
    "root": {"handlers": ["console"], "level": os.getenv("LOG_LEVEL", "INFO")},
    "loggers": {
        "django.request": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "django.security": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "app.errors": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "app.security": {"handlers": ["console"], "level": "INFO", "propagate": False},   # audit trail: logging.getLogger("app.security")
    },
}
