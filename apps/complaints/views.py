from rest_framework.generics import CreateAPIView, ListAPIView, DestroyAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.pagination import PageNumberPagination
from drf_spectacular.utils import extend_schema
from .models import Complaint
from .serializers import ComplaintSerializer
from .services import ComplaintService


class ComplaintPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 50


class ComplaintCreateView(CreateAPIView):
    """Faqat yangi shikoyat yuborish uchun endpoint"""

    permission_classes = [IsAuthenticated]
    serializer_class = ComplaintSerializer

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "complaint_submit"

    @extend_schema(request=ComplaintSerializer, responses={201: ComplaintSerializer})
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        complaint = ComplaintService.create_complaint(
            user=request.user, validated_data=serializer.validated_data
        )

        response_serializer = self.get_serializer(complaint)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class MyComplaintListView(ListAPIView):
    """Foydalanuvchining o'zi yuborgan shikoyatlar ro'yxati"""

    permission_classes = [IsAuthenticated]
    serializer_class = ComplaintSerializer
    pagination_class = ComplaintPagination

    def get_queryset(self):
        return (
            Complaint.objects.filter(sender=self.request.user)
            .select_related(
                "reported_course",
                "reported_user",
                "reported_user__teacher_profile",
                "reported_user__center_profile",
                "reported_user__student_profile",
            )
            .order_by("-created_at")
        )


class ComplaintDeleteView(DestroyAPIView):
    """Shikoyatni o'chirish tugmasi uchun"""

    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        ComplaintService.delete_complaint(request.user, pk)
        return Response(
            {"detail": "Shikoyat muvaffaqiyatli o'chirildi."},
            status=status.HTTP_204_NO_CONTENT,
        )
