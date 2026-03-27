from django.contrib import admin
from django.utils import timezone
from django.utils.html import format_html
from django.conf import settings
from .models import Complaint

FRONTEND_URL = getattr(settings, "FRONTEND_URL", "http://127.0.0.1:3000")


@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "get_sender_link",
        "get_target_link",
        "status",
        "created_at",
        "get_short_text",
        "contact_info",
        "get_admin_text",
    )

    list_filter = ("status", "created_at")
    search_fields = ("sender__full_name", "sender__email", "text", "contact_info")
    readonly_fields = (
        "sender",
        "reported_user",
        "reported_course",
        "text",
        "contact_info",
        "created_at",
    )

    raw_id_fields = ("sender", "reported_user", "reported_course")

    list_select_related = (
        "sender",
        "reported_user",
        "reported_course",
        "sender__student_profile",
        "sender__teacher_profile",
        "sender__center_profile",
        "reported_user__student_profile",
        "reported_user__teacher_profile",
        "reported_user__center_profile",
    )

    change_list_template = "admin/complaints/complaint_change_list.html"

    def changelist_view(self, request, extra_context=None):
        start_of_today = timezone.now().replace(
            hour=0, minute=0, second=0, microsecond=0
        )

        total_complaints = Complaint.objects.count()

        today_complaints = Complaint.objects.filter(
            created_at__gte=start_of_today
        ).count()

        extra_context = extra_context or {}
        extra_context["total_complaints"] = total_complaints
        extra_context["today_complaints"] = today_complaints

        return super().changelist_view(request, extra_context=extra_context)

    @admin.display(description="Shikoyat yuboruvchi", ordering="sender__full_name")
    def get_sender_link(self, obj):
        if not obj.sender_id:
            return "-"

        profile_path = self._get_profile_path(obj.sender)
        if profile_path:
            url = f"{FRONTEND_URL}{profile_path}"
            return format_html(
                '<a href="{}" target="_blank"><b>{}</b></a>', url, obj.sender.full_name
            )
        return obj.sender.full_name

    @admin.display(description="Shikoyat obyekti")
    def get_target_link(self, obj):
        if obj.reported_course_id:
            url = f"{FRONTEND_URL}/courses/{obj.reported_course.slug}"
            return format_html(
                '<a href="{}" target="_blank" style="color: red;">Kurs: {}</a>',
                url,
                obj.reported_course.title,
            )

        elif obj.reported_user_id:
            profile_path = self._get_profile_path(obj.reported_user)
            if profile_path:
                url = f"{FRONTEND_URL}{profile_path}"
                return format_html(
                    '<a href="{}" target="_blank" style="color: red;">User: {}</a>',
                    url,
                    obj.reported_user.full_name,
                )
            return f"User: {obj.reported_user.full_name}"

        return "-"

    @admin.display(description="Shikoyat matni")
    def get_short_text(self, obj):
        return obj.text[:50] + "..." if len(obj.text) > 50 else obj.text

    @admin.display(description="Admin javobi")
    def get_admin_text(self, obj):
        if obj.admin_text:
            return (
                obj.admin_text[:50] + "..."
                if len(obj.admin_text) > 50
                else obj.admin_text
            )
        return "-"

    def _get_profile_path(self, user):
        """Userning roliga qarab to'g'ri profil ID sini topish"""
        if not user:
            return None

        if user.role == "STUDENT" and hasattr(user, "student_profile"):
            return f"/student/{user.student_profile.id}"
        elif user.role == "TEACHER" and hasattr(user, "teacher_profile"):
            return f"/teacher/{user.teacher_profile.id}"
        elif user.role == "CENTER" and hasattr(user, "center_profile"):
            return f"/center/{user.center_profile.id}"
        return None

    def has_delete_permission(self, request, obj=None):
        if obj and obj.status == "pending":
            return False
        return super().has_delete_permission(request, obj)

    fieldsets = (
        ("Shikoyat tafsilotlari", {"fields": ("sender", "contact_info", "created_at")}),
        ("Shikoyat obyekti", {"fields": ("reported_user", "reported_course", "text")}),
        (
            "Admin javobi (Majburiy qism)",
            {
                "fields": ("status", "admin_text"),
                "description": "Diqqat: Statusni o'zgartirganda izoh (admin_text) yozishni unutmang. Bu matn shikoyatchiga ko'rinadi.",
            },
        ),
    )
