from django.conf import settings
from rest_framework.response import Response

# Lokal rejimda cookie domensiz (host-only) o'rnatiladi: brauzer 127.0.0.1 yoki
# localhost sahifasida turib ".tanlov.app" domenli cookie'ni qabul qilmaydi.
# Production .env da LOCAL_DEV yo'q, shuning uchun u yerda avvalgidek ".tanlov.app".
COOKIE_DOMAIN = None if getattr(settings, "LOCAL_DEV", False) else ".tanlov.app"


def set_token_cookies(response: Response, access_token: str, refresh_token: str):
    # Cookie yashash muddati (30 kun)
    cookie_max_age = 30 * 24 * 60 * 60
    is_secure = not settings.DEBUG

    # Access Token
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        samesite="Lax",
        secure=is_secure,
        domain=COOKIE_DOMAIN,
        max_age=cookie_max_age,
    )

    # Refresh Token
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        samesite="Lax",
        secure=is_secure,
        domain=COOKIE_DOMAIN,
        max_age=cookie_max_age,
    )
    return response
