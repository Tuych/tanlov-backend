from django.contrib import admin

from apps.common.models import DailyVisit
from apps.common.services import VisitTrackingService


@admin.register(DailyVisit)
class DailyVisitAdmin(admin.ModelAdmin):
    list_display = ("date", "count")
    ordering = ("-date",)
    date_hierarchy = "date"
    change_list_template = "admin/common/dailyvisit/change_list.html"

    def changelist_view(self, request, extra_context=None):
        # Statistika kartochkalari va grafik ma'lumotini ro'yxat ustiga qo'shamiz.
        # get_dashboard_data — 2 DB so'rovi + 1 Redis (N+1 yo'q).
        extra_context = extra_context or {}
        extra_context["visitor_stats"] = VisitTrackingService.get_dashboard_data()
        return super().changelist_view(request, extra_context=extra_context)
