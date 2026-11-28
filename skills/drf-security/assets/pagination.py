"""Bounded pagination (OWASP API4). settings: REST_FRAMEWORK = {"DEFAULT_PAGINATION_CLASS": "config.pagination.SafePageNumberPagination", "PAGE_SIZE": 20}

`SafePageNumberPagination` / `SafeLimitOffsetPagination`: the default envelope with a hard maximum page size.
`BoundedListPagination`: for short lists the frontend reads as ONE plain array. Use it INSTEAD of `pagination_class = None`
(an unpaginated list is an unbounded response); the shape is unchanged but the size is capped and truncation is signalled.
"""
import logging

from rest_framework.pagination import BasePagination, LimitOffsetPagination, PageNumberPagination
from rest_framework.response import Response

logger = logging.getLogger("app.performance")


class SafePageNumberPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class SafeLimitOffsetPagination(LimitOffsetPagination):
    default_limit = 20
    max_limit = 100


class BoundedListPagination(BasePagination):
    """
    For short lists that the frontend consumes as ONE plain JSON array (FAQ, categories, links...).

    The response shape is unchanged (a plain array, no `count/next/results` envelope), but the list can never grow without bound:
    at most `max_items` rows are fetched and serialised (a view may override `max_items`). When the cap is hit the response carries
    `X-Result-Truncated: true` and a warning is logged, so an editorial list that outgrew its design is noticed instead of silently
    becoming a slow, huge response.
    """

    max_items = 500

    def paginate_queryset(self, queryset, request, view=None):
        cap = getattr(view, "max_items", self.max_items)
        items = list(queryset[: cap + 1])
        self.truncated = len(items) > cap
        if self.truncated:
            logger.warning("list truncated view=%s cap=%s", view.__class__.__name__ if view is not None else "-", cap)
        return items[:cap]

    def get_paginated_response(self, data):
        response = Response(data)
        if self.truncated:
            response["X-Result-Truncated"] = "true"
        return response

    def get_paginated_response_schema(self, schema):
        return schema                       # documented as the plain array it is

    def get_schema_operation_parameters(self, view):
        return []
