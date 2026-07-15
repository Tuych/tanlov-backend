from rest_framework import serializers
from django.contrib.auth import get_user_model
from apps.students.models import StudentProfile
from django.core.validators import MaxLengthValidator
from apps.common.utils import ContactNormalizer, compress_image
from apps.courses.models import Course
from apps.common.validators import (
    validate_no_html,
    ContactValidator,
    FileSizeValidator,
    FileExtensionValidator,
    validate_image_content,
)
import logging

User = get_user_model()

logger = logging.getLogger(__name__)


class StudentProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(
        source="user.full_name",
        validators=[
            validate_no_html,
            MaxLengthValidator(
                100,
                message="Backend tekshiruvi: F.I.SH 100 ta belgidan oshmasligi kerak.",
            ),
        ],
    )
    email = serializers.EmailField(source="user.email")
    phone = serializers.CharField(
        source="user.phone", required=False, allow_null=True, allow_blank=True
    )
    bio = serializers.CharField(
        required=False,
        allow_blank=True,
        validators=[
            validate_no_html,
            MaxLengthValidator(
                1000,
                message="Backend tekshiruvi: Bio 1000 ta belgidan oshmasligi kerak.",
            ),
        ],
    )
    avatar = serializers.ImageField(
        required=False,
        allow_null=True,
        validators=[
            FileSizeValidator(5),
            FileExtensionValidator(["jpg", "jpeg", "png", "webp"]),
            validate_image_content,
        ],
    )
    delete_avatar = serializers.BooleanField(
        write_only=True, required=False, default=False
    )

    telegram = serializers.CharField(required=False, allow_blank=True, write_only=True)
    instagram = serializers.CharField(required=False, allow_blank=True, write_only=True)
    linkedin = serializers.CharField(required=False, allow_blank=True, write_only=True)
    whatsapp = serializers.CharField(required=False, allow_blank=True, write_only=True)
    facebook = serializers.CharField(required=False, allow_blank=True, write_only=True)

    contacts_display = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = StudentProfile
        fields = [
            "id",
            "full_name",
            "email",
            "phone",
            "avatar",
            "delete_avatar",
            "bio",
            "birth_date",
            "telegram",
            "instagram",
            "linkedin",
            "whatsapp",
            "facebook",
            "contacts_display",
        ]

    def validate_avatar(self, value):
        """Avatarni RAM'da WebP formatga siqish"""
        if not value:
            return value
        try:
            return compress_image(value)
        except Exception as e:
            logger.error(
                f"Student avatarini siqishda xatolik. avatar: {value.name}, xatolik: {e}"
            )
            return value

    def validate_email(self, value):
        """Email o'zgarayotganda unikallikni tekshirish"""
        user = self.context["request"].user
        value = value.lower().strip()
        if User.objects.exclude(id=user.id).filter(email=value).exists():
            raise serializers.ValidationError(
                "Backend tekshiruvi: Bu email manzili allaqachon band."
            )
        return value

    def validate_phone(self, value):
        """Telefonni formatlash va unikalligini tekshirish"""
        normalized = ContactNormalizer.normalize_phone(value)
        if not normalized:
            return None

        ContactValidator.phone(normalized)
        user = self.context["request"].user

        if User.objects.exclude(id=user.id).filter(phone=normalized).exists():
            raise serializers.ValidationError(
                "Backend tekshiruvi: Ushbu telefon raqam boshqa foydalanuvchi tomonidan band qilingan."
            )
        return normalized

    def validate_telegram(self, value):
        # Username ham, yopiq kanal taklif havolasi (t.me/+HASH) ham qabul qilinadi
        normalized = ContactNormalizer.normalize_telegram(value)
        if normalized:
            ContactValidator.telegram(normalized)
        return normalized

    def validate_instagram(self, value):
        normalized = ContactNormalizer.normalize_social_link(value, "instagram.com/")
        if normalized:
            ContactValidator.instagram(normalized)
        return normalized

    def validate_linkedin(self, value):
        normalized = ContactNormalizer.normalize_social_link(value, "linkedin.com/in/")
        if normalized:
            ContactValidator.linkedin(normalized)
        return normalized

    def validate_whatsapp(self, value):
        normalized = ContactNormalizer.normalize_international_phone(value)
        if normalized:
            ContactValidator.whatsapp(normalized)
        return normalized

    def validate_facebook(self, value):
        value = value.replace("fb.com", "facebook.com")
        normalized = ContactNormalizer.normalize_social_link(value, "facebook.com/")
        if normalized:
            ContactValidator.facebook(normalized)
        return normalized

    def get_contacts_display(self, obj):
        contacts_dict = {}
        for contact in obj.contacts:
            contacts_dict[contact["type"]] = contact["value"]
        return contacts_dict

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        contacts_map = {c["type"]: c["value"] for c in instance.contacts}
        ret["telegram"] = contacts_map.get("telegram", "")
        ret["instagram"] = contacts_map.get("instagram", "")
        ret["linkedin"] = contacts_map.get("linkedin", "")
        ret["whatsapp"] = contacts_map.get("whatsapp", "")
        ret["facebook"] = contacts_map.get("facebook", "")
        return ret


class StudentPublicProfileSerializer(serializers.ModelSerializer):
    """
    Ommaviy ko'rish uchun mo'ljallangan serializer.
    Faqat o'qish uchun (read-only).
    """

    user_id = serializers.IntegerField(source="user.id", read_only=True)
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    role = serializers.CharField(source="user.role", read_only=True)
    phone = serializers.CharField(source="user.phone", read_only=True)

    # Contactlarni "list" emas, "dictionary" (object) qilib qaytaramiz (Frontendga oson bo'lishi uchun)
    contacts = serializers.SerializerMethodField()

    class Meta:
        model = StudentProfile
        fields = [
            "id",
            "user_id",
            "full_name",
            "role",
            "avatar",
            "bio",
            "birth_date",
            "phone",
            "contacts",
        ]
        read_only_fields = fields  # Hammasi faqat o'qish uchun

    def get_contacts(self, obj):
        """
        Contactlarni [{type: 'telegram', value: '...'}, ...] ko'rinishidan
        {'telegram': '...', 'instagram': '...'} ko'rinishiga o'tkazish.
        """
        contacts_dict = {}
        for contact in obj.contacts:
            # Agar value bo'sh bo'lmasa, uni natijaga qo'shamiz
            if contact.get("value"):
                contacts_dict[contact["type"]] = contact["value"]
        return contacts_dict


class StudentFavoriteCourseSerializer(serializers.ModelSerializer):
    """
    Talabaning saqlangan kurslari uchun yengil serializer.
    Og'ir maydonlar va JOIN'larsiz ishlaydi.
    """

    location_type_display = serializers.CharField(
        source="get_location_type_display", read_only=True
    )

    language_display = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Course
        fields = [
            "id",
            "slug",
            "title",
            "image",
            "price",
            "location_type",
            "location_type_display",
            "language",
            "language_display",
            "view_count",
            "comment_count",
            "like_count",
            "created_at",
        ]

    def get_language_display(self, obj):
        if not obj.language:
            return []
        choices_dict = dict(Course.Language.choices)
        return [str(choices_dict.get(code, code)) for code in obj.language]
