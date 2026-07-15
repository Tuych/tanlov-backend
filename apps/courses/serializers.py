from django.core.validators import MaxLengthValidator
from rest_framework import serializers
from django.contrib.auth import get_user_model
from apps.common.utils import (
    ContactNormalizer,
    compress_image,
    validate_r2_video_deep_check,
)

from apps.courses.models import Course
from apps.common.models import Region, District
from apps.teachers.models import TeacherProfile
from apps.centers.models import CenterTeacher
from apps.courses.models import CourseReview
from apps.common.validators import (
    validate_no_html,
    ContactValidator,
    FileSizeValidator,
    validate_image_content,
    FileExtensionValidator,
)

User = get_user_model()


class CourseCreateSerializer(serializers.ModelSerializer):
    """
    Kurs yaratish uchun Serializer.
    Validatsiya va ma'lumotlarni qabul qilish uchun javobgar.
    """

    image = serializers.ImageField(
        write_only=True,
        required=True,
        validators=[
            FileSizeValidator(5),
            FileExtensionValidator(["jpg", "jpeg", "png", "webp"]),
            validate_image_content,
        ],
    )

    title = serializers.CharField(
        validators=[validate_no_html, MaxLengthValidator(255)],
        required=True,
        error_messages={
            "blank": "Bakend:Kurs nomi bo'sh bo'lishi mumkin emas.",
            "max_length": "Kurs nomi 255 ta belgidan oshmasligi kerak.",
        },
    )

    description = serializers.CharField(
        required=False,
        allow_blank=True,
        validators=[validate_no_html, MaxLengthValidator(10000)],
        error_messages={
            "max_length": "Bakend:Batafsil ma'lumot 10,000 ta belgidan oshmasligi kerak."
        },
    )

    address = serializers.CharField(
        required=False,
        allow_blank=True,
        validators=[validate_no_html, MaxLengthValidator(500)],
        error_messages={
            "max_length": "Bakend:Address 500 ta belgidan oshmasligi kerak."
        },
    )
    video_path = serializers.CharField(
        write_only=True, required=True, help_text="R2 dagi video manzili (key)"
    )

    language = serializers.ListField(
        child=serializers.ChoiceField(choices=Course.Language.choices),
        required=True,
        write_only=True,
        allow_empty=False,
        error_messages={
            "empty": "Backend Tekshiruvi:Kamida bitta til tanlanishi shart."
        },
        help_text="Tillarni tanlang: ['uz', 'ru']",
    )

    phone = serializers.CharField(
        write_only=True, required=False, allow_blank=True, help_text="+998901234567"
    )
    telegram = serializers.CharField(write_only=True, required=False, allow_blank=True)
    instagram = serializers.CharField(write_only=True, required=False, allow_blank=True)
    whatsapp = serializers.CharField(write_only=True, required=False, allow_blank=True)
    linkedin = serializers.CharField(write_only=True, required=False, allow_blank=True)
    website = serializers.CharField(write_only=True, required=False, allow_blank=True)

    tags = serializers.ListField(
        child=serializers.CharField(
            max_length=100, validators=[validate_no_html]
        ),  # Tag ichida ham html bo'lmasin
        write_only=True,
        required=False,
        allow_empty=True,
    )

    region_ids = serializers.PrimaryKeyRelatedField(
        queryset=Region.objects.all(),
        many=True,
        source="regions",
        write_only=True,
        required=False,
        allow_empty=True,
    )

    district_ids = serializers.PrimaryKeyRelatedField(
        queryset=District.objects.all(),
        many=True,
        source="districts",
        write_only=True,
        required=False,
        allow_empty=True,
    )

    mentor_ids = serializers.ListField(
        child=serializers.IntegerField(),
        write_only=True,
        required=False,
        allow_empty=True,
        help_text="O'qituvchilar ID ro'yxati (Faqat Markazlar uchun)",
    )

    class Meta:
        model = Course
        fields = [
            "title",
            "description",
            "price",
            "language",
            "location_type",
            "listing_type",
            "image",
            "video_path",
            "address",
            "language",
            "tags",
            "region_ids",
            "district_ids",
            "mentor_ids",
            "phone",
            "telegram",
            "instagram",
            "whatsapp",
            "linkedin",
            "website",
        ]

    def validate_phone(self, value):
        """
        1. Formatlash: 901234567 -> +998901234567
        2. Tekshirish: Regex +998...
        """
        normalized = ContactNormalizer.normalize_phone(value)
        if not normalized:
            return None

        ContactValidator.phone(normalized)

        return normalized

    def validate_telegram(self, value):
        """
        Input: @username, t.me/username yoki t.me/+HASH (yopiq kanal)
        Output: https://t.me/username yoki https://t.me/+HASH
        """
        normalized = ContactNormalizer.normalize_telegram(value)
        if normalized:
            ContactValidator.telegram(normalized)
        return normalized

    def validate_instagram(self, value):
        """
        Input: username
        Output: https://instagram.com/username
        """
        normalized = ContactNormalizer.normalize_social_link(value, "instagram.com/")
        if normalized:
            ContactValidator.instagram(normalized)
        return normalized

    def validate_whatsapp(self, value):
        """
        Input: +7 900 ... yoki 998 ...
        Output: +7900... (Xalqaro format)
        """
        normalized = ContactNormalizer.normalize_international_phone(value)
        if normalized:
            ContactValidator.whatsapp(normalized)
        return normalized

    def validate_linkedin(self, value):
        """
        Input: username
        Output: https://linkedin.com/in/username
        """
        normalized = ContactNormalizer.normalize_social_link(value, "linkedin.com/in/")
        if normalized:
            ContactValidator.linkedin(normalized)
        return normalized

    def validate_website(self, value):
        """
        Input: mysite.uz
        Output: https://mysite.uz
        """
        normalized = ContactNormalizer.normalize_website(value)
        if normalized:
            ContactValidator.website(normalized)
        return normalized

    def validate_language(self, value):
        """
        Tillarni unikal qilish (Masalan: ['uz', 'uz'] -> ['uz'])
        """
        if value:
            return list(set(value))
        return value

    def validate_image(self, value):
        """
        Bu yerda rasm 5MB dan kichikligi validatorlar tomonidan tekshirib bo'lingan bo'ladi.
        Biz endi uni yanada kichraytiramiz (WebP formatga va 1MB dan kamroqqa).
        """
        if not value:
            return value

        try:
            compressed_file = compress_image(value)
            return compressed_file
        except Exception as e:
            print(f"Rasm siqishda xatolik: {e}")
            return value

    def validate_video_path(self, value):
        if not value.startswith("courses/videos/"):
            raise serializers.ValidationError("Noto'g'ri fayl manzili.")

        validate_r2_video_deep_check(value)

        return value

    def to_internal_value(self, data):
        """
        [Pickle Error Fix]: FormData dagi fayllarga teginmasdan xavfsiz tozalash logikasi.
        """
        is_query_dict = hasattr(data, "_mutable")
        if is_query_dict:
            old_mutable = data._mutable
            data._mutable = True

        if "price" in data:
            price_val = data.get("price")
            if price_val in ["", "null", "None", None]:
                data["price"] = None

        array_fields = [
            "tags",
            "region_ids",
            "district_ids",
            "mentor_ids",
            "language_ids",
        ]
        for field in array_fields:
            if field in data:
                val = data.get(field)
                val_list = data.getlist(field) if hasattr(data, "getlist") else [val]

                if val in ["", "null", None] or val_list == [""]:
                    if hasattr(data, "setlist"):
                        data.setlist(field, [])
                    else:
                        data[field] = []

        if is_query_dict:
            data._mutable = old_mutable

        return super().to_internal_value(data)

    def validate(self, attrs):
        """
        Biznes qoidalarini tekshirish:
        1. Tumanlar tanlangan viloyatga tegishlimi?
        2. Markaz tanlagan mentorlar haqiqatdan ham unga tegishlimi?
        """
        request = self.context.get("request")
        user = request.user

        regions = attrs.get("regions", [])
        districts = attrs.get("districts", [])

        if regions and districts:
            region_ids_set = {r.id for r in regions}
            for district in districts:
                if district.region_id not in region_ids_set:
                    raise serializers.ValidationError(
                        {
                            "district_ids": f"Tanlangan '{district.name}' tumani ko'rsatilgan viloyatlar ro'yxatida yo'q."
                        }
                    )

        contact_keys = [
            "phone",
            "telegram",
            "instagram",
            "whatsapp",
            "linkedin",
            "website",
        ]
        has_contact = False

        for key in contact_keys:
            if attrs.get(key):
                has_contact = True
                break

        if not has_contact:
            raise serializers.ValidationError(
                {
                    "non_field_errors": "Backend Tekshiruvi:Siz kamida bitta aloqa vositasini (Telefon, Telegram, Instagram va h.k) kiritishingiz shart."
                }
            )

        mentor_ids = attrs.get("mentor_ids", [])

        if user.role == User.Role.CENTER:
            if mentor_ids:
                if len(mentor_ids) > 3:
                    raise serializers.ValidationError(
                        {
                            "mentor_ids": "Siz bitta kursga ko'pi bilan 3 ta o'qituvchi biriktira olasiz."
                        }
                    )

                requested_ids = set(mentor_ids)
                valid_mentors_count = CenterTeacher.objects.filter(
                    center__user=user, teacher_id__in=requested_ids, is_active=True
                ).count()

                if valid_mentors_count != len(requested_ids):
                    raise serializers.ValidationError(
                        {
                            "mentor_ids": "Siz faqat o'zingizga biriktirilgan va faol o'qituvchilarni tanlashingiz mumkin."
                        }
                    )

        elif user.role == User.Role.TEACHER:
            if "mentor_ids" in attrs:
                del attrs["mentor_ids"]

        return attrs


