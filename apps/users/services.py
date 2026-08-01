import secrets
import uuid
from django.conf import settings
from django.core.cache import cache
from django.contrib.auth import get_user_model
from django.db import transaction, IntegrityError
from rest_framework.exceptions import ValidationError
from apps.students.models import StudentProfile
from .tasks import send_otp_email_task
from rest_framework_simplejwt.tokens import RefreshToken

User = get_user_model()


def build_auth_tokens(user):
    """
    Foydalanuvchi uchun JWT (refresh + access) yaratadi va ikkalasiga ham
    `role` claim'ini biriktiradi. Bu CookieTokenRefreshView role'ni saqlab
    qolishi uchun zarur (u refresh ichidagi role'ni access'ga ko'chiradi).
    """
    refresh = RefreshToken.for_user(user)
    refresh["role"] = user.role

    access = refresh.access_token
    access["role"] = user.role

    return {
        "refresh": str(refresh),
        "access": str(access),
        "role": user.role,
        "full_name": user.full_name,
        "email": user.email,
    }


class AuthService:
    OTP_EXPIRE_SECONDS = 300
    BLOCK_LIMIT = 5  # Shu qatorni 5 taga tushurub quyish kerak. Yani 5 daqidada 5 martta ruyhatdan utish uchun email kiritib junatsa buladi
    MAX_OTP_ATTEMPTS = 3

    @staticmethod
    def _get_client_ip(request):
        x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
        if x_forwarded_for:
            ip = x_forwarded_for.split(",")[0]
        else:
            ip = request.META.get("REMOTE_ADDR")
        return ip

    @classmethod
    def initiate_registration(cls, email, full_name, role, request, extra_data=None):
        """
        extra_data: Qo'shimcha ma'lumotlar (phone, title va h.k) lug'at (dict) ko'rinishida.
        """
        """
        1. Spam tekshiruvi.
        2. OTP generatsiya.
        3. Cachega vaqtincha saqlash.
        4. Celery orqali email yuborish.
        """
        ip_address = cls._get_client_ip(request)
        spam_key = f"spam_check_{ip_address}"

        attempts = cache.get(spam_key, 0)
        if attempts >= cls.BLOCK_LIMIT:
            raise ValidationError(
                {
                    "detail": "Juda ko'p urinishlar amalga oshirildi. 5 daqiqadan so'ng urinib ko'ring."
                }
            )

        cache.set(spam_key, attempts + 1, timeout=cls.OTP_EXPIRE_SECONDS)

        if User.objects.filter(email=email).exists():
            raise ValidationError(
                {"email": "Bu email bilan allaqachon ro'yxatdan o'tilgan."}
            )

        otp_code = str(secrets.randbelow(900000) + 100000)

        registration_data = {
            "email": email,
            "full_name": full_name,
            "role": role,
            "otp": otp_code,
            "attempts": 0,
            "extra_data": extra_data or {},
        }

        # Cache key: "register_{email}"
        cache.set(
            f"register_{email}", registration_data, timeout=cls.OTP_EXPIRE_SECONDS
        )

        send_otp_email_task.delay(email, otp_code)

        return {"detail": "Tasdiqlash kodi emailingizga yuborildi.", "email": email}

    @classmethod
    def verify_otp_and_register(cls, email, otp_code):
        """
        1. Cacheni tekshirish.
        2. Kod to'g'riligini tekshirish.
        3. User va Profile yaratish (Atomic Transaction).
        4. Token qaytarish.
        """
        cache_key = f"register_{email}"
        data = cache.get(cache_key)

        if not data:
            raise ValidationError(
                {
                    "detail": "Tasdiqlash kodi muddati tugagan yoki topilmadi. Qaytadan ro'yxatdan o'ting."
                }
            )

        if data["otp"] != otp_code:
            data["attempts"] += 1

            if data["attempts"] >= cls.MAX_OTP_ATTEMPTS:
                cache.delete(cache_key)
                raise ValidationError(
                    {
                        "detail": "Kodni 3 marta noto'g'ri kiritdingiz. Ro'yxatdan o'tish jarayoni bekor qilindi.",
                        "code": "process_failed",
                    }
                )

            cache.set(cache_key, data, timeout=cls.OTP_EXPIRE_SECONDS)

            raise ValidationError(
                {
                    "otp": f"Kod noto'g'ri. Sizda yana {cls.MAX_OTP_ATTEMPTS - data['attempts']} ta imkoniyat bor."
                }
            )

        try:
            with transaction.atomic():
                extra_data = data.get("extra_data", {})

                user = User.objects.create_user(
                    email=data["email"],
                    full_name=data["full_name"],
                    role=data["role"],
                    phone=extra_data.get("phone", None),
                    is_verified=True,
                )

                if data["role"] == User.Role.STUDENT:
                    StudentProfile.objects.create(user=user)

                elif data["role"] == User.Role.TEACHER:
                    from apps.teachers.models import TeacherProfile

                    TeacherProfile.objects.create(
                        user=user, title=extra_data.get("title", "")
                    )
                elif data["role"] == User.Role.CENTER:
                    from apps.centers.models import CenterProfile

                    CenterProfile.objects.create(
                        user=user,
                        center_type=extra_data.get("center_type"),
                    )

        except Exception as e:
            raise ValidationError(
                {"detail": f"Ro'yxatdan o'tishda xatolik yuz berdi: {str(e)}"}
            )

        cache.delete(cache_key)

        refresh = RefreshToken.for_user(user)
        refresh["role"] = user.role

        access_token = refresh.access_token
        access_token["role"] = user.role

        return {
            "refresh": str(refresh),
            "access": str(access_token),
            "role": user.role,
            "full_name": user.full_name,
        }

    @classmethod
    def initiate_login(cls, email):
        """
        1. User borligini tekshirish.
        2. OTP yaratish.
        3. Email yuborish.
        """
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            raise ValidationError(
                {"detail": "Bunday foydalanuvchi topilmadi. Avval ro'yxatdan o'ting."}
            )

        if not user.is_active:
            raise ValidationError({"detail": "Foydalanuvchi bloklangan."})

        otp_code = str(secrets.randbelow(900000) + 100000)

        cache_key = f"login_{email}"
        data = {"email": email, "otp": otp_code, "attempts": 0}
        cache.set(cache_key, data, timeout=cls.OTP_EXPIRE_SECONDS)

        send_otp_email_task.delay(email, otp_code)

        return {"detail": "Kirish kodi emailingizga yuborildi.", "email": email}

    @classmethod
    def verify_login_otp(cls, email, otp_code):
        """
        1. Redisdan kodni tekshirish.
        2. Xato bo'lsa urinishlarni sanash va qolganini aytish.
        3. Token qaytarish.
        """
        cache_key = f"login_{email}"
        data = cache.get(cache_key)

        if not data:
            raise ValidationError(
                {
                    "detail": "Kod muddati tugagan yoki xato email. Qaytadan urinib ko'ring."
                }
            )

        if data["otp"] != otp_code:
            data["attempts"] += 1

            if data["attempts"] >= cls.MAX_OTP_ATTEMPTS:
                cache.delete(cache_key)
                raise ValidationError(
                    {
                        "detail": "Kodni 3 marta noto'g'ri kiritdingiz. Kirish jarayoni bekor qilindi.",
                        "code": "process_failed",
                    }
                )

            cache.set(cache_key, data, timeout=cls.OTP_EXPIRE_SECONDS)

            attempts_left = cls.MAX_OTP_ATTEMPTS - data["attempts"]

            raise ValidationError(
                {
                    "detail": f"Kod noto'g'ri. Sizda yana {attempts_left} ta imkoniyat qoldi."
                }
            )

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            raise ValidationError({"detail": "Foydalanuvchi topilmadi."})

        refresh = RefreshToken.for_user(user)

        cache.delete(cache_key)

        return {
            "refresh": str(refresh),
            "access": str(refresh.access_token),
            "role": user.role,
            "full_name": user.full_name,
        }


