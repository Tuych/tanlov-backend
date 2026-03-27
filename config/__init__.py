# Bu Celery appni import qiladi, shunda Django ishga tushganda
# @shared_task dekoratorlari to'g'ri ishlaydi.
from .celery import app as celery_app

__all__ = ("celery_app",)
