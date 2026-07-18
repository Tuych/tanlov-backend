from django.db.models import Q
from rest_framework.views import APIView
from rest_framework.generics import (
    ListAPIView,
    CreateAPIView,
    DestroyAPIView,
    RetrieveAPIView,
)
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.pagination import PageNumberPagination
from rest_framework.throttling import ScopedRateThrottle, UserRateThrottle
from drf_spectacular.utils import extend_schema
from .models import TeacherProfile, TeacherDocument
from .serializers import TeacherProfileSerializer, TeacherDocumentSerializer
from .serializers import TeacherPublicProfileSerializer, TeacherPublicCourseSerializer
from .services import TeacherService
from apps.courses.models import Course
from apps.courses.services import CourseService
from .serializers import TeacherCourseListSerializer
from rest_framework.permissions import AllowAny


class TeacherProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get_throttles(self):
        """
        GET (Ko'rish) uchun oddiy limit (UserRateThrottle - 100/min).
        PATCH (Tahrirlash) uchun qattiq limit (ScopedRateThrottle - 5/min).
        """
        if self.request.method in ["PATCH", "PUT"]:
            self.throttle_scope = "profile_edit"
            return [ScopedRateThrottle()]

        return [UserRateThrottle()]

    def get_object(self):
        return (
            TeacherProfile.objects.select_related("user", "region", "district")
            .prefetch_related("documents")
            .get(user=self.request.user)
        )

    @extend_schema(responses={200: TeacherProfileSerializer})
    def get(self, request):
        """Profilim sahifasi uchun ma'lumotlar"""
        try:
            profile = self.get_object()
            serializer = TeacherProfileSerializer(profile, context={"request": request})
            return Response(serializer.data)
        except TeacherProfile.DoesNotExist:
            return Response({"detail": "O'qituvchi profili topilmadi"}, status=404)

    @extend_schema(
        request=TeacherProfileSerializer, responses={200: TeacherProfileSerializer}
    )
    def patch(self, request):
        """Ma'lumotlarni tahrirlash"""
        try:
            profile = self.get_object()
            serializer = TeacherProfileSerializer(
                profile, data=request.data, partial=True, context={"request": request}
            )

            if serializer.is_valid():
                updated_profile = TeacherService.update_profile(
                    user=request.user,
                    profile=profile,
                    validated_data=serializer.validated_data,
                )
                response_serializer = TeacherProfileSerializer(updated_profile)
                return Response(response_serializer.data, status=status.HTTP_200_OK)

            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except TeacherProfile.DoesNotExist:
            return Response({"detail": "Profil topilmadi"}, status=404)


class TeacherDocumentCreateView(CreateAPIView):
    """Hujjat qo'shish modali uchun"""

    queryset = TeacherDocument.objects.all()
    serializer_class = TeacherDocumentSerializer
    permission_classes = [IsAuthenticated]

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "file_upload"

    def perform_create(self, serializer):
        TeacherService.add_document(self.request.user, serializer.validated_data)


class TeacherDocumentDeleteView(DestroyAPIView):
    """Hujjatni o'chirish tugmasi uchun"""

    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        TeacherService.delete_document(request.user, pk)
        return Response(
            {"detail": "Hujjat o'chirildi"}, status=status.HTTP_204_NO_CONTENT
        )


class StandardResultsSetPagination(PageNumberPagination):
    page_size = 12

    page_size_query_param = "page_size"
    max_page_size = 50

    # Frontend o'zi hisoblab o'tirmasligi uchun total_pages qo'shamiz
    def get_paginated_response(self, data):
        return Response(
            {
                "count": self.page.paginator.count,
                "next": self.get_next_link(),
                "previous": self.get_previous_link(),
                "total_pages": self.page.paginator.num_pages,
                "results": data,
            }
        )


class TeacherCourseListView(ListAPIView):
    """
    O'qituvchining o'z kurslari ro'yxati.
    Pagination: Bor (default 9 ta element).
    """

    serializer_class = TeacherCourseListSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        user = self.request.user

        return Course.objects.filter(author=user).order_by("-created_at")

    @extend_schema(responses={200: TeacherCourseListSerializer(many=True)})
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class TeacherCourseDeleteView(DestroyAPIView):
    """
    Kursni o'chirish (ID bo'yicha).
    Faqat kurs egasi o'chira oladi.
    """

    permission_classes = [IsAuthenticated]
    queryset = Course.objects.all()

    def perform_destroy(self, instance):
        CourseService.delete_course(self.request.user, instance)


class TeacherPublicProfileView(RetrieveAPIView):
    """
    O'qituvchining ommaviy profili.
    ID orqali ma'lumot, kontaktlar va hujjatlarni qaytaradi.
    """

    permission_classes = [AllowAny]
    serializer_class = TeacherPublicProfileSerializer
    lookup_field = "pk"

    def get_queryset(self):
        """
        N+1 Optimization:
        1. select_related('user') -> User jadvalini qo'shib oladi (Ism, Telefon uchun).
        2. prefetch_related('documents') -> Hujjatlarni alohida so'rov bilan olib keshlaydi.
        """
        return TeacherProfile.objects.select_related(
            "user", "region", "district"
        ).prefetch_related("documents")


class TeacherPublicCoursesView(ListAPIView):
    """
    O'qituvchiga tegishli kurslar ro'yxati.
    """

    permission_classes = [AllowAny]
    serializer_class = TeacherPublicCourseSerializer
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        teacher_id = self.kwargs["pk"]

        return (
            Course.objects.filter(
                Q(mentors__id=teacher_id) | Q(author__teacher_profile__id=teacher_id)
            )
            .filter(
                # status=Course.Status.APPROVED  <--- VAQTINCHALIK O'CHIRDIK
            )
            .defer("video", "description")
            .distinct()
            .order_by("-id")
        )

    @extend_schema(summary="O'qituvchining kurslari (Paginatsiya bilan)")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)
