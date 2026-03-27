from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework.exceptions import AuthenticationFailed


class CustomCookieAuthentication(JWTAuthentication):
    def authenticate(self, request):
        # 1. Header (Bearer) tekshiruvi
        header_auth = super().authenticate(request)
        if header_auth is not None:
            return header_auth

        # 2. Cookie tekshiruvi
        raw_token = request.COOKIES.get("access_token")
        if raw_token is None:
            return None

        # 3. Validatsiya
        try:
            validated_token = self.get_validated_token(raw_token)
            return self.get_user(validated_token), validated_token
        except (InvalidToken, TokenError, AuthenticationFailed):
            # Agar cookie dagi token eskirgan yoki noto'g'ri bo'lsa,
            # Xatolik qaytarmaymiz, shunchaki "None" qaytaramiz.
            # Bu requestni "AnonymousUser" sifatida davom ettirishga ruxsat beradi.
            # Shunda LoginView (AllowAny) bemalol ishlaydi.
            return None
