"""Central DRF exception handler: generic answers for unexpected errors, server-side traces, request id.

settings.py:
    REST_FRAMEWORK = {"EXCEPTION_HANDLER": "config.exceptions.safe_exception_handler", ...}

Behaviour
- Normal API errors (validation, 401/403/404/405/429...) keep DRF's status and body.
- Django's own ValidationError / PermissionDenied / Http404 raised from services are converted to 400/403/404.
- Anything else is logged with its stack trace and answered with a generic 500 (no SQL, paths or internals).
"""
import logging

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger("app.errors")


def _request_id(context) -> str:
    request = context.get("request")
    return getattr(getattr(request, "_request", request), "request_id", "-") if request is not None else "-"


def safe_exception_handler(exc, context):
    if isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, DjangoPermissionDenied):
        exc = exceptions.PermissionDenied()
    elif isinstance(exc, DjangoValidationError):
        exc = exceptions.ValidationError(detail=getattr(exc, "message_dict", None) or exc.messages)

    response = exception_handler(exc, context)
    request_id = _request_id(context)

    if response is not None:
        if response.status_code in (401, 403):
            view = context.get("view")
            logger.warning("access denied status=%s view=%s request_id=%s", response.status_code,
                           view.__class__.__name__ if view else "-", request_id)
        response["X-Request-ID"] = request_id
        return response

    view = context.get("view")
    logger.error("unhandled error view=%s request_id=%s", view.__class__.__name__ if view else "-", request_id, exc_info=exc)
    return Response({"detail": "Internal server error.", "request_id": request_id},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR, headers={"X-Request-ID": request_id})
