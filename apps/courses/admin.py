from django.contrib import admin
from django.utils import timezone
from django.utils.html import format_html
from django.conf import settings
from .models import Course

FRONTEND_URL = getattr(settings, "FRONTEND_URL", "http://127.0.0.1:3000")


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "get_course_title_link",
        "get_author_link",
        "status",
        "created_at",
    )

    list_filter = ("status", "listing_type", "created_at", "location_type")
    search_fields = ("title", "slug", "author__full_name", "author__email")

    list_select_related = (
        "author",
        "author__teacher_profile",
        "author__center_profile",
    )

    raw_id_fields = ("author", "approved_by")

    show_full_result_count = False
    list_per_page = 50

    @admin.display(description="Kurs Nomi", ordering="title")
    def get_course_title_link(self, obj):
        """Kurs nomiga bosilganda frontenddagi Course Detail sahifasiga olib boradi"""
        if not obj.slug:
            return obj.title

        url = f"{FRONTEND_URL}/courses/{obj.slug}"
        return format_html(
            '<a href="{}" target="_blank" style="font-weight: bold; color: #007bff;">{}</a>',
            url,
            obj.title,
        )

    @admin.display(description="Muallif (F.I.SH)", ordering="author__full_name")
    def get_author_link(self, obj):
        """Muallif ismiga bosilganda uning public profiliga olib boradi"""
        if not obj.author_id:
            return "-"

        profile_path = self._get_profile_path(obj.author)

        if profile_path:
            url = f"{FRONTEND_URL}{profile_path}"
            return format_html(
                '<a href="{}" target="_blank" style="color: #28a745; font-weight: bold;">{}</a>',
                url,
                obj.author.full_name,
            )

        return obj.author.full_name

    def _get_profile_path(self, user):
        """
        Userning roliga qarab to'g'ri profil ID sini topadi.
        list_select_related yozilgani uchun hasattr() bazaga SO'ROV YUBORMAYDI.
        """
        if not user:
            return None

        if user.role == "TEACHER" and hasattr(user, "teacher_profile"):
            return f"/teacher/{user.teacher_profile.id}"

        elif user.role == "CENTER" and hasattr(user, "center_profile"):
            return f"/center/{user.center_profile.id}"

        return None

    change_list_template = "admin/courses/course_change_list.html"

    def changelist_view(self, request, extra_context=None):
        """
        Sahifa yuklanganda umumiy va bugungi kurslar sonini hisoblab, HTML ga yuboradi.
        """
        start_of_today = timezone.now().replace(
            hour=0, minute=0, second=0, microsecond=0
        )

        total_courses = Course.objects.count()

        today_courses = Course.objects.filter(created_at__gte=start_of_today).count()

        extra_context = extra_context or {}
        extra_context["total_courses"] = total_courses
        extra_context["today_courses"] = today_courses

        return super().changelist_view(request, extra_context=extra_context)
