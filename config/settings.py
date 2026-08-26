"""
Django settings for config project.

"""

from datetime import timedelta
from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
# ========================================
# 1. ASOSIY SOZLAMALAR (CORE SETTINGS)
# =======================================
SECRET_KEY = os.getenv("SECRET_KEY")

DEBUG = os.getenv("DEBUG", "False") == "True"

ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")

# SHU QATORNI QO'SHING:
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://127.0.0.1:3000")

# Google Sign-In (OAuth 2.0 Web Client ID). ID-token backendda shu qiymatga
# (aud) tekshiriladi. Frontenddagi NEXT_PUBLIC_GOOGLE_CLIENT_ID bilan bir xil bo'lishi shart.
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")


DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "drf_spectacular",
    "django_filters",
]


LOCAL_APPS = [
    "apps.common.apps.CommonConfig",
    "apps.users.apps.UsersConfig",
    "apps.students.apps.StudentsConfig",
    "apps.teachers.apps.TeachersConfig",
    "apps.centers.apps.CentersConfig",
    "apps.courses.apps.CoursesConfig",
    "apps.discovery.apps.DiscoveryConfig",
    "apps.complaints.apps.ComplaintsConfig",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# ==========================================
# 2. BAZA VA KESHLASH (DATABASE & CACHE)
# ==========================================

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("DB_NAME"),
        "USER": os.getenv("DB_USER"),
        "PASSWORD": os.getenv("DB_PASSWORD"),
        "HOST": os.getenv("DB_HOST"),
        "PORT": os.getenv("DB_PORT"),
    }
}

# CACHE (Redis - OTP va Spam check uchun)
CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": os.getenv("REDIS_URL", "redis://127.0.0.1:6379/1"),
        "OPTIONS": {
            "CLIENT_CLASS": "django_redis.client.DefaultClient",
        },
    }
}


# CELERY SOZLAMALARI
CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://127.0.0.1:6379/0")
CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "redis://127.0.0.1:6379/0")
CELERY_ACCEPT_CONTENT = ["application/json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = "UTC"


# ==========================================
# 3. XAVFSIZLIK (SECURITY)
# ==========================================

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

CORS_ALLOWED_ORIGINS = os.getenv(
    "CORS_ALLOWED_ORIGINS", "http://127.0.0.1:3000,http://localhost:3000"
).split(",")

CSRF_TRUSTED_ORIGINS = os.getenv(
    "CSRF_TRUSTED_ORIGINS", "http://127.0.0.1:3000,http://localhost:3000"
).split(",")

CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_ALL_ORIGINS = False

# Cookie xavfsizligi va Subdomenlar uchun ruxsat
SESSION_COOKIE_DOMAIN = (
    ".tanlov.app"  # Barcha subdomenlar (api, www) o'qiy olishi uchun muhim
)
CSRF_COOKIE_DOMAIN = ".tanlov.app"  # Barcha subdomenlar uchun muhim
# Cookie xavfsizligi
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_HTTPONLY = True

if not DEBUG:
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 31536000  # 1 yil
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True


# ==========================================
# 4. REST FRAMEWORK VA LIMITLAR
# ==========================================

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "apps.users.authentication.CustomCookieAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",  # Login qilmaganlar uchun
        "rest_framework.throttling.UserRateThrottle",  # Login qilganlar uchun
        "rest_framework.throttling.ScopedRateThrottle",  # Maxsus joylar uchun (Masalan: Kurs yaratish)
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "60/minute",  # Anonim userlar uchun
        "user": "120/minute",
        "auth_attempts": "10/hour",  # Login va registratsiya uchun
        "verify_attempts": "30/hour",  # emailga kelgan kodni tasdiqlash
        "course_creation": "10/day",
        "course_update": "30/minute",
        "file_upload": "10/minute",  # R2 ga fayl yuklash uchun
        "profile_edit": "10/minute",
        "invite_send": "10/hour",  # Markaz uqituvchilariga taklif yuborish
        "course_view": "30/minute",  # Kurs ko'rilganini qayd etish
        "course_like": "30/minute",
        "course_review": "5/minute",
        "course_favorite": "30/minute",
        "complaint_submit": "5/hour",  # Shikoyat yuborish uchun
        "track_visit": "60/hour",  # Saytga tashrifni qayd etish (ping)
    },
}


SIMPLE_JWT = {
    "SIGNING_KEY": os.getenv("JWT_SIGNING_KEY", SECRET_KEY),
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=60),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=30),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "AUTH_TOKEN_CLASSES": ("rest_framework_simplejwt.tokens.AccessToken",),
}

# ==========================================
# 5. FAYLLAR VA MEDIA (STATIC & CLOUDFLARE R2)
# ==========================================

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"


MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 15 * 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FIELDS = 500

# --- CLOUDFLARE R2 STORAGE SOZLAMALARI ---
STORAGES = {
    "default": {
        "BACKEND": "storages.backends.s3boto3.S3Boto3Storage",
        "OPTIONS": {
            "access_key": os.getenv("R2_ACCESS_KEY_ID"),
            "secret_key": os.getenv("R2_SECRET_ACCESS_KEY"),
            "bucket_name": os.getenv("R2_BUCKET_NAME"),
            "endpoint_url": os.getenv("R2_ENDPOINT_URL"),
            "region_name": "us-east-1",
            "addressing_style": "path",
            "signature_version": "s3v4",
            "custom_domain": os.getenv("R2_PUBLIC_DOMAIN", "").replace("https://", ""),
            "file_overwrite": False,
            "object_parameters": {
                # Fayl nomlari unikal (file_overwrite=False), shuning uchun
                # immutable + 1 yil xavfsiz. Cloudflare edge va telefon brauzeri
                # fayllarni deyarli doim keshdan oladi -> cold-fetch va timeout kamayadi.
                "CacheControl": "public, max-age=31536000, immutable",
            },
        },
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}

# ==========================================
# 6. QO'SHIMCHA XIZMATLAR
# ==========================================

MEILISEARCH_URL = os.getenv("MEILISEARCH_URL", "http://127.0.0.1:7700")
MEILISEARCH_MASTER_KEY = os.getenv("MEILISEARCH_MASTER_KEY")

RESEND_API_KEY = os.getenv("RESEND_API_KEY")
DEFAULT_FROM_EMAIL = os.getenv(
    "DEFAULT_FROM_EMAIL", "tanlov.app <noreply@mail.tanlov.app>"
)

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "users.User"


SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# ==========================================
# 7. LOKAL REJIM (Docker'siz runserver uchun)
# ==========================================
# Production serverdagi .env faylida LOCAL_DEV o'zgaruvchisi YO'Q,
# shuning uchun bu blok productionda hech qachon ishga tushmaydi.
LOCAL_DEV = os.getenv("LOCAL_DEV", "False") == "True"

if LOCAL_DEV:
    # Celery tasklari brokerga (Redis) va alohida worker'ga bormasdan,
    # runserver processining o'zida sinxron bajariladi.
    CELERY_TASK_ALWAYS_EAGER = True
    CELERY_TASK_EAGER_PROPAGATES = True

    # Session/CSRF cookie'lari lokalda domensiz (host-only) bo'lishi kerak:
    # brauzer localhost'da ".tanlov.app" domenli cookie'ni rad etadi
    # (aks holda admin panelga ham kirib bo'lmaydi).
    SESSION_COOKIE_DOMAIN = None
    CSRF_COOKIE_DOMAIN = None
