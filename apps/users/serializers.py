import re
from django.core.validators import MaxLengthValidator
from rest_framework import serializers
from django.contrib.auth import get_user_model
from apps.common.utils import ContactNormalizer
from apps.common.validators import validate_no_html, ContactValidator
from apps.centers.models import CenterProfile

User = get_user_model()


class StudentRegisterSerializer(serializers.Serializer):
    email = serializers.EmailField(
        error_messages={"invalid": "Backend tekshiruvi: Noto'g'ri email formati."}
    )
    full_name = serializers.CharField(
        validators=[
            validate_no_html,
            MaxLengthValidator(
                255,
                message="Backend tekshiruvi: F.I.SH 255 ta belgidan oshmasligi kerak.",
            ),
        ],
        error_messages={
            "blank": "Backend tekshiruvi: F.I.SH bo'sh bo'lishi mumkin emas."
        },
    )

    def validate_email(self, value):
        """
        Emailni xavfsiz holatga keltirish va bazada band emasligini qat'iy tekshirish.
        """
        value = value.lower().strip()

        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError(
                "Backend tekshiruvi: Bu email manzili allaqachon band."
            )
        return value

    def validate_full_name(self, value):
        """
        Ism-sharifdagi ortiqcha bo'sh joylarni tozalash (UX va Data Consistency uchun).
        Masalan: "  Aliyev    Vali  " -> "Aliyev Vali"
        """
        return " ".join(value.split())


class TeacherRegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    full_name = serializers.CharField(
        validators=[
            validate_no_html,
            MaxLengthValidator(
                255,
                message="Backend tekshiruvi: F.I.SH 255 ta belgidan oshmasligi kerak.",
            ),
        ]
    )

    title = serializers.CharField(
        help_text="Masalan: Matematika o'qituvchisi",
        validators=[
            validate_no_html,
            MaxLengthValidator(
                255,
                message="Backend tekshiruvi: Mutaxassislik nomi 255 ta belgidan oshmasligi kerak.",
            ),
        ],
    )

    phone = serializers.CharField(help_text="Format: +998901234567")

    def validate_email(self, value):
        """Email bazada band emasligini qat'iy tekshirish."""
        value = value.lower().strip()

        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError(
                "Backend tekshiruvi: Bu email manzili allaqachon band."
            )
        return value

    def validate_phone(self, value):
        """
        1. Formatlash (Barcha probel, chiziqchalarni olib tashlab +998 qilish)
        2. Validatsiya (O'zbekiston raqamimi yoki yo'q?)
        3. Unikal ekanligini tekshirish
        """
        normalized = ContactNormalizer.normalize_phone(value)

        if not normalized:
            raise serializers.ValidationError(
                "Backend tekshiruvi: Telefon raqam kiritilishi shart."
            )

        ContactValidator.phone(normalized)

        if User.objects.filter(phone=normalized).exists():
            raise serializers.ValidationError(
                "Backend tekshiruvi: Ushbu telefon raqam boshqa foydalanuvchi tomonidan band qilingan. Iltimos, boshqa raqam kiriting."
            )

        return normalized


class CenterRegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    name = serializers.CharField(
        max_length=255,
        label="Markaz nomi",
        validators=[
            validate_no_html,
            MaxLengthValidator(
                255,
                message="Backend tekshiruvi: Markaz nomi 255 ta belgidan oshmasligi kerak.",
            ),
        ],
    )

    center_type = serializers.ChoiceField(
        choices=CenterProfile.CenterType.choices,
        help_text="education_center, private_school, university",
    )
    phone = serializers.CharField(max_length=20, help_text="+998901234567")
    address = serializers.CharField(
        max_length=500,
        label="Manzil",
        validators=[
            validate_no_html,
            MaxLengthValidator(
                500,
                message="Backend tekshiruvi: Manzil 500 ta belgidan oshmasligi kerak.",
            ),
        ],
    )

    def validate_email(self, value):
        """Email bazada band emasligini tekshirish."""
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError(
                "Backend tekshiruvi: Bu email manzili allaqachon band."
            )
        return value

    def validate_phone(self, value):
        """
        1. Formatlash (+998...)
        2. Validatsiya (Raqam to'g'rimi?)
        3. Unikal ekanligini tekshirish (Bazada bormi?)
        """
        normalized = ContactNormalizer.normalize_phone(value)

        if not normalized:
            raise serializers.ValidationError(
                "Backend tekshiruvi: Telefon raqam kiritilishi shart."
            )

        ContactValidator.phone(normalized)

        if User.objects.filter(phone=normalized).exists():
            raise serializers.ValidationError(
                "Backend tekshiruvi: Ushbu telefon raqam boshqa foydalanuvchi tomonidan band qilingan. Iltimos, boshqa raqam kiriting."
            )

        return normalized


class VerifyOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp = serializers.CharField(max_length=6, min_length=6)


class LoginRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        """
        Emailni kichik harflarga o'tkazish va ikki chetidagi bo'sh joylarni tozalash.
        Bu foydalanuvchi telefonda probel bosib yuborsa ham login muvaffaqiyatli bo'lishini ta'minlaydi.
        """
        return value.lower().strip()


class UserMeOptimizedSerializer(serializers.ModelSerializer):
    """
    Faqat eng zarur ma'lumotlarni qaytaruvchi yengil serializer.
    """

    profile_id = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "phone", "role", "profile_id"]

    def get_profile_id(self, obj):
        if obj.role == User.Role.STUDENT and hasattr(obj, "student_profile"):
            return obj.student_profile.id
        elif obj.role == User.Role.TEACHER and hasattr(obj, "teacher_profile"):
            return obj.teacher_profile.id
        elif obj.role == User.Role.CENTER and hasattr(obj, "center_profile"):
            return obj.center_profile.id
        return None
