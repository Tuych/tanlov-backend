from rest_framework import serializers
from django.core.validators import MaxLengthValidator
from django.contrib.auth import get_user_model
from apps.common.models import Region, District
from apps.centers.models import CenterProfile, CenterDocument, CenterTeacher
from apps.common.utils import ContactNormalizer, compress_image
from apps.teachers.models import TeacherProfile
from apps.courses.models import Course
import logging
from apps.common.validators import (
    ContactValidator,
    validate_no_html,
    FileSizeValidator,
    FileExtensionValidator,
    validate_image_content,
)

User = get_user_model()
logger = logging.getLogger(__name__)


class CenterTeacherSimpleSerializer(serializers.ModelSerializer):
    """Markazga tegishli o'qituvchilar ro'yxati uchun serializer"""

    id = serializers.IntegerField(source="teacher.id")
    full_name = serializers.CharField(source="teacher.user.full_name")
    title = serializers.CharField(source="teacher.title", allow_null=True)
    avatar = serializers.ImageField(source="teacher.avatar", read_only=True)

    class Meta:
        model = CenterTeacher
        fields = ["id", "full_name", "subject", "avatar", "title"]


class CenterDocumentSerializer(serializers.ModelSerializer):
    title = serializers.CharField(
        validators=[
            validate_no_html,
            MaxLengthValidator(
                100,
                message="Backend tekshiruvi: Hujjat nomi 100 ta belgidan oshmasligi kerak.",
            ),
        ]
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
        model = CenterDocument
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


class CenterProfileSerializer(serializers.ModelSerializer):
    name = serializers.CharField(
        source="user.full_name",
        validators=[
            validate_no_html,
            MaxLengthValidator(
                255,
                message="Backend tekshiruvi: Markaz nomi 255 ta belgidan oshmasligi kerak.",
            ),
        ],
    )
    email = serializers.EmailField(source="user.email")
    phone = serializers.CharField(
        source="user.phone", required=False, allow_null=True, allow_blank=True
    )

    documents = CenterDocumentSerializer(many=True, read_only=True)

    telegram = serializers.CharField(required=False, allow_blank=True, write_only=True)
    instagram = serializers.CharField(required=False, allow_blank=True, write_only=True)
    linkedin = serializers.CharField(required=False, allow_blank=True, write_only=True)
    website = serializers.CharField(required=False, allow_blank=True, write_only=True)
    whatsapp = serializers.CharField(required=False, allow_blank=True, write_only=True)
    facebook = serializers.CharField(required=False, allow_blank=True, write_only=True)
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

    description = serializers.CharField(
        required=False,
        allow_blank=True,
        validators=[
            validate_no_html,
            MaxLengthValidator(
                5000,
                message="Backend tekshiruvi: Markaz haqida ma'lumot 5000 ta belgidan oshmasligi kerak.",
            ),
        ],
    )

    address = serializers.CharField(
        required=False,
        allow_blank=True,
        validators=[
            validate_no_html,
            MaxLengthValidator(
                500,
                message="Backend tekshiruvi: Manzil 500 ta belgidan oshmasligi kerak.",
            ),
        ],
    )

    logo = serializers.ImageField(
        required=False,
        allow_null=True,
        validators=[
            FileSizeValidator(5),
            FileExtensionValidator(["jpg", "jpeg", "png", "webp"]),
            validate_image_content,
        ],
    )

    delete_logo = serializers.BooleanField(
        write_only=True, required=False, default=False
    )

    class Meta:
        model = CenterProfile
        fields = [
            "id",
            "name",
            "email",
            "phone",
            "logo",
            "center_type",
            "description",
            "address",
            "is_verified",
            "documents",
            "contacts_display",
            "telegram",
            "instagram",
            "linkedin",
            "website",
            "whatsapp",
            "facebook",
            "youtube",
            "region",
            "region_id",
            "district",
            "district_id",
            "delete_logo",
        ]
        read_only_fields = ["is_verified", "documents", "center_type"]

    def get_region(self, obj):
        return {"id": obj.region.id, "name": obj.region.name} if obj.region else None

    def get_district(self, obj):
        return (
            {"id": obj.district.id, "name": obj.district.name} if obj.district else None
        )

    def get_contacts_display(self, obj):
        contacts_dict = {}
        for contact in obj.contacts:
            contacts_dict[contact["type"]] = contact["value"]
        return contacts_dict

    def validate_logo(self, value):
        """Rasmni WebP formatida siqish (RAM orqali)."""
        if not value:
            return value
        try:
            return compress_image(value)
        except Exception as e:
            logger.error(
                f"Center logo compression failed for file {value.name}: {str(e)}"
            )
            return value

    def validate_email(self, value):
        """Email band emasligini tekshirish."""
        user = self.context["request"].user
        value = value.lower().strip()
        if User.objects.exclude(id=user.id).filter(email=value).exists():
            raise serializers.ValidationError(
                "Backend tekshiruvi:Bu email manzili band."
            )

        return value

    def validate_phone(self, value):
        """Telefon raqamni formatlash va bazada unikalligini tekshirish."""
        normalized = ContactNormalizer.normalize_phone(value)
        if not normalized:
            return None

        ContactValidator.phone(normalized)

        request = self.context.get("request")
        if request and request.user:
            if (
                User.objects.filter(phone=normalized)
                .exclude(id=request.user.id)
                .exists()
            ):
                raise serializers.ValidationError(
                    "Backend tekshiruvi:Ushbu telefon raqam boshqa foydalanuvchi tomonidan band qilingan."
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

    def validate(self, attrs):
        has_contact = False

        if "user" in attrs and "phone" in attrs["user"]:
            if attrs["user"]["phone"]:  # Yangi raqam kiritilgan bo'lsa
                has_contact = True
        elif self.instance and self.instance.user.phone:
            has_contact = True

        if not has_contact:
            social_keys = [
                "telegram",
                "instagram",
                "linkedin",
                "website",
                "whatsapp",
                "facebook",
                "youtube",
            ]

            for key in social_keys:
                if attrs.get(key):
                    has_contact = True
                    break

            if not has_contact and self.instance and self.instance.contacts:
                for contact in self.instance.contacts:
                    c_type = contact["type"]
                    if c_type not in attrs and contact.get("value"):
                        has_contact = True
                        break

        if not has_contact:
            raise serializers.ValidationError(
                {
                    "non_field_errors": "Backend Tekshiruvi: Markaz bilan bog'lanish uchun kamida 1 ta aloqa vositasini (Telefon yoki ijtimoiy tarmoq) kiritish shart."
                }
            )

        return attrs

    def to_representation(self, instance):
        """GET so'rovida contactlarni to'ldirib berish."""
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


class TeacherSearchSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="user.full_name")
    email = serializers.EmailField(source="user.email")

    class Meta:
        model = TeacherProfile
        fields = ["id", "full_name", "email", "title"]


class SendInviteSerializer(serializers.Serializer):
    teacher_id = serializers.IntegerField(help_text="O'qituvchining ID si")
    subject = serializers.CharField(
        required=True,
        allow_blank=False,
        validators=[
            validate_no_html,
            MaxLengthValidator(
                100,
                message="Backend tekshiruvi: Yo'nalish nomi 100 ta belgidan oshmasligi kerak.",
            ),
        ],
        help_text="Masalan: Web dasturlash, Matematika o'qituvchisi",
    )


class VerifyInviteSerializer(serializers.Serializer):
    teacher_id = serializers.IntegerField()
    code = serializers.CharField(
        max_length=6, min_length=6, help_text="O'qituvchi aytgan 6 xonali kod"
    )

    def validate_code(self, value):
        if not value.isdigit():
            raise serializers.ValidationError(
                "Backend tekshiruvi: Tasdiqlash kodi faqat raqamlardan iborat bo'lishi kerak."
            )
        return value


class MentorSimpleSerializer(serializers.ModelSerializer):
    """Kursga biriktirilgan mentorlarni qisqa formatda chiqarish uchun"""

    full_name = serializers.CharField(source="user.full_name", read_only=True)

    class Meta:
        model = TeacherProfile
        fields = ["id", "full_name", "title", "avatar"]


class CenterCourseListSerializer(serializers.ModelSerializer):
    """Markazning o'z kurslari ro'yxati (Og'ir maydonlarsiz)"""

    status_display = serializers.CharField(source="get_status_display", read_only=True)
    location_type_display = serializers.CharField(
        source="get_location_type_display", read_only=True
    )

    mentors = MentorSimpleSerializer(many=True, read_only=True)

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
            "listing_type",
            "mentors",
            "language",
        ]


