import os
from celery import Celery

# Django settings modulini ko'rsatamiz (sizning strukturangiz bo'yicha)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("config")

# Sozlamalarni settings.py dan o'qiydi (CELERY_ bilan boshlanganlarni)
app.config_from_object("django.conf:settings", namespace="CELERY")

# Barcha "apps" ichidagi tasks.py fayllarini avtomatik topadi
app.autodiscover_tasks()


@app.task(bind=True)
def debug_task(self):
    print(f"Request: {self.request!r}")


from celery.schedules import crontab

app.conf.beat_schedule = {
    # Har kuni tunda soat 03:00 da R2 dagi musorni tozalaydi
    "r2-garbage-collection-every-night": {
        "task": "apps.common.tasks.r2_garbage_collector_task",
        "schedule": crontab(hour=3, minute=0),
    },
    # 2. YANGI: Ko'rishlar sonini har 5 daqiqada DB ga yozish [cite: 882, 883]
    "sync-course-views-every-5-mins": {
        "task": "apps.courses.tasks.sync_redis_views_to_db_task",
        "schedule": crontab(minute="*"),  # Har 5 daqiqada
    },
    # 3-OPTIMIZATSIYA: Eskirgan kodlarni tozalash
    "clean-expired-invites-every-night": {
        "task": "apps.centers.tasks.delete_expired_invite_codes_task",
        "schedule": crontab(hour=4, minute=0),  # Har kuni tunda soat 04:00 da ishlaydi
    },
}
