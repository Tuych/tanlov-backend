from rest_framework.pagination import CursorPagination


class DiscoveryCursorPagination(CursorPagination):
    page_size = 18
    ordering = "-created_at"
    cursor_query_param = "cursor"
