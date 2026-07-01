from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import extend_schema
from rest_framework.throttling import (
    ScopedRateThrottle,
    UserRateThrottle,
    AnonRateThrottle,
)
from .serializers import StudentProfileSerializer
from .services import StudentService
from .models import StudentProfile
from rest_framework.generics import RetrieveAPIView
from rest_framework.permissions import AllowAny
from .serializers import StudentPublicProfileSerializer
from rest_framework.generics import ListAPIView
from rest_framework.pagination import PageNumberPagination
from apps.courses.models import Course
from .serializers import StudentFavoriteCourseSerializer


class StudentProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get_throttles(self):
        """Tahrirlash va ko'rish uchun turli tezlik limitlari (Rate Limiting)"""
        if self.request.method in ["PATCH", "PUT"]:
            self.throttle_scope = "profile_edit"
            return [ScopedRateThrottle()]
        return [UserRateThrottle()]

    def get_object(self):
        return StudentProfile.objects.select_related("user").get(user=self.request.user)

    @extend_schema(responses={200: StudentProfileSerializer})
    def get(self, request):
        try:
            profile = self.get_object()
            serializer = StudentProfileSerializer(profile, context={"request": request})
            return Response(serializer.data)
        except StudentProfile.DoesNotExist:
            return Response({"detail": "Student profili topilmadi"}, status=404)

    @extend_schema(
        request=StudentProfileSerializer, responses={200: StudentProfileSerializer}
    )
    def patch(self, request):
        try:
            profile = self.get_object()
            serializer = StudentProfileSerializer(
                profile, data=request.data, partial=True, context={"request": request}
            )

            if serializer.is_valid():
                updated_profile = StudentService.update_profile(
                    user=request.user,
                    profile=profile,
                    validated_data=serializer.validated_data,
                )
                response_serializer = StudentProfileSerializer(
                    updated_profile, context={"request": request}
                )
                return Response(response_serializer.data, status=status.HTTP_200_OK)

            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except StudentProfile.DoesNotExist:
            return Response({"detail": "Student profili topilmadi"}, status=404)


class StudentPublicProfileView(RetrieveAPIView):
    """
    Talabaning ommaviy profili.
    ID orqali qidiriladi.
    Ruxsat: Hamma kira oladi (AllowAny).
    """

    serializer_class = StudentPublicProfileSerializer
    permission_classes = [AllowAny]
    throttle_classes = [AnonRateThrottle, UserRateThrottle]
    lookup_field = "pk"  # URL da ID orqali topamiz

    def get_queryset(self):
        return StudentProfile.objects.select_related("user").all()

    @extend_schema(responses={200: StudentPublicProfileSerializer})
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class FavoriteCoursePagination(PageNumberPagination):
    page_size = 12
    page_size_query_param = "page_size"
    max_page_size = 50


class StudentFavoriteCourseListView(ListAPIView):
    """
    Talabaning saqlangan kurslari ro'yxatini qaytaradi.
    Paginatsiya bilan, faqat yengil maydonlar olinadi.
    """

    throttle_classes = [UserRateThrottle]

    permission_classes = [IsAuthenticated]
    serializer_class = StudentFavoriteCourseSerializer
    pagination_class = FavoriteCoursePagination

    def get_queryset(self):
        #  .defer() orqali RAM va Networkni tejaymiz (keraksiz ustunlarni o'qimaymiz) [cite: 946]
        return (
            Course.objects.filter(favorited_by__user=self.request.user)
            .defer("description", "video", "tags", "address")
            .order_by("-favorited_by__created_at")
        )

    @extend_schema(responses={200: StudentFavoriteCourseSerializer(many=True)})
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)