class CourseUpdateSerializer(CourseCreateSerializer):
    """
    Kursni tahrirlash uchun serializer.
    CourseCreateSerializer dan barcha kuchli validatsiyalarni (XSS, R2, Regex) meros oladi.
    """

    price = serializers.DecimalField(
        max_digits=12, decimal_places=0, required=False, allow_null=True
    )

    image = serializers.ImageField(
        required=False,
        validators=[
            FileSizeValidator(5),
            FileExtensionValidator(["jpg", "jpeg", "png", "webp"]),
            validate_image_content,
        ],
    )

    video_path = serializers.CharField(
        write_only=True,
        required=False,
        help_text="R2 dagi yangi video manzili (agar o'zgarsa)",
    )

    video = serializers.FileField(read_only=True)

    class Meta(CourseCreateSerializer.Meta):
        read_only_fields = ["slug", "author", "created_at", "status"]
        fields = CourseCreateSerializer.Meta.fields + ["video", "image"]

    def validate_image(self, value):
        if value in [None, "", False]:
            raise serializers.ValidationError(
                "Backend tekshiruvi: Kurs rasmini o'chirib tashlash mumkin emas. Kamida bitta rasm bo'lishi shart."
            )

        return super().validate_image(value)

    def validate_video_path(self, value):
        if not value or value.strip() == "":
            raise serializers.ValidationError(
                "Backend tekshiruvi: Promo videoni o'chirib tashlash mumkin emas. U kurs reklamasi uchun shart."
            )

        return super().validate_video_path(value)

    def validate(self, attrs):
        """
        Tahrirlashda umumiy qoidalarni qo'llash.
        """
        # Parent validatsiyani chaqiramiz
        attrs = super().validate(attrs)

        array_fields = ["tags", "region_ids", "district_ids", "mentor_ids"]

        for field in array_fields:
            if field not in attrs and field in self.initial_data:
                raw_val = (
                    self.initial_data.getlist(field)
                    if hasattr(self.initial_data, "getlist")
                    else self.initial_data.get(field)
                )

                if raw_val in ["", "null", None, [], [""]]:
                    attrs[field] = []  # Bo'sh massiv qilib tiklaymiz

        return attrs

    def to_representation(self, instance):
        """
        GET so'rovi (Tahrirlash oynasini ochganda) uchun ma'lumotlarni chiroyli formatda qaytarish.
        """
        ret = super().to_representation(instance)

        ret["tags"] = [tag.name for tag in instance.tags.all()]

        ret["region_ids"] = [region.id for region in instance.regions.all()]
        ret["district_ids"] = [district.id for district in instance.districts.all()]

        ret["mentor_ids"] = [mentor.id for mentor in instance.mentors.all()]
        ret["language"] = instance.language if instance.language else []

        contacts_map = {c["type"]: c["value"] for c in instance.contacts}
        ret["phone"] = contacts_map.get("phone", "")
        ret["telegram"] = contacts_map.get("telegram", "")
        ret["instagram"] = contacts_map.get("instagram", "")
        ret["whatsapp"] = contacts_map.get("whatsapp", "")
        ret["linkedin"] = contacts_map.get("linkedin", "")
        ret["website"] = contacts_map.get("website", "")

        return ret


