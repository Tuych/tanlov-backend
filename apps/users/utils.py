from django.conf import settings
from rest_framework.response import Response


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
        domain=".tanlov.app",
        max_age=cookie_max_age,
    )

    # Refresh Token
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        samesite="Lax",
        secure=is_secure,
        domain=".tanlov.app",
        max_age=cookie_max_age,
    )
    return response
