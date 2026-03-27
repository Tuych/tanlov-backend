from celery import shared_task
from django_redis import get_redis_connection
from django.db.models import F
from apps.courses.models import Course
import logging

# Meilisearch uchun yozgan yangi taskimizni import qilamiz
from apps.discovery.tasks import update_meili_course_views_task

logger = logging.getLogger(__name__)


@shared_task
def sync_redis_views_to_db_task():
    """
    Redis'dagi HASH dan barcha kutilayotgan ko'rishlarni o'qib, DB ga yozadi.
    Atomar ishlashi uchun RENAME orqali blokirovka qiladi.
    """
    redis_conn = get_redis_connection("default")
    pending_key = "course_views_pending"
    processing_key = "course_views_processing"

    # 1. Race Condition himoyasi: RENAME orqali kalitni ishlash jarayoniga olamiz
    if not redis_conn.exists(processing_key):
        if not redis_conn.exists(pending_key):
            return "Yangi ko'rishlar yo'q."
        redis_conn.rename(pending_key, processing_key)

    # 2. Barcha ma'lumotlarni o'qiymiz
    items = redis_conn.hgetall(processing_key)

    if not items:
        redis_conn.delete(processing_key)
        return "Yangi ko'rishlar yo'q."

    # SANOQ VA ID LARNI YIG'UVCHI RO'YXAT (Eski updated_count o'rniga)
    updated_course_ids = []

    # 3. DB ni yangilash jarayoni
    for course_id_bytes, views_bytes in items.items():
        try:
            course_id = int(course_id_bytes.decode("utf-8"))
            views_to_add = int(views_bytes.decode("utf-8"))

            if views_to_add > 0:
                # Bazadagi ko'rishlar sonini oshiramiz
                Course.objects.filter(id=course_id).update(
                    view_count=F("view_count") + views_to_add
                )
                # Muvaffaqiyatli yangilangan kurs ID sini ro'yxatga saqlaymiz
                updated_course_ids.append(course_id)
                logger.info(
                    f"Kurs ID={course_id} uchun DB ga {views_to_add} ta ko'rish qo'shildi."
                )
            # DIQQAT: DB ga muvaffaqiyatli yozilgach, Hash ichidan aynan shu kursni o'chiramiz
            redis_conn.hdel(processing_key, course_id_bytes)

        except Exception as e:
            logger.error(
                f"Kurs ID={course_id_bytes} uchun ko'rishlarni saqlashda xatolik: {e}"
            )

    # 4. Asosiy DB operatsiyalari tugagach, Redis buferni tozalaymiz
    redis_conn.delete(processing_key)

    # 5. MEILISEARCH'NI YANGILASH QISMI (Agar kamida 1 ta kurs yangilangan bo'lsa)
    if updated_course_ids:
        try:
            # DB dan eng yangi view_count'larni olamiz
            updated_data = list(
                Course.objects.filter(id__in=updated_course_ids).values(
                    "id", "view_count"
                )
            )
            # Meilisearch'ni yangilovchi taskni fon rejimida chaqiramiz
            update_meili_course_views_task.delay(updated_data)
        except Exception as e:
            # Agar Meilisearch'ga yuborishda xatolik bo'lsa, asosiy task qulab tushmasligi uchun try-except ishlatildi
            logger.error(f"Meilisearch'ga jo'natishda xatolik yuz berdi: {e}")

    # len(updated_course_ids) bizga aynan siz qidirgan 'updated_count' ni beradi!
    return f"{len(updated_course_ids)} ta kurs DB va Meilisearch'da muvaffaqiyatli yangilandi."