class TeacherSearchQuerySerializer(serializers.Serializer):
    """Qidiruv so'rovini tekshirish uchun serializer"""

    q = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        validators=[
            validate_no_html,
            MaxLengthValidator(
                50,
                message="Backend tekshiruvi: Qidiruv matni 50 ta belgidan oshmasligi kerak.",
            ),
        ],
    )


class CenterPublicProfileSerializer(serializers.ModelSerializer):
    """
    Markazning ommaviy profili uchun Serializer.
    Faqat o'qish uchun (Read-Only).
    """

    user_id = serializers.IntegerField(source="user.id", read_only=True)
    name = serializers.CharField(source="user.full_name", read_only=True)
    center_type_display = serializers.CharField(
        source="get_center_type_display", read_only=True
    )

    region = serializers.CharField(source="region.name", read_only=True)
    district = serializers.CharField(source="district.name", read_only=True)

    contacts = serializers.SerializerMethodField()
    documents = serializers.SerializerMethodField()

    class Meta:
        model = CenterProfile
        fields = [
            "user_id",
            "id",
            "name",
            "logo",
            "center_type",
            "center_type_display",
            "description",
            "address",
            "region",
            "district",
            "is_verified",
            "contacts",
            "documents",
        ]

    def get_contacts(self, obj):
        """Telefon va ijtimoiy tarmoqlarni bitta JSON obyektga yig'ish"""
        contacts_dict = {}
        if obj.user.phone:
            contacts_dict["phone"] = obj.user.phone

        for contact in obj.contacts:
            if contact.get("value"):
                contacts_dict[contact["type"]] = contact["value"]
        return contacts_dict

    def get_documents(self, obj):
        """N+1 optimizatsiyasi bilan keshlangan hujjatlarni o'qish"""
        docs = obj.documents.all()
        return [
            {
                "id": d.id,
                "title": d.title,
                "file": d.file.url if d.file else None,
                "type": d.document_type,
            }
            for d in docs
        ]
