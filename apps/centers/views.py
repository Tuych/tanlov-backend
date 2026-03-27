from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.pagination import PageNumberPagination
from django.shortcuts import get_object_or_404
from rest_framework.views import APIView
from rest_framework.generics import CreateAPIView, DestroyAPIView
from rest_framework.throttling import (
    ScopedRateThrottle,
    UserRateThrottle,
    AnonRateThrottle,
)
from rest_framework.response import Response
from rest_framework import status
from drf_spectacular.utils import extend_schema
from .models import CenterProfile, CenterDocument, CenterTeacher
from .services import CenterService, CenterInviteService
from apps.courses.models import Course
from apps.courses.services import CourseService

from .serializers import (
    CenterProfileSerializer,
    CenterDocumentSerializer,
    CenterPublicProfileSerializer,
    SendInviteSerializer,
    VerifyInviteSerializer,
    TeacherSearchSerializer,
    TeacherSearchQuerySerializer,
    CenterCourseListSerializer,
    CenterTeacherSimpleSerializer,
)


class StandardResultsSetPagination(PageNumberPagination):
    page_size = 12
    page_size_query_param = "page_size"
    max_page_size = 100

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


class CenterTeacherListView(ListAPIView):
    """
    Markazga biriktirilgan faol o'qituvchilar ro'yxatini qaytaradi.
    Markazning uqituvchilar sahifasi uchun
    """

    permission_classes = [IsAuthenticated]
    serializer_class = CenterTeacherSimpleSerializer
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        return (
            CenterTeacher.objects.filter(center__user=self.request.user, is_active=True)
            .select_related("teacher__user")
            .order_by("-created_at")
        )


class CenterTeacherRemoveView(DestroyAPIView):
    """Markaz o'ziga biriktirilgan o'qituvchini ro'yxatidan olib tashlashi"""

    permission_classes = [IsAuthenticated]

    def get_object(self):
        teacher_id = self.kwargs["teacher_id"]
        return get_object_or_404(
            CenterTeacher, center__user=self.request.user, teacher_id=teacher_id
        )


class CenterProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get_throttles(self):
        """Tahrirlash va ko'rish uchun turli limitlar."""
        if self.request.method in ["PATCH", "PUT"]:
            self.throttle_scope = "profile_edit"
            return [ScopedRateThrottle()]
        return [UserRateThrottle()]

    def get_object(self):
        return (
            CenterProfile.objects.select_related("user", "region", "district")
            .prefetch_related("documents")
            .get(user=self.request.user)
        )

    @extend_schema(responses={200: CenterProfileSerializer})
    def get(self, request):
        try:
            profile = self.get_object()
            serializer = CenterProfileSerializer(profile, context={"request": request})
            return Response(serializer.data)
        except CenterProfile.DoesNotExist:
            return Response({"detail": "Markaz profili topilmadi."}, status=404)

    @extend_schema(
        request=CenterProfileSerializer, responses={200: CenterProfileSerializer}
    )
    def patch(self, request):
        try:
            profile = self.get_object()
            serializer = CenterProfileSerializer(
                profile, data=request.data, partial=True, context={"request": request}
            )

            if serializer.is_valid():
                updated_profile = CenterService.update_profile(
                    user=request.user,
                    profile=profile,
                    validated_data=serializer.validated_data,
                )
                response_serializer = CenterProfileSerializer(updated_profile)
                return Response(response_serializer.data, status=status.HTTP_200_OK)

            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except CenterProfile.DoesNotExist:
            return Response({"detail": "Profil topilmadi."}, status=404)


class CenterDocumentCreateView(CreateAPIView):
    queryset = CenterDocument.objects.all()
    serializer_class = CenterDocumentSerializer
    permission_classes = [IsAuthenticated]

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "file_upload"

    def perform_create(self, serializer):
        CenterService.add_document(self.request.user, serializer.validated_data)


