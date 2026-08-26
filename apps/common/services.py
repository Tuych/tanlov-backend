import hashlib
from datetime import timedelta

from django.utils import timezone
from django_redis import get_redis_connection

# Sana bo'yicha kunlik hisoblagichning Redis'da yashash muddati.
# Bizga faqat oxirgi 7 kun kerak; 10 kun — kechikkan Celery task ham
# kechagi sonni o'qib ulgurishi uchun xavfsiz zaxira.
DAILY_COUNTER_TTL = 60 * 60 * 24 * 10

# Bir tashrifchi qayta sanalmaydigan oyna (sessiya). 30 daqiqa — jahon standarti.
VISITOR_DEDUP_TTL = 60 * 30

DAILY_COUNTER_PREFIX = "visit:count:"  # + YYYY-MM-DD
VISITOR_SEEN_PREFIX = "visit:seen:"  # + visitor_id


class VisitTrackingService:
    """
    Saytga tashriflarni Redis'da hisoblaydi (DB'ga yuklama tushirmasdan).

    Logika CourseDetailService.increment_view_count bilan bir xil pattern:
      - login bo'lsa foydalanuvchi user.id bo'yicha, aks holda IP+User-Agent
        hash'i bo'yicha aniqlanadi;
      - SET NX (30 daqiqalik TTL) atomar tarzda "shu oynada sanalganmi?" degan
        tekshiruv va qulfni bitta amalda bajaradi — parallel so'rovlardan faqat
        bittasi hisoblanadi;
      - yangi bo'lsa shu kunning hisoblagichi INCR qilinadi.
    """

    @staticmethod
    def _get_client_ip(request) -> str:
        x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
        if x_forwarded_for:
            return x_forwarded_for.split(",")[0].strip()
        return request.META.get("REMOTE_ADDR", "")

    @staticmethod
    def _get_visitor_id(request) -> str:
        # Login qilgan foydalanuvchi — eng aniq identifikator (IP o'zgarsa ham
        # o'sha odam). Mehmon uchun IP + User-Agent hash'i: bitta Wi-Fi/mobil
        # tarmoqdagi turli qurilmalarni ajratadi, IP ochiq saqlanmaydi (maxfiylik).
        if request.user.is_authenticated:
            return f"u{request.user.id}"

        ip = VisitTrackingService._get_client_ip(request)
        user_agent = request.META.get("HTTP_USER_AGENT", "")
        digest = hashlib.sha256(f"{ip}|{user_agent}".encode("utf-8")).hexdigest()
        return f"a{digest[:20]}"

    @staticmethod
    def track_visit(request) -> bool:
        """
        Tashrifni hisoblaydi. Qaytaradi:
          True  — yangi tashrif sifatida sanaldi,
          False — 30 daqiqalik oyna ichida allaqachon sanalgan.
        """
        redis_conn = get_redis_connection("default")
        visitor_id = VisitTrackingService._get_visitor_id(request)
        seen_key = f"{VISITOR_SEEN_PREFIX}{visitor_id}"

        # 30 daqiqada bir marta: SET NX bo'lmasa — qayta sanamaymiz.
        if not redis_conn.set(seen_key, "1", nx=True, ex=VISITOR_DEDUP_TTL):
            return False

        today = timezone.now().strftime("%Y-%m-%d")
        counter_key = f"{DAILY_COUNTER_PREFIX}{today}"

        # INCR atomar. Kun bo'yicha birinchi tashrifda TTL o'rnatamiz, keyingilarda
        # keraksiz EXPIRE chaqiruvidan qochamiz (natija == 1 — birinchi ekanini bildiradi).
        new_count = redis_conn.incr(counter_key)
        if new_count == 1:
            redis_conn.expire(counter_key, DAILY_COUNTER_TTL)

        return True

    @staticmethod
    def get_daily_count(date) -> int:
        """Berilgan sana uchun Redis'dagi tashriflar sonini qaytaradi (0 — bo'lmasa)."""
        redis_conn = get_redis_connection("default")
        raw = redis_conn.get(f"{DAILY_COUNTER_PREFIX}{date.strftime('%Y-%m-%d')}")
        return int(raw) if raw else 0

    @staticmethod
    def get_dashboard_data(chart_days: int = 14) -> dict:
        """
        Admin statistika sahifasi uchun barcha ko'rsatkichlarni yig'adi.

        Tejamkor: jami 2 ta DB so'rovi (30 kunlik oyna + all-time yig'indi) va
        1 ta Redis o'qish (bugungi jonli son). N+1 yo'q — kunlar bo'yicha aylanish
        xotiradagi lug'at ustida boradi, DB ga takroriy murojaat qilmaydi.
        """
        from django.db.models import Sum
        from apps.common.models import DailyVisit

        today = timezone.now().date()
        yesterday = today - timedelta(days=1)
        today_count = VisitTrackingService.get_daily_count(today)  # jonli, Redis

        # 1-so'rov: oxirgi 30 ta tugagan kun (o'rtachalar va grafik shu ustida quriladi)
        recent = list(
            DailyVisit.objects.order_by("-date").values("date", "count")[:30]
        )
        by_date = {row["date"]: row["count"] for row in recent}

        # 2-so'rov: all-time yig'indi (tugagan kunlar) + bugungi jonli son
        total_agg = DailyVisit.objects.aggregate(total=Sum("count"))["total"] or 0
        total_all_time = total_agg + today_count

        def _avg(values: list) -> int:
            return round(sum(values) / len(values)) if values else 0

        # O'rtacha faqat mavjud (yozilgan) kunlar bo'yicha — bosh sahifadagi son
        # bilan bir xil bo'lishi uchun (bugun, chala kun, kirmaydi).
        counts_desc = [row["count"] for row in recent]
        avg_7 = _avg(counts_desc[:7])
        avg_30 = _avg(counts_desc[:30])

        # Grafik uchun oxirgi `chart_days` kunni uzluksiz o'q sifatida quramiz:
        # yozuvsiz kunlar = 0, bugun = jonli Redis soni.
        start = today - timedelta(days=chart_days - 1)
        series = []
        for i in range(chart_days):
            d = start + timedelta(days=i)
            count = today_count if d == today else by_date.get(d, 0)
            series.append({"date": d, "count": count})

        max_count = max((p["count"] for p in series), default=0) or 1
        for p in series:
            # Grafikda ustun balandligi (foizda). Nol bo'lsa ham ozgina ko'rinib
            # tursin uchun minimal 2%.
            p["height_pct"] = max(round(p["count"] / max_count * 100), 2)
            p["is_today"] = p["date"] == today

        return {
            "today": today_count,
            "yesterday": by_date.get(yesterday, 0),
            "avg_7": avg_7,
            "avg_30": avg_30,
            "total_all_time": total_all_time,
            "recorded_days": len(recent),
            "series": series,
            "max_count": max_count,
        }
