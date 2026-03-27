from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.core.cache import cache

from apps.courses.models import Course
from apps.teachers.models import TeacherProfile
from apps.centers.models import CenterProfile
from apps.students.models import StudentProfile


def clear_landing_stats_cache(sender, **kwargs):
    """
    Kuzatilayotgan modellarda o'zgarish bo'lsa, Redis dagi statistikani tozalab yuboradi.
    """
    cache.delete("landing_page_statistics")


# Modellarni ro'yxatga olamiz va ularga signallarni ulaymiz
MODELS_TO_WATCH = [Course, TeacherProfile, CenterProfile, StudentProfile]

for model in MODELS_TO_WATCH:
    post_save.connect(clear_landing_stats_cache, sender=model)
    post_delete.connect(clear_landing_stats_cache, sender=model)
