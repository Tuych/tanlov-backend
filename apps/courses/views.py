import os
import uuid

from django.db.models import Prefetch
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from drf_spectacular.utils import extend_schema
from apps.common.utils import get_r2_client
from .permissions import IsCourseCreator, IsCourseOwner
from django.shortcuts import get_object_or_404
from apps.courses.models import Course
from rest_framework.permissions import AllowAny
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.generics import ListCreateAPIView, DestroyAPIView, RetrieveAPIView
from rest_framework.pagination import PageNumberPagination
from .services import (
    CourseFavoriteService,
    CourseReviewService,
    CourseLikeService,
    CourseDetailService,
    CourseService,
)
from .models import CourseReview
from .serializers import (
    CourseCreateSerializer,
    CourseUpdateSerializer,
    CourseReviewListSerializer,
    CourseReviewCreateSerializer,
    CourseDetailSerializer,
)


class GenerateVideoUploadURLView(APIView):
    """
    Frontend -> R2 ga to'g'ridan-to'g'ri video yuklash uchun maxsus URL generatsiya qiladi.
    Django bu videoni umuman ko'rmaydi (RAM tejaladi).
    """

    permission_classes = [IsAuthenticated, IsCourseCreator]

    def post(self, request):
        file_name = request.data.get("file_name")
        file_type = request.data.get("file_type")

        allowed_mimes = ["video/mp4", "video/quicktime", "video/x-msvideo"]
        if file_type not in allowed_mimes:
            return Response(
                {"detail": "Faqat video fayllar (MP4, MOV, AVI) yuklash mumkin"},
                status=400,
            )

        ext = file_name.split(".")[-1]
        unique_filename = f"courses/videos/{uuid.uuid4()}.{ext}"

        try:
            client = get_r2_client()

            presigned_url = client.generate_presigned_url(
                "put_object",
                Params={
                    "Bucket": os.getenv("R2_BUCKET_NAME"),
                    "Key": unique_filename,
                    "ContentType": file_type,
                },
                ExpiresIn=3600,
            )

            # Public URL (Frontendga saqlash uchun kerak)
            public_url = f"{os.getenv('R2_PUBLIC_DOMAIN')}/{unique_filename}"

            return Response(
                {
                    "upload_url": presigned_url,
                    "file_key": unique_filename,
                    "public_url": public_url,
                }
            )

        except Exception as e:
            return Response({"detail": str(e)}, status=500)


class CourseCreateView(APIView):
    """
    Yangi kurs e'lon qilish.
    Faqat Teacher va Center rollari uchun.
    """

    permission_classes = [IsCourseCreator]

    throttle_scope = "course_creation"

    @extend_schema(request=CourseCreateSerializer, responses={201: None})
    def post(self, request):

        serializer = CourseCreateSerializer(
            data=request.data, context={"request": request}
        )

        if serializer.is_valid():
            try:
                course = CourseService.create_course(
                    user=request.user, validated_data=serializer.validated_data
                )
                return Response(
                    {
                        "detail": "Kurs muvaffaqiyatli yaratildi",
                        "course_id": course.id,
                        "slug": course.slug,
                    },
                    status=status.HTTP_201_CREATED,
                )
            except ValidationError as e:
                raise e

            except Exception as e:
                return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class CourseUpdateView(APIView):
    """
    Kursni tahrirlash (GET va PATCH).
    Faqat kurs egasi kira oladi.
    """

    permission_classes = [IsAuthenticated, IsCourseOwner]

    throttle_scope = "course_update"

    def get_object(self, slug):
        course = get_object_or_404(
            Course.objects.prefetch_related("tags", "regions", "districts", "mentors"),
            slug=slug,
        )
        self.check_object_permissions(self.request, course)
        return course

    @extend_schema(responses={200: CourseUpdateSerializer})
    def get(self, request, slug):
        """Tahrirlash sahifasi uchun eski ma'lumotlarni olish"""
        course = self.get_object(slug)
        serializer = CourseUpdateSerializer(course)
        return Response(serializer.data)

    @extend_schema(request=CourseUpdateSerializer, responses={200: None})
    def patch(self, request, slug):
        """O'zgarishlarni saqlash"""
        course = self.get_object(slug)

        serializer = CourseUpdateSerializer(
            course, data=request.data, partial=True, context={"request": request}
        )

        if serializer.is_valid():
            try:
                updated_course = CourseService.update_course(
                    course=course, validated_data=serializer.validated_data
                )
                return Response(
                    {
                        "detail": "Kurs muvaffaqiyatli yangilandi",
                        "slug": updated_course.slug,
                    },
                    status=status.HTTP_200_OK,
                )

            except ValidationError as e:
                raise e

            except Exception as e:
                return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class CourseDetailView(RetrieveAPIView):
    """
    Kursning batafsil ma'lumotlarini qaytaruvchi public API.

    DIQQAT: bu GET ko'rishlar sonini oshirmaydi — GET so'rovlar yon ta'sirsiz
    (safe) bo'lishi shart, chunki bu endpointga brauzerdan tashqari Next.js
    generateMetadata (SEO), <Link> prefetch va qidiruv botlari ham murojaat
    qiladi. Ko'rishni hisoblash CourseViewTrackView (POST) orqali bajariladi.
    """

    permission_classes = [AllowAny]
    serializer_class = CourseDetailSerializer
    lookup_field = "slug"

    @extend_schema(responses={200: CourseDetailSerializer})
    def retrieve(self, request, *args, **kwargs):
        slug = self.kwargs.get(self.lookup_field)

        instance = CourseDetailService.get_course_detail(slug)

        serializer = self.get_serializer(instance)
        return Response(serializer.data)


