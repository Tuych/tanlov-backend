from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from apps.common.models import Region
from rest_framework.permissions import AllowAny
from django.core.cache import cache
from drf_spectacular.utils import extend_schema
from apps.courses.models import Course
from apps.common.services import VisitTrackingService
from apps.common.tasks import DAILY_AVG_CACHE_KEY, _recompute_daily_average


class SitemapURLsAPIView(APIView):
    """
    Sitemap uchun barcha aktiv kurslarning faqat slug va yangilangan vaqtini qaytaradi.
    RAM va DB ni tejash uchun .values() ishlatilgan.
    """

    permission_classes = [AllowAny]

    def get(self, request):
        # Kelajakda faqat APPROVED kurslarni olish uchun filter qo'shasiz
        # .values() yordamida obyekt emas, to'g'ridan-to'g'ri JSON yasaladigan lug'at olinadi
        courses = Course.objects.values("slug", "updated_at").order_by("-updated_at")

        return Response(list(courses))


class RegionDistrictListView(APIView):
    """
    Frontend uchun Viloyat va uning ichidagi tumanlar daraxti (Tree).
    Kurs qo'shish formasidagi Selectlar uchun.
    """

    permission_classes = [AllowAny]

    def get(self, request):
        regions = Region.objects.prefetch_related("district_set").all()
        data = []
        for region in regions:
            data.append(
                {
                    "id": region.id,
                    "name": region.name,
                    "districts": [
                        {"id": d.id, "name": d.name} for d in region.district_set.all()
                    ],
                }
            )
        return Response(data)


class TrackVisitAPIView(APIView):
    """
    Saytga tashrifni qayd etadi (frontend har 30 daqiqada bir marta ping qiladi).
    Hisoblash to'liq Redis'da — DB ga yozilmaydi, shuning uchun juda yengil.
    """

    permission_classes = [AllowAny]
    throttle_scope = "track_visit"

    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        VisitTrackingService.track_visit(request)
        # Natijadan qat'i nazar 204: frontend uchun sanaldi/sanalmadi farqi yo'q.
        return Response(status=status.HTTP_204_NO_CONTENT)


class LandingStatisticsAPIView(APIView):
    """
    Asosiy sahifa uchun umumiy statistika.
    DB ga yuklama tushmasligi uchun faqat cache/Redis'dan o'qiydi.
    """

    permission_classes = [AllowAny]

    def _get_daily_avg_visitors(self):
        """
        Oxirgi 7 kunlik o'rtacha tashrif. Odatda cache'da tayyor turadi (har
        kecha Celery task yozadi). Cache bo'sh bo'lsa (masalan deploydan keyin)
        bir marta DB'dan hisoblab, cache'ni to'ldiramiz.
        """
        avg = cache.get(DAILY_AVG_CACHE_KEY)
        if avg is None:
            avg = _recompute_daily_average()
        return avg

    @extend_schema(responses={200: dict})
    def get(self, request):
        stats = cache.get("landing_page_statistics")

        if not stats:
            from apps.courses.models import Course
            from apps.teachers.models import TeacherProfile
            from apps.centers.models import CenterProfile
            from apps.students.models import StudentProfile

            stats = {
                "courses_count": Course.objects.count(),
                "teachers_count": TeacherProfile.objects.count(),
                "centers_count": CenterProfile.objects.count(),
                "students_count": StudentProfile.objects.count(),
            }
            cache.set("landing_page_statistics", stats, timeout=None)

        # Tashrif o'rtachasi alohida cache'dan qo'shiladi (landing cache signal
        # bilan tozalanganda ham bu son yo'qolmasligi uchun).
        return Response({**stats, "daily_avg_visitors": self._get_daily_avg_visitors()})
