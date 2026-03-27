from celery import shared_task
from apps.courses.models import Course
from .search_services import MeiliSearchService
import logging

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def sync_course_to_meili_task(self, course_id):
    """
    Kurs yaratilganda yoki tahrirlanganda Meilisearch'ga yozadi.
    """
    try:
        course = (
            Course.objects.select_related(
                "author", "author__center_profile", "author__teacher_profile"
            )
            .prefetch_related("tags", "regions", "districts")
            .get(id=course_id)
        )

        flattened_data = MeiliSearchService.flatten_course(course)

        client = MeiliSearchService.get_client()
        client.index("courses").add_documents([flattened_data])
        return f"Course {course_id} synced to Meilisearch."
    except Course.DoesNotExist:
        return f"Course {course_id} not found."
    except Exception as e:
        logger.error(f"Meilisearch sync failed for course {course_id}: {e}")
        raise self.retry(exc=e)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def delete_course_from_meili_task(self, course_id):
    """
    Kurs bazadan o'chirilganda Meilisearch'dan ham tozalaydi.
    """
    try:
        client = MeiliSearchService.get_client()
        client.index("courses").delete_document(course_id)
        return f"Course {course_id} deleted from Meilisearch."
    except Exception as e:
        logger.error(f"Meilisearch delete failed for course {course_id}: {e}")
        raise self.retry(exc=e)


@shared_task
def update_meili_course_views_task(courses_data):
    """
    Meilisearch'da faqat ko'rishlar sonini (view_count) yangilash (Partial Update).
    courses_data formati: [{"id": 1, "view_count": 150}, {"id": 2, "view_count": 300}]
    """
    if not courses_data:
        return "Meilisearch uchun yangilash ma'lumoti yo'q."

    try:
        client = MeiliSearchService.get_client()
        # update_documents faqat berilgan maydonlarni yangilaydi, qolganiga tegmaydi.
        client.index("courses").update_documents(courses_data)
        return f"Meilisearch'da {len(courses_data)} ta kursning view_count qiymati yangilandi."
    except Exception as e:
        logger.error(f"Meilisearch view_count partial update failed: {e}")
        return str(e)
