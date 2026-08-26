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
    # 1. YANGI: Ko'rishlar sonini har 5 daqiqada DB ga yozish [cite: 882, 883]
    "sync-course-views-every-5-mins": {
        "task": "apps.courses.tasks.sync_redis_views_to_db_task",
        "schedule": crontab(minute="*/5"),  # Har 5 daqiqada
    },
    # 2-OPTIMIZATSIYA: Eskirgan kodlarni tozalash
    "clean-expired-invites-every-night": {
        "task": "apps.centers.tasks.delete_expired_invite_codes_task",
        "schedule": crontab(hour=4, minute=0),  # Har kuni tunda soat 04:00 da ishlaydi
    },
    # 3. Kunlik tashriflarni DB ga ko'chirish + 7 kunlik o'rtachani yangilash
    "aggregate-daily-visits-every-night": {
        "task": "apps.common.tasks.aggregate_daily_visits_task",
        "schedule": crontab(hour=0, minute=10),  # Har kuni 00:10 (UTC) da
    },
}
