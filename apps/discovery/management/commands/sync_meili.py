# backend_api/apps/discovery/management/commands/sync_meili.py
from django.core.management.base import BaseCommand
from apps.courses.models import Course
from apps.discovery.search_services import MeiliSearchService
from apps.discovery.tasks import sync_course_to_meili_task


class Command(BaseCommand):
    help = "Meilisearch'ni tozalash va bazadagi barcha kurslarni qayta indekslash"

    def handle(self, *args, **kwargs):
        self.stdout.write("Sinxronizatsiya boshlandi...")

        client = MeiliSearchService.get_client()

        # 1. Meilisearch dagi barcha ma'lumotlarni qirib tashlaymiz
        client.index("courses").delete_all_documents()
        self.stdout.write(self.style.WARNING("Meilisearch to'liq tozalandi!"))

        # 2. Indeks sozlamalarini qayta o'rnatamiz
        MeiliSearchService.setup_index()

        # 3. Bazadagi barcha kurslarni Celery orqali qayta yozamiz
        courses = Course.objects.all()
        count = 0
        for course in courses:
            sync_course_to_meili_task.delay(course.id)
            count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Muvaffaqiyatli! {count} ta kurs indekslash uchun navbatga qo'shildi."
            )
        )