class CourseDetailMentorSerializer(serializers.ModelSerializer):
    """Faqat kerakli mentor ma'lumotlari"""

    full_name = serializers.CharField(source="user.full_name", read_only=True)

    class Meta:
        model = TeacherProfile
        fields = ["id", "full_name", "title", "avatar"]


class CourseDetailAuthorSerializer(serializers.ModelSerializer):
    """
    Kurs muallifi Markaz yoki O'qituvchi ekanligini ajratib,
    tegishli Profil ID si va logotipini/rasmini olib beruvchi aqlli serializer.
    """

    profile_id = serializers.SerializerMethodField()
    name = serializers.CharField(source="full_name")
    avatar = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "profile_id", "name", "role", "avatar"]

    def get_profile_id(self, obj):
        if obj.role == User.Role.CENTER and hasattr(obj, "center_profile"):
            return obj.center_profile.id
        if obj.role == User.Role.TEACHER and hasattr(obj, "teacher_profile"):
            return obj.teacher_profile.id
        return None

    def get_avatar(self, obj):
        request = self.context.get("request")
        avatar_url = None

        if (
            obj.role == User.Role.CENTER
            and hasattr(obj, "center_profile")
            and obj.center_profile.logo
        ):
            avatar_url = obj.center_profile.logo.url
        elif (
            obj.role == User.Role.TEACHER
            and hasattr(obj, "teacher_profile")
            and obj.teacher_profile.avatar
        ):
            avatar_url = obj.teacher_profile.avatar.url

        if avatar_url and request:
            return request.build_absolute_uri(avatar_url)
        return avatar_url


