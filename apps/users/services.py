import secrets
import uuid
from django.core.cache import cache
from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework.exceptions import ValidationError
from apps.students.models import StudentProfile
from .tasks import send_otp_email_task
from rest_framework_simplejwt.tokens import RefreshToken

User = get_user_model()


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