class CenterDocumentDeleteView(DestroyAPIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        CenterService.delete_document(request.user, pk)
        return Response(
            {"detail": "Hujjat o'chirildi."}, status=status.HTTP_204_NO_CONTENT
        )


class TeacherSearchAPIView(ListAPIView):
    """Markazga o'qituvchi qo'shish uchun qidiruv tizimi."""

    permission_classes = [IsAuthenticated]
    serializer_class = TeacherSearchSerializer
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        query_serializer = TeacherSearchQuerySerializer(data=self.request.query_params)

        query_serializer.is_valid(raise_exception=True)

        query = query_serializer.validated_data.get("q", "").strip()

        center_profile = self.request.user.center_profile

        return CenterInviteService.search_teachers(center_profile, query)


class CenterSendInviteView(APIView):
    """Tanlangan o'qituvchiga taklif xati va OTP kod yuborish."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "invite_send"
    throttle_classes = [ScopedRateThrottle]

    @extend_schema(request=SendInviteSerializer, responses={200: None})
    def post(self, request):
        serializer = SendInviteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        CenterInviteService.send_invite(
            center_profile=request.user.center_profile,
            teacher_id=serializer.validated_data["teacher_id"],
            subject=serializer.validated_data.get("subject", ""),
        )
        return Response(
            {
                "detail": "Taklif kodi o'qituvchining email manziliga muvaffaqiyatli yuborildi."
            },
            status=status.HTTP_200_OK,
        )


class CenterVerifyInviteView(APIView):
    """O'qituvchidan olingan kodni kiritish orqali markazga biriktirish."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=VerifyInviteSerializer, responses={200: None})
    def post(self, request):
        serializer = VerifyInviteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        CenterInviteService.verify_invite(
            center_profile=request.user.center_profile,
            teacher_id=serializer.validated_data["teacher_id"],
            code=serializer.validated_data["code"],
        )
        return Response(
            {"detail": "O'qituvchi markazga muvaffaqiyatli biriktirildi."},
            status=status.HTTP_200_OK,
        )


class CenterCourseListView(ListAPIView):
    """
    Markazning o'z kurslari ro'yxatini qaytaradi.
    Mentorlar bilan birga, og'ir maydonlarsiz (Paginatsiya bilan).
    """

    serializer_class = CenterCourseListSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        queryset = Course.objects.filter(author=self.request.user)

        return (
            queryset.prefetch_related("mentors__user")
            .defer("video", "description")
            .order_by("-created_at")
        )

    @extend_schema(responses={200: CenterCourseListSerializer(many=True)})
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class CenterPublicProfileView(RetrieveAPIView):
    """
    Markazning umumiy ma'lumotlari (Public Profile).
    """

    permission_classes = [AllowAny]
    throttle_classes = [AnonRateThrottle, UserRateThrottle]
    serializer_class = CenterPublicProfileSerializer
    lookup_field = "pk"

    def get_queryset(self):
        """
        N+1 Optimization:
        1. select_related - User, Region va District jadvallarini qo'shib oladi.
        2. prefetch_related - Hujjatlarni alohida SQL so'rov bilan tortib, Python xotirasida birlashtiradi.
        """
        return CenterProfile.objects.select_related(
            "user", "region", "district"
        ).prefetch_related("documents")


class CenterPublicTeachersPagination(PageNumberPagination):
    page_size = 6
    page_size_query_param = "page_size"
    max_page_size = 100

    # YANGI QO'SHILADIGAN METOD:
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


class CenterPublicTeachersView(ListAPIView):
    """
    Markazga tegishli faol o'qituvchilar ro'yxati (Paginatsiya bilan).
    """

    permission_classes = [AllowAny]
    throttle_classes = [AnonRateThrottle, UserRateThrottle]
    serializer_class = CenterTeacherSimpleSerializer
    pagination_class = CenterPublicTeachersPagination

    def get_queryset(self):
        center_id = self.kwargs.get("pk")
        return (
            CenterTeacher.objects.filter(center_id=center_id, is_active=True)
            .select_related("teacher__user")
            .order_by("-created_at")
        )


class CenterPublicCoursesView(ListAPIView):
    """
    Markazga tegishli kurslar ro'yxati (Paginatsiya bilan).
    """

    permission_classes = [AllowAny]
    throttle_classes = [AnonRateThrottle, UserRateThrottle]
    serializer_class = CenterCourseListSerializer
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        center_id = self.kwargs.get("pk")

        return (
            Course.objects.filter(
                author__center_profile__id=center_id,
                # status=Course.Status.APPROVED  # Faqat admin tasdiqlagan kurslar chiqadi
            )
            .prefetch_related("mentors__user")
            .defer("video", "description", "tags")
            .order_by("-created_at")
        )


class CenterMyTeachersDropdownView(ListAPIView):
    """
    Markaz o'z kursiga o'qituvchilarni biriktirishi uchun
    barcha faol o'qituvchilarni bittada (paginatsiyasiz) qaytaradi.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = CenterTeacherSimpleSerializer
    pagination_class = (
        None  # SENIOR YECHIM: Shu API uchun paginatsiyani butunlay o'chiramiz
    )

    def get_queryset(self):
        # Faqat joriy markazga tegishli va faol o'qituvchilarni oladi
        # Select_related orqali N+1 muammosining oldi olinadi
        return (
            CenterTeacher.objects.filter(center__user=self.request.user, is_active=True)
            .select_related("teacher__user")
            .order_by("teacher__user__full_name")
        )


class CenterCourseDeleteView(DestroyAPIView):
    """
    Markaz o'ziga tegishli kursni o'chirishi uchun.
    """

    permission_classes = [IsAuthenticated]
    queryset = Course.objects.all()

    def perform_destroy(self, instance):
        CourseService.delete_course(self.request.user, instance)
