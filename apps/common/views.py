from rest_framework.views import APIView
from rest_framework.response import Response
from apps.common.models import Region
from rest_framework.permissions import AllowAny
from django.core.cache import cache
from drf_spectacular.utils import extend_schema
from apps.courses.models import Course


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


class LandingStatisticsAPIView(APIView):
    """
    Asosiy sahifa uchun umumiy statistika.
    DB ga yuklama tushmasligi uchun faqat Redis'dan o'qiydi.
    """

    permission_classes = [AllowAny]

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

        return Response(stats)
