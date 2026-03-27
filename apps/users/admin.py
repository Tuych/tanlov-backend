from django.contrib import admin
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.utils.html import format_html
from django.urls import reverse

User = get_user_model()


@admin.register(User)
class CustomUserAdmin(admin.ModelAdmin):
    # Siz so'ragan ustunlar
    list_display = ("id", "get_full_name_link", "email", "phone", "role")

    # Faqat ID ustuniga bosilganda User'ning to'liq ma'lumotlari ochiladi
    list_display_links = ("id",)

    list_filter = ("role",)

    # F.I.SH va Email bo'yicha qidiruv
    search_fields = ("full_name", "email")

    # N+1 MUAMMOSINING YECHIMI:
    # Barcha profillarni bitta SQL so'rovda JOIN qilib xotiraga tortib olamiz.
    # Bu ro'yxatni ko'rsatishda serverga mutlaqo yuklama tushirmaydi.
    list_select_related = ("student_profile", "teacher_profile", "center_profile")

    list_per_page = 50

    @admin.display(description="F.I.SH", ordering="full_name")
    def get_full_name_link(self, obj):
        """
        Ism ustiga bosilganda uning roliga mos keluvchi
        Profile admin sahifasiga yo'naltiruvchi maxsus link yasaymiz.
        """
        url = None

        # hasattr() bu yerda N+1 chaqirmaydi, chunki tepadagi list_select_related
        # ularni allaqachon bitta so'rovda tortib kelgan.
        if obj.role == User.Role.STUDENT and hasattr(obj, "student_profile"):
            url = reverse(
                "admin:students_studentprofile_change", args=[obj.student_profile.id]
            )

        elif obj.role == User.Role.TEACHER and hasattr(obj, "teacher_profile"):
            url = reverse(
                "admin:teachers_teacherprofile_change", args=[obj.teacher_profile.id]
            )

        elif obj.role == User.Role.CENTER and hasattr(obj, "center_profile"):
            url = reverse(
                "admin:centers_centerprofile_change", args=[obj.center_profile.id]
            )

        if url:
            # HTML yordamida chiroyli link yasab qaytaramiz
            return format_html(
                '<a href="{}" style="font-weight: bold; color: #007bff;">{}</a>',
                url,
                obj.full_name,
            )

        # Agar profili topilmasa (yoki oddiy Admin bo'lsa), shunchaki ismini o'zini qaytaradi
        return obj.full_name

    # HTML shablon manzilini ko'rsatamiz
    change_list_template = "admin/users/user_change_list.html"

    def changelist_view(self, request, extra_context=None):
        """Sahifa yuklanganda umumiy va bugungi userlar sonini hisoblab yuboramiz"""
        start_of_today = timezone.now().replace(
            hour=0, minute=0, second=0, microsecond=0
        )

        # Database darajasida sanash (Tezkor va yuklamasiz)
        total_users = User.objects.count()
        today_users = User.objects.filter(created_at__gte=start_of_today).count()

        extra_context = extra_context or {}
        extra_context["total_users"] = total_users
        extra_context["today_users"] = today_users

        return super().changelist_view(request, extra_context=extra_context)
