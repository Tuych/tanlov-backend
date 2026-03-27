from django.contrib import admin
from django.utils import timezone
from django.utils.html import format_html
from django.urls import reverse
from django.utils.http import urlencode
from django.conf import settings
from django.db.models import Count
from .models import CenterProfile

from django.contrib.auth import get_user_model

User = get_user_model()

# Frontend manzili (settings.py dan olinadi) [cite: 203, 576]
FRONTEND_URL = getattr(settings, "FRONTEND_URL", "http://127.0.0.1:3000")


@admin.register(CenterProfile)
class CenterProfileAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "get_public_profile_link",
        "get_email",
        "get_phone",
        "center_type",
        "get_complaints_link",
        "created_at",
    )

    search_fields = ("user__full_name", "user__email", "user__phone")
    list_filter = ("center_type", "created_at")

    list_select_related = ("user",)

    show_full_result_count = False
    list_per_page = 50

    def get_queryset(self, request):
        """
        Barcha markazlarni olishda, ularning yozgan shikoyatlarini
        bitta SQL so'rovida hisoblab (annotate qilib) kelamiz. [cite: 204]
        """
        qs = super().get_queryset(request)
        qs = qs.annotate(comp_count=Count("user__my_complaints", distinct=True))
        return qs

    @admin.display(description="F.I.SH (Markaz nomi)", ordering="user__full_name")
    def get_public_profile_link(self, obj):
        """Nomi ustiga bosilganda Frontenddagi public profiliga o'tib ketadi"""
        if not obj.user_id:
            return "-"
        url = f"{FRONTEND_URL}/center/{obj.id}"
        return format_html(
            '<a href="{}" target="_blank"><b>{}</b></a>', url, obj.user.full_name
        )

    @admin.display(description="Email", ordering="user__email")
    def get_email(self, obj):
        return obj.user.email if obj.user_id else "-"

    @admin.display(description="Telefon raqam", ordering="user__phone")
    def get_phone(self, obj):
        return obj.user.phone if obj.user_id and obj.user.phone else "-"

    @admin.display(description="Yozgan Shikoyatlari", ordering="comp_count")
    def get_complaints_link(self, obj):
        """
        Ustiga bosilganda Complaint admin panelida faqat shu markaz
        yuborgan shikoyatlar ro'yxati ochiladi. [cite: 209]
        """
        count = getattr(obj, "comp_count", 0)

        url = (
            reverse("admin:complaints_complaint_changelist")
            + "?"
            + urlencode({"sender__id": str(obj.user_id)})
        )

        color = "red" if count > 0 else "gray"
        return format_html(
            '<a href="{}" style="color: {}; font-weight: bold;">{} ta shikoyat</a>',
            url,
            color,
            count,
        )

    change_list_template = "admin/centers/centerprofile_change_list.html"

    def changelist_view(self, request, extra_context=None):
        """Admin ro'yxat tepasidagi kichik statistika bloki uchun ma'lumot tayyorlaydi"""
        start_of_today = timezone.now().replace(
            hour=0, minute=0, second=0, microsecond=0
        )

        # Statistikani hisoblaymiz (created_at__gte indeks bilan tez ishlaydi) [cite: 211, 585]
        total_centers = CenterProfile.objects.count()
        today_centers = CenterProfile.objects.filter(
            created_at__gte=start_of_today
        ).count()

        extra_context = extra_context or {}
        extra_context["total_centers"] = total_centers
        extra_context["today_centers"] = today_centers

        return super().changelist_view(request, extra_context=extra_context)

    def delete_model(self, request, obj):
        """Admin panelda bitta profil ichiga kirib 'O'chirish' bosilganda ishlaydi"""
        user_id = obj.user_id
        super().delete_model(request, obj)  # Avval profil o'chadi
        User.objects.filter(id=user_id).delete()  # Keyin User o'chadi

    def delete_queryset(self, request, queryset):
        """Ro'yxatdan bir nechtasini belgilab, 'Action' orqali o'chirilganda ishlaydi"""
        # N+1 muammosiz, eng tezkor usul: Faqat User IDs ni olamiz
        user_ids = list(queryset.values_list("user_id", flat=True))

        # Userlarni o'chiramiz. CASCADE qoidasi bo'lgani uchun,
        # ularga ulangan barcha Profile'lar ham bitta SQL so'rovda avtomatik o'chadi.
        User.objects.filter(id__in=user_ids).delete()
