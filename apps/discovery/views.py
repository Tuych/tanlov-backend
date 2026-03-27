from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny
from drf_spectacular.utils import extend_schema

from .serializers import DiscoveryCourseSerializer
from .services import DiscoveryService
from .pagination import DiscoveryCursorPagination


class CourseDiscoveryListView(ListAPIView):
    """
    Platformadagi barcha kurslarni ko'rsatuvchi asosiy sahifa (Feed).
    Cheksiz skroll (Cursor Pagination) bilan ishlaydi.
    """

    permission_classes = [AllowAny]
    serializer_class = DiscoveryCourseSerializer
    pagination_class = DiscoveryCursorPagination

    def get_queryset(self):
        return DiscoveryService.get_discoverable_courses()
