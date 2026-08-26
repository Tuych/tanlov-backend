import logging

from celery import shared_task
from django.core.cache import cache
from django.utils import timezone

from apps.common.models import DailyVisit
from apps.common.services import VisitTrackingService

logger = logging.getLogger(__name__)

# Frontend "oxirgi 7 kunlik o'rtacha"ni shu cache kalitidan o'qiydi.
# Landing statistikasi (kurslar soni) kalitidan ALOHIDA saqlanadi, chunki:
#  - u har kuni bir marta o'zgaradi (kurs qo'shilganda invalidatsiya bo'lmasin),
#  - kurs/o'qituvchi signali landing cache'ni tozalaganda bu son yo'qolmasin.
DAILY_AVG_CACHE_KEY = "visitors_daily_avg"
AVG_WINDOW_DAYS = 7


def _recompute_daily_average() -> int:
    """Oxirgi 7 ta to'liq kun bo'yicha o'rtachani hisoblab, cache'ga yozadi."""
    recent = list(
        DailyVisit.objects.order_by("-date").values_list("count", flat=True)[
            :AVG_WINDOW_DAYS
        ]
    )
    average = round(sum(recent) / len(recent)) if recent else 0
    cache.set(DAILY_AVG_CACHE_KEY, average, timeout=None)
    return average


@shared_task
def aggregate_daily_visits_task():
    """
    Har kecha (yarim tundan keyin) ishlaydi:
      1. Kechagi (tugagan) kunning Redis hisoblagichini DailyVisit'ga ko'chiradi.
      2. Oxirgi 7 kunlik o'rtachani qayta hisoblab cache'ga yozadi.

    "Bugun" hech qachon o'rtachaga kirmaydi — u hali tugamagan (chala) kun.
    """
    yesterday = (timezone.now() - timezone.timedelta(days=1)).date()
    count = VisitTrackingService.get_daily_count(yesterday)

    DailyVisit.objects.update_or_create(
        date=yesterday, defaults={"count": count}
    )

    average = _recompute_daily_average()
    logger.info(
        "Kunlik tashrif yig'ildi: %s -> %s. Yangi 7 kunlik o'rtacha: %s",
        yesterday,
        count,
        average,
    )
    return f"{yesterday}: {count} ta tashrif saqlandi. O'rtacha: {average}."