class CourseDetailSerializer(serializers.ModelSerializer):
    author = CourseDetailAuthorSerializer(read_only=True)
    mentors = CourseDetailMentorSerializer(many=True, read_only=True)
    tags = serializers.StringRelatedField(many=True, read_only=True)
    regions = serializers.StringRelatedField(many=True, read_only=True)
    districts = serializers.StringRelatedField(many=True, read_only=True)

    contacts_display = serializers.SerializerMethodField(read_only=True)
    language_display = serializers.SerializerMethodField(read_only=True)
    location_type_display = serializers.CharField(
        source="get_location_type_display", read_only=True
    )
    is_liked = serializers.SerializerMethodField(read_only=True)
    is_favorited = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Course
        fields = [
            "id",
            "slug",
            "title",
            "description",
            "price",
            "language",
            "language_display",
            "image",
            "video",
            "location_type",
            "location_type_display",
            "listing_type",
            "view_count",
            "like_count",
            "comment_count",
            "author",
            "mentors",
            "tags",
            "regions",
            "districts",
            "address",
            "contacts_display",
            "created_at",
            "updated_at",
            "is_liked",
            "is_favorited",
        ]

    def get_is_liked(self, obj):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            return obj.likes.filter(user=request.user).exists()
        return False

    def get_is_favorited(self, obj):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            if request.user.role == request.user.Role.STUDENT:
                return obj.favorited_by.filter(user=request.user).exists()
        return False

    def get_contacts_display(self, obj):
        """JSON kontaktlarni dict formatiga o'tkazish"""
        contacts_dict = {}
        for contact in obj.contacts:
            contacts_dict[contact["type"]] = contact["value"]
        return contacts_dict

    def get_language_display(self, obj):
        """Tillarni o'qilishi qulay holatga keltirish (masalan: ['O'zbek', 'Ingliz'])"""
        if not obj.language:
            return []
        choices_dict = dict(Course.Language.choices)
        return [str(choices_dict.get(code, code)) for code in obj.language]


class ReviewAuthorSerializer(serializers.ModelSerializer):
    """Izoh yozgan userning faqat kerakli ma'lumotlarini qaytaradi"""

    profile_id = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "full_name", "role", "profile_id"]

    def get_profile_id(self, obj):
        if obj.role == User.Role.STUDENT and hasattr(obj, "student_profile"):
            return obj.student_profile.id
        elif obj.role == User.Role.TEACHER and hasattr(obj, "teacher_profile"):
            return obj.teacher_profile.id
        elif obj.role == User.Role.CENTER and hasattr(obj, "center_profile"):
            return obj.center_profile.id
        return None


class CourseReviewListSerializer(serializers.ModelSerializer):
    user = ReviewAuthorSerializer(read_only=True)
    replies = serializers.SerializerMethodField()

    class Meta:
        model = CourseReview
        fields = ["id", "user", "comment", "parent", "replies", "created_at"]

    def get_replies(self, obj):
        # Bazaga so'rov yubormasdan, View da tayyorlab berilgan "prefetched" datani olamiz
        if hasattr(obj, "prefetched_active_replies"):
            replies = obj.prefetched_active_replies
        else:
            # Agar tasodifan prefetch ishlatilmagan bo'lsa (Fallback himoyasi)
            replies = (
                obj.replies.filter(is_active=True)
                .select_related("user")
                .order_by("created_at")
            )

        if replies:
            # Serializer ichiga list of objects uzatamiz
            return CourseReviewListSerializer(
                replies, many=True, context=self.context
            ).data
        return []


class CourseReviewCreateSerializer(serializers.ModelSerializer):
    comment = serializers.CharField(
        validators=[
            validate_no_html,
            MaxLengthValidator(
                500,
                message="Backend tekshiruvi: Izoh uzunligi 500 ta belgidan oshmasligi kerak.",
            ),
        ]
    )

    class Meta:
        model = CourseReview
        fields = ["comment", "parent"]
