from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.db import transaction
from apps.courses.signals import course_stats_updated
from apps.discovery.tasks import update_meili_course_views_task
from apps.courses.models import Course
from apps.discovery.tasks import (
    sync_course_to_meili_task,
    delete_course_from_meili_task,
)


@receiver(post_save, sender=Course)
def course_post_save(sender, instance, **kwargs):
    """Kurs qo'shilganda yoki tahrirlanganda ishlaydi."""
    # Faqat baza tranzaksiyasi muvaffaqiyatli yopilgach Celery'ga jo'natamiz
    transaction.on_commit(lambda: sync_course_to_meili_task.delay(instance.id))


@receiver(post_delete, sender=Course)
def course_post_delete(sender, instance, **kwargs):
    """Kurs o'chirilganda ishlaydi."""
    transaction.on_commit(lambda: delete_course_from_meili_task.delay(instance.id))


@receiver(course_stats_updated)
def sync_course_stats_to_meili(sender, course_data, **kwargs):
    """
    Kurs moduli statistika yangilangani haqida xabar berganda,
    Discovery moduli bu ma'lumotni darhol Meilisearch'ga asinxron jo'natadi.
    """
    if course_data:
        update_meili_course_views_task.delay(course_data)
