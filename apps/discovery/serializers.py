from rest_framework import serializers
from apps.courses.models import Course
from apps.common.models import Region, District
from apps.teachers.models import TeacherProfile
from django.contrib.auth import get_user_model

User = get_user_model()


class DiscoveryMentorSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="user.full_name", read_only=True)

    class Meta:
        model = TeacherProfile
        fields = ["id", "full_name", "avatar", "title"]


class DiscoveryCourseSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.full_name", read_only=True)
    author_role = serializers.CharField(source="author.role", read_only=True)
    author_id = serializers.SerializerMethodField()
    regions = serializers.StringRelatedField(many=True, read_only=True)
    contacts_display = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Course
        fields = [
            "id",
            "slug",
            "title",
            "price",
            "language",
            "image",
            "video",
            "location_type",
            "view_count",
            "like_count",
            "comment_count",
            "author_name",
            "author_role",
            "author_id",
            "regions",
            "contacts_display",
            "created_at",
        ]

    def get_contacts_display(self, obj):
        """
        Kontaktlarni {type: value} formatida qaytaradi.
        `contacts` — bu Course qatorida allaqachon yuklangan JSONField,
        shuning uchun bu yerda qo'shimcha so'rov (N+1) yuzaga kelmaydi.
        """
        contacts_dict = {}
        for contact in obj.contacts or []:
            contacts_dict[contact["type"]] = contact["value"]
        return contacts_dict

    def get_author_id(self, obj):
        """
        User ID emas, balki aniq Markaz yoki O'qituvchining Profil ID sini qaytaradi.
        Chunki frontenddagi /center/[id] yo'li Profil ID sini kutadi.
        """
        user = obj.author
        if user.role == User.Role.CENTER and hasattr(user, "center_profile"):
            return user.center_profile.id
        elif user.role == User.Role.TEACHER and hasattr(user, "teacher_profile"):
            return user.teacher_profile.id

        return user.id