class GoogleAuthService:
    """
    Google Sign-In orqali autentifikatsiya.

    Google ID-token OTP'ning o'rnini bosadi: ikkalasi ham foydalanuvchi
    haqiqatan shu email egasi ekanini isbotlaydi. Shuning uchun oqim juda
    sodda — parol yo'q, faqat email egaligi tekshiriladi.

    intent:
      - "login": faqat mavjud foydalanuvchini tizimga kiritadi. Email bazada
        yo'q bo'lsa xatolik ("Avval ro'yxatdan o'ting"). Rolelar chalkashmasligi
        uchun bu yerda hech qachon yangi akkaunt ochilmaydi.
      - "register_student": email bazada bo'lsa — shunchaki login qiladi
        (idempotent, takroriy bosishdan xavfsiz), bo'lmasa — yangi STUDENT ochadi.
    """

    LOGIN = "login"
    REGISTER_STUDENT = "register_student"

    @staticmethod
    def _verify_id_token(credential):
        """
        Google ID-token'ni serverda tekshiradi. Email frontenddan hech qachon
        to'g'ridan-to'g'ri ishonilmaydi — faqat imzosi tasdiqlangan token'dan olinadi.
        """
        client_id = getattr(settings, "GOOGLE_CLIENT_ID", "") or ""
        if not client_id:
            raise ValidationError(
                {"detail": "Google Sign-In sozlanmagan. Administrator bilan bog'laning."}
            )

        # Og'ir kutubxonalarni faqat kerak bo'lganda import qilamiz (startup tezligi uchun).
        from google.oauth2 import id_token as google_id_token
        from google.auth.transport import requests as google_requests
        from google.auth.exceptions import GoogleAuthError

        try:
            idinfo = google_id_token.verify_oauth2_token(
                credential,
                google_requests.Request(),
                client_id,
                clock_skew_in_seconds=10,
            )
        except (ValueError, GoogleAuthError):
            # Yaroqsiz, muddati o'tgan yoki begona clientga tegishli token.
            raise ValidationError(
                {"detail": "Google tokeni yaroqsiz yoki muddati tugagan. Qaytadan urinib ko'ring."}
            )

        # `verify_oauth2_token` iss/aud/exp/imzoni tekshiradi. Qo'shimcha kafolat
        # sifatida issuer'ni yana bir bor tasdiqlaymiz.
        if idinfo.get("iss") not in ("accounts.google.com", "https://accounts.google.com"):
            raise ValidationError({"detail": "Google tokeni ishonchsiz manbadan."})

        if not idinfo.get("email_verified"):
            raise ValidationError(
                {"detail": "Bu Google akkauntida email tasdiqlanmagan. Boshqa akkaunt tanlang."}
            )

        email = (idinfo.get("email") or "").lower().strip()
        if not email:
            raise ValidationError({"detail": "Google akkauntidan email olib bo'lmadi."})

        return {
            "email": email,
            # `name` bo'sh bo'lsa email'ning @ gacha qismini zaxira sifatida olamiz.
            "full_name": (idinfo.get("name") or email.split("@")[0]).strip(),
        }

    @classmethod
    def authenticate(cls, credential, intent):
        info = cls._verify_id_token(credential)
        email = info["email"]

        user = User.objects.filter(email=email).first()

        if user:
            if not user.is_active:
                raise ValidationError({"detail": "Foydalanuvchi bloklangan."})
            return build_auth_tokens(user)

        # Bu nuqtada akkaunt mavjud emas.
        if intent == cls.LOGIN:
            raise ValidationError(
                {
                    "detail": "Bu email bazada yo'q. Avval ro'yxatdan o'ting.",
                    "code": "not_registered",
                }
            )

        if intent != cls.REGISTER_STUDENT:
            raise ValidationError({"detail": "Noto'g'ri so'rov turi."})

        # Yangi STUDENT ochamiz.
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    email=email,
                    full_name=info["full_name"],
                    role=User.Role.STUDENT,
                    is_verified=True,  # Google email'ni tasdiqlagan.
                )
                StudentProfile.objects.create(user=user)
        except IntegrityError:
            # Poyga holati (bir vaqtda ikki so'rov): akkaunt oraliqda yaratilib
            # qolgan bo'lishi mumkin — mavjudini olib login qilamiz.
            user = User.objects.filter(email=email).first()
            if user is None:
                raise ValidationError(
                    {"detail": "Ro'yxatdan o'tishda xatolik yuz berdi. Qayta urinib ko'ring."}
                )

        return build_auth_tokens(user)
