from rest_framework import serializers
from django.core.validators import MaxLengthValidator
from apps.common.validators import validate_no_html
from .models import Complaint
from django.contrib.auth import get_user_model

User = get_user_model()


class ComplaintSerializer(serializers.ModelSerializer):
    """Shikoyat yaratish va o'qish uchun yagona serializer"""

    text = serializers.CharField(
        required=True,
        validators=[
            validate_no_html,
            MaxLengthValidator(
                2000,
                message="Backend tekshiruvi: Shikoyat matni 2000 ta belgidan oshmasligi kerak.",
            ),
        ],
        error_messages={
            "blank": "Backend tekshiruvi: Shikoyat matni bo'sh bo'lishi mumkin emas."
        },
    )

    contact_info = serializers.CharField(
        required=False,
        allow_blank=True,
        validators=[
            validate_no_html,
            MaxLengthValidator(
                255,
                message="Backend tekshiruvi: Aloqa ma'lumoti 255 ta belgidan oshmasligi kerak.",
            ),
        ],
    )

    status_display = serializers.CharField(source="get_status_display", read_only=True)
    reported_course_name = serializers.CharField(
        source="reported_course.title", read_only=True
    )
    reported_user_name = serializers.CharField(
        source="reported_user.full_name", read_only=True
    )

    reported_course_slug = serializers.CharField(
        source="reported_course.slug", read_only=True
    )
    reported_user_role = serializers.CharField(
        source="reported_user.role", read_only=True
    )
    reported_profile_id = serializers.SerializerMethodField()

    class Meta:
        model = Complaint
        fields = [
            "id",
            "reported_course",
            "reported_user",
            "text",
            "contact_info",
            "status",
            "status_display",
            "admin_text",
            "created_at",
            "reported_course_name",
            "reported_user_name",
            "reported_course_slug",
            "reported_user_role",
            "reported_profile_id",
        ]
        read_only_fields = ["id", "status", "admin_text", "created_at"]

    def get_reported_profile_id(self, obj):
        user = obj.reported_user
        if not user:
            return None

        if user.role == User.Role.TEACHER and hasattr(user, "teacher_profile"):
            return user.teacher_profile.id
        if user.role == User.Role.CENTER and hasattr(user, "center_profile"):
            return user.center_profile.id
        if user.role == User.Role.STUDENT and hasattr(user, "student_profile"):
            return user.student_profile.id
        return None