class CourseViewTrackView(APIView):
    """
    Kurs ko'rilganini qayd etish (view_count +1).
    Faqat brauzerdagi real foydalanuvchi frontend orqali POST yuboradi —
    botlar va prefetch'lar bu endpointga tegmaydi.
    """

    permission_classes = [AllowAny]

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "course_view"

    @extend_schema(responses={200: dict})
    def post(self, request, pk):
        counted = False
        if Course.objects.filter(id=pk).exists():
            counted = CourseDetailService.increment_view_count(pk, request)
        # Frontend "counted" ga qarab ekrandagi sonni yangilaydi:
        # spam-himoya bloklagan bo'lsa (1 soat ichida takror tashrif) son oshmaydi
        return Response({"counted": counted}, status=status.HTTP_200_OK)


class CourseLikeToggleView(APIView):
    """
    Kursga Like bosish yoki Like ni olib tashlash (Toggle).
    """

    permission_classes = [IsAuthenticated]

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "course_like"

    @extend_schema(responses={200: dict})
    def post(self, request, pk):
        result = CourseLikeService.toggle_like(user=request.user, course_id=pk)
        return Response(result, status=200)


class ReviewPagination(PageNumberPagination):
    page_size = 3
    page_size_query_param = "page_size"
    max_page_size = 50


class CourseReviewListCreateView(ListCreateAPIView):
    """
    Kursga tegishli izohlarni olish (Paginatsiya bilan) va yangi izoh qoldirish.
    """

    pagination_class = ReviewPagination

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated()]
        return [AllowAny()]

    def get_throttles(self):
        if self.request.method == "POST":
            self.throttle_scope = "course_review"
            return [ScopedRateThrottle()]
        return []

    def get_serializer_class(self):
        if self.request.method == "POST":
            return CourseReviewCreateSerializer
        return CourseReviewListSerializer

    def get_queryset(self):
        course_id = self.kwargs.get("course_id")

        # Subcommentlar uchun maxsus Prefetch tayyorlaymiz
        active_replies_prefetch = Prefetch(
            "replies",  # related_name nomi
            queryset=CourseReview.objects.filter(is_active=True)
            .select_related(
                "user",
                "user__student_profile",
                "user__teacher_profile",
                "user__center_profile",
            )
            .order_by("created_at"),
            to_attr="prefetched_active_replies",  # Xotiraga alohida nom bilan saqlash
        )

        return (
            CourseReview.objects.filter(
                course_id=course_id, parent__isnull=True, is_active=True
            )
            .select_related(
                "user",
                "user__student_profile",
                "user__teacher_profile",
                "user__center_profile",
            )
            .prefetch_related(
                active_replies_prefetch  # Subcommentlarni shu yerda JOIN qilamiz
            )
            .order_by("-created_at")
        )

    @extend_schema(
        request=CourseReviewCreateSerializer,
        responses={201: CourseReviewListSerializer},
    )
    def post(self, request, *args, **kwargs):
        course_id = self.kwargs.get("course_id")
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        review = CourseReviewService.create_review(
            user=request.user,
            course_id=course_id,
            validated_data=serializer.validated_data,
        )

        response_serializer = CourseReviewListSerializer(
            review, context={"request": request}
        )
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class CourseReviewDeleteView(DestroyAPIView):
    """Izohni o'chirish"""

    permission_classes = [IsAuthenticated]

    def delete(self, request, *args, **kwargs):
        review_id = self.kwargs.get("pk")
        CourseReviewService.delete_review(request.user, review_id)
        return Response(
            {"detail": "Izoh o'chirildi."}, status=status.HTTP_204_NO_CONTENT
        )


class CourseFavoriteToggleView(APIView):
    """
    Kursni saqlanganlarga qo'shish yoki olib tashlash (Toggle).
    """

    permission_classes = [IsAuthenticated]

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "course_favorite"

    @extend_schema(responses={200: dict})
    def post(self, request, pk):
        result = CourseFavoriteService.toggle_favorite(user=request.user, course_id=pk)
        return Response(result, status=status.HTTP_200_OK)
