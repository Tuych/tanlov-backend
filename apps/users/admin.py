from django import forms
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import AdminUserCreationForm, ReadOnlyPasswordHashField
from django.utils import timezone
from django.utils.html import format_html
from django.urls import reverse

User = get_user_model()


# ---------------------------------------------------------------------------
#  Email asosidagi custom user uchun admin formalari
#  (Django'ning standart formalari 'username'ga tayangani uchun moslashtiramiz)
# ---------------------------------------------------------------------------


class TanlovUserCreationForm(AdminUserCreationForm):
    """Yangi user qo'shishda parolni TO'G'RI hash qiladi (ochiq matnda saqlamaydi)."""

    class Meta:
        model = User
        fields = ("email", "full_name")


class TanlovUserChangeForm(forms.ModelForm):
    """
    User'ni tahrirlash formasi. Parol maydoni faqat hash ko'rinishida bo'ladi,
    uni bu forma orqali o'zgartirib bo'lmaydi (buzilishning oldini oladi).
    """

    password = ReadOnlyPasswordHashField(
        label="Parol",
        help_text=(
            "Parollar ochiq saqlanmaydi, shuning uchun bu yerda ko'rsatilmaydi. "
            "Parolni almashtirish faqat superuser'ga ruxsat etilgan."
        ),
    )

    class Meta:
        model = User
        fields = "__all__"

    def clean_password(self):
        # Foydalanuvchi formada nima yozsa ham, dastlabki (hash) qiymatni qaytaramiz.
        return self.initial.get("password")


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    add_form = TanlovUserCreationForm
    form = TanlovUserChangeForm
    model = User

    # --- Ro'yxat ko'rinishi (siz so'ragan ustunlar) ---
    list_display = ("id", "get_full_name_link", "email", "phone", "role", "is_live_status")
    list_display_links = ("id",)
    list_filter = ("is_live", "role", "is_staff", "is_superuser", "is_active")
    search_fields = ("full_name", "email")
    ordering = ("-created_at",)

    # N+1 muammosini oldini olish uchun profillarni bitta so'rovda tortamiz.
    list_select_related = ("student_profile", "teacher_profile", "center_profile")
    list_per_page = 50

    filter_horizontal = ("groups", "user_permissions")
    readonly_fields = ("last_login", "date_joined", "created_at", "updated_at")

    # --- Tahrirlash formasi (superuser HAMMASINI ko'radi) ---
    fieldsets = (
        ("Kirish ma'lumotlari", {"fields": ("email", "password")}),
        (
            "Shaxsiy ma'lumotlar",
            {"fields": ("full_name", "phone", "role", "is_verified", "is_live")},
        ),
        (
            "Ruxsatlar (Permissions)",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        (
            "Muhim sanalar",
            {"fields": ("last_login", "date_joined", "created_at", "updated_at")},
        ),
    )

    # --- Yangi user qo'shish formasi ---
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "full_name", "password1", "password2"),
            },
        ),
    )

    # ================================================================
    #  Ko'rinish yordamchi metodlari
    # ================================================================

    @admin.display(description="Status", ordering="is_live")
    def is_live_status(self, obj):
        """Ro'yxat sahifasida rangli status matni (galochka emas)."""
        if obj.is_live:
            text, bg, color = "Jonli", "#e6f4ea", "#137333"
        else:
            text, bg, color = "Biz qo'shgan", "#fce8e6", "#c5221f"
        return format_html(
            '<span style="background:{}; color:{}; padding:2px 10px; '
            'border-radius:10px; font-weight:600; white-space:nowrap;">{}</span>',
            bg,
            color,
            text,
        )

    @admin.display(description="F.I.SH", ordering="full_name")
    def get_full_name_link(self, obj):
        """Ism ustiga bosilganda roliga mos Profile sahifasiga yo'naltiradi."""
        url = None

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
            return format_html(
                '<a href="{}" style="font-weight: bold; color: #007bff;">{}</a>',
                url,
                obj.full_name,
            )
        return obj.full_name

    # Umumiy va bugungi userlar sonini ko'rsatuvchi maxsus shablon
    change_list_template = "admin/users/user_change_list.html"

    def changelist_view(self, request, extra_context=None):
        start_of_today = timezone.now().replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        total_users = User.objects.count()
        today_users = User.objects.filter(created_at__gte=start_of_today).count()

        extra_context = extra_context or {}
        extra_context["total_users"] = total_users
        extra_context["today_users"] = today_users
        return super().changelist_view(request, extra_context=extra_context)
