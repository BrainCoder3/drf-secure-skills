"""Request-id middleware + logging filter (no third-party dependency).

Every log line gets the request id; the id is returned in the X-Request-ID response header, so a user report maps to a log line.
Client-supplied ids are accepted only when they look like a UUID/hex token (they are labels, never authentication).

settings.py:
    MIDDLEWARE = ["config.request_id.RequestIdMiddleware", ...]       # first
    LOGGING filters: {"request_id": {"()": "config.request_id.RequestIdFilter"}}     (see logging_config.py)
"""
import contextvars
import re
import uuid

_request_id = contextvars.ContextVar("request_id", default="-")
_VALID = re.compile(r"^[A-Za-z0-9-]{8,64}$")


def get_request_id() -> str:
    return _request_id.get()


class RequestIdMiddleware:
    header = "HTTP_X_REQUEST_ID"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        incoming = request.META.get(self.header, "")
        rid = incoming if _VALID.match(incoming) else uuid.uuid4().hex
        token = _request_id.set(rid)
        request.request_id = rid
        try:
            response = self.get_response(request)
        finally:
            _request_id.reset(token)
        response["X-Request-ID"] = rid
        return response


class RequestIdFilter:
    """logging.Filter-compatible (dictConfig '()' factory). Adds %(request_id)s to every record."""

    def filter(self, record):
        rid = _request_id.get()
        if rid == "-":
            # django.request logs 4xx/5xx after the middleware chain returned (context already reset):
            # Django attaches the request to the record, and the middleware stored the id on it.
            rid = getattr(getattr(record, "request", None), "request_id", "-")
        record.request_id = rid
        return True
