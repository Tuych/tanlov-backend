from rest_framework import serializers
from django.db import transaction
from django.contrib.auth import get_user_model
from apps.common.models import Region, District
from apps.teachers.models import TeacherProfile, TeacherDocument
from apps.courses.models import Course
from django.core.validators import MaxLengthValidator
import logging
from apps.common.validators import (
    ContactValidator,
    validate_no_html,
    FileSizeValidator,
    FileExtensionValidator,
    validate_image_content,
)
import re
from apps.common.utils import ContactNormalizer, compress_image

User = get_user_model()
logger = logging.getLogger(__name__)


class TeacherDocumentSerializer(serializers.ModelSerializer):
    title = serializers.CharField(
        max_length=100,
        validators=[validate_no_html],
        error_messages={
            "max_length": "Backend tekshiruvi: Hujjat nomi 100 ta belgidan oshmasligi kerak."
        },
    )

    file = serializers.FileField(
        validators=[
            FileSizeValidator(10),  # Fayl 10MB dan oshmasligi kerak
            FileExtensionValidator(
                ["pdf", "doc", "docx", "jpg", "jpeg", "png", "webp"]
            ),
        ],
        error_messages={
            "empty": "Hujjat yuklanishi shart.",
            "invalid": "Noto'g'ri fayl formati.",
        },
    )

    class Meta:
        model = TeacherDocument
        fields = [
            "id",
            "file",
            "document_type",
            "title",
            "status",
            "rejection_reason",
            "created_at",
        ]
        read_only_fields = ["status", "rejection_reason", "created_at"]


class TeacherProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(
        source="user.full_name", max_length=255, validators=[validate_no_html]
    )
    email = serializers.EmailField(source="user.email")
    phone = serializers.CharField(
        source="user.phone", required=False, allow_null=True, allow_blank=True
    )

    documents = TeacherDocumentSerializer(many=True, read_only=True)

    telegram = serializers.CharField(required=False, allow_blank=True, write_only=True)
    instagram = serializers.CharField(
        required=False,
        allow_blank=True,
        write_only=True,
    )
    linkedin = serializers.CharField(required=False, allow_blank=True, write_only=True)
    website = serializers.CharField(required=False, allow_blank=True, write_only=True)
    whatsapp = serializers.CharField(required=False, allow_blank=True, write_only=True)
    facebook = serializers.CharField(
        required=False,
        allow_blank=True,
        write_only=True,
    )
    youtube = serializers.CharField(required=False, allow_blank=True, write_only=True)

    contacts_display = serializers.SerializerMethodField(read_only=True)
    region_id = serializers.PrimaryKeyRelatedField(
        queryset=Region.objects.all(),
        source="region",
        write_only=True,
        required=False,
        allow_null=True,
    )
    district_id = serializers.PrimaryKeyRelatedField(
        queryset=District.objects.all(),
        source="district",
        write_only=True,
        required=False,
        allow_null=True,
    )
    region = serializers.SerializerMethodField(read_only=True)
    district = serializers.SerializerMethodField(read_only=True)

    title = serializers.CharField(
        required=False, allow_blank=True, max_length=255, validators=[validate_no_html]
    )
    bio = serializers.CharField(
        required=False,
        allow_blank=True,
        validators=[
            validate_no_html,
            MaxLengthValidator(5000, message="Bio 5000 ta belgidan oshmasligi kerak."),
        ],
    )
    address = serializers.CharField(
        required=False, max_length=500, allow_blank=True, validators=[validate_no_html]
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

    class Meta:
        model = TeacherProfile
        fields = [
            "id",
            "full_name",
            "email",
            "phone",
            "avatar",
            "title",
            "bio",
            "experience_years",
            "is_verified",
            "documents",
            "contacts_display",
            "telegram",
            "instagram",
            "linkedin",
            "website",
            "whatsapp",
            "youtube",
            "facebook",
            "region",
            "region_id",
            "district",
            "district_id",
            "address",
        ]
        read_only_fields = ["is_verified", "documents"]

    def get_region(self, obj):
        return {"id": obj.region.id, "name": obj.region.name} if obj.region else None

    def get_district(self, obj):
        return (
            {"id": obj.district.id, "name": obj.district.name} if obj.district else None
        )

    def get_contacts_display(self, obj):
        """StudentSerializer kabi kontaktlarni object (dict) qilib qaytaradi"""
        contacts_dict = {}
        for contact in obj.contacts:
            contacts_dict[contact["type"]] = contact["value"]
        return contacts_dict

    def validate_avatar(self, value):
        """
        Profil rasmini siqish. Bu metod serializer.is_valid() ishlaganda
        hamma asosiy validatorlardan (5MB, format) o'tib bo'lgach ishga tushadi.
        """
        if not value:
            return value

        try:
            compressed_file = compress_image(value)
            return compressed_file
        except Exception as e:
            logger.error(
                f"Teacher logo compression failed for file {value.name}: {str(e)}"
            )
            return value

    def validate_email(self, value):
        """Email band emasligini tekshirish"""
        user = self.context["request"].user
        value = value.lower().strip()
        if User.objects.exclude(id=user.id).filter(email=value).exists():
            raise serializers.ValidationError("Bu email manzili band")
        return value

    def validate_phone(self, value):
        """
        1. Formatlash (+998...)
        2. Validatsiya (Raqam to'g'rimi?)
        3. Unikal ekanligini tekshirish (Bazada bormi?)
        """
        normalized = ContactNormalizer.normalize_phone(value)

        if not normalized:
            return None

        ContactValidator.phone(normalized)

        request = self.context.get("request")
        if request and request.user:
            phone_exists = (
                User.objects.filter(phone=normalized)
                .exclude(id=request.user.id)
                .exists()
            )

            if phone_exists:
                raise serializers.ValidationError(
                    "Ushbu telefon raqam boshqa foydalanuvchi tomonidan band qilingan. Iltimos, boshqa raqam kiriting."
                )

        return normalized

    def validate_telegram(self, value):
        """
        User: @begzod_dev        ->  Backend: https://t.me/begzod_dev
        User: t.me/+AGhVfW...    ->  Backend: https://t.me/+AGhVfW... (yopiq kanal)
        """
        # 1. Formatlash
        normalized = ContactNormalizer.normalize_telegram(value)
        # 2. Tekshirish
        if normalized:
            ContactValidator.telegram(normalized)
        return normalized

    def validate_instagram(self, value):
        """
        User: my_life_style  ->  Backend: https://instagram.com/my_life_style
        """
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
        """
        WhatsApp xalqaro bo'lishi mumkin (+7, +1, +998)
        """
        normalized = ContactNormalizer.normalize_international_phone(value)

        if normalized:
            ContactValidator.whatsapp(normalized)

        return normalized

    def validate_facebook(self, value):
        """
        User: "fb.com/ali" yoki "ali.vali" -> Backend: "https://facebook.com/ali.vali"
        """
        value = value.replace("fb.com", "facebook.com")

        normalized = ContactNormalizer.normalize_social_link(value, "facebook.com/")

        if normalized:
            ContactValidator.facebook(normalized)

        return normalized

    def validate_website(self, value):
        normalized = ContactNormalizer.normalize_website(value)
        if normalized:
            ContactValidator.website(normalized)
        return normalized

    def validate_youtube(self, value):
        normalized = ContactNormalizer.normalize_youtube(value)
        if normalized:
            ContactValidator.youtube(normalized)
        return normalized

    def to_representation(self, instance):
        """GET zaprosda write_only fieldlarni to'ldirib berish"""
        ret = super().to_representation(instance)
        contacts_map = {c["type"]: c["value"] for c in instance.contacts}
        ret["telegram"] = contacts_map.get("telegram", "")
        ret["instagram"] = contacts_map.get("instagram", "")
        ret["linkedin"] = contacts_map.get("linkedin", "")
        ret["whatsapp"] = contacts_map.get("whatsapp", "")
        ret["facebook"] = contacts_map.get("facebook", "")
        ret["website"] = contacts_map.get("website", "")
        ret["youtube"] = contacts_map.get("youtube", "")
        return ret


class TeacherCourseListSerializer(serializers.ModelSerializer):
    """
    O'qituvchi dashboardi uchun kurslar ro'yxati.
    Og'ir maydonlar (video, description, mentors) olib tashlangan.
    """

    status_display = serializers.CharField(source="get_status_display", read_only=True)
    location_type_display = serializers.CharField(
        source="get_location_type_display", read_only=True
    )

    class Meta:
        model = Course
        fields = [
            "id",
            "slug",
            "title",
            "image",
            "price",
            "view_count",
            "like_count",
            "comment_count",
            "created_at",
            "status",
            "status_display",
            "location_type",
            "location_type_display",
            "language",
        ]


class TeacherPublicCourseSerializer(serializers.ModelSerializer):
    """
    Public sahifa uchun kurslar.
    [cite_start]'video' va boshqa og'ir maydonlar olib tashlangan[cite: 177].
    """

    location_type_display = serializers.CharField(
        source="get_location_type_display", read_only=True
    )
    language = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = [
            "id",
            "title",
            "slug",
            "image",
            "price",
            "view_count",
            "like_count",
            "comment_count",
            "location_type",
            "location_type_display",
            "language",
            "created_at",
        ]

    def get_language(self, obj):
        if not obj.language:
            return None
        choices_dict = dict(Course.Language.choices)
        return ", ".join([str(choices_dict.get(code, code)) for code in obj.language])


class TeacherPublicProfileSerializer(serializers.ModelSerializer):
    """
    O'qituvchi haqida to'liq ma'lumot.
    """

    user_id = serializers.IntegerField(source="user.id", read_only=True)
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    role = serializers.CharField(source="user.role", read_only=True)

    contacts = serializers.SerializerMethodField()

    documents = serializers.SerializerMethodField()

    region = serializers.CharField(source="region.name", read_only=True)
    district = serializers.CharField(source="district.name", read_only=True)

    class Meta:
        model = TeacherProfile
        fields = [
            "id",
            "user_id",
            "full_name",
            "role",
            "title",
            "bio",
            "experience_years",
            "avatar",
            "contacts",
            "documents",
            "is_verified",
            "region",
            "district",
            "address",
        ]

    def get_contacts(self, obj):
        """
        Kontaktlarni ro'yxatdan -> obyektga aylantirish.
        Frontendga: { "telegram": "@username", "phone": "+998..." } shaklida boradi.
        """
        contacts_dict = {}
        if obj.user.phone:
            contacts_dict["phone"] = obj.user.phone

        for contact in obj.contacts:
            if contact.get("value"):
                contacts_dict[contact["type"]] = contact["value"]
        return contacts_dict

    def get_documents(self, obj):
        """
        Faqat kerakli hujjat maydonlarini qaytarish.
        """
        docs = obj.documents.all()
        return [
            {
                "id": d.id,
                "title": d.title,
                "file": d.file.url if d.file else None,
                "type": d.document_type,
            }
            for d in docs  # if d.status == 'approved' (Kelajakda Faqat tasdiqlangan hujjatlar Kursatiladi)
        ]
