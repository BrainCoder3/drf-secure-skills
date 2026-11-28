"""Bounded pagination (OWASP API4). settings: REST_FRAMEWORK = {"DEFAULT_PAGINATION_CLASS": "config.pagination.SafePageNumberPagination", "PAGE_SIZE": 20}"""
from rest_framework.pagination import LimitOffsetPagination, PageNumberPagination


class SafePageNumberPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class SafeLimitOffsetPagination(LimitOffsetPagination):
    default_limit = 20
    max_limit = 100
