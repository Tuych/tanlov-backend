from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _
from apps.common.models import TimeStampedModel, WithContactInfo, Region, District
from apps.common.validators import (
    FileSizeValidator,
    FileExtensionValidator,
    validate_image_content,
)
from django.core.validators import MaxLengthValidator

User = settings.AUTH_USER_MODEL


class SearchTag(models.Model):
    """
    Kurslarni qidirish uchun kalit so'zlar (Tags).
    Masalan: #IELTS, #Python, #Matematika
    """

    name = models.CharField(max_length=50, unique=True, db_index=True)

    def __str__(self):
        return self.name

    class Meta:
        db_table = "search_tags"
        verbose_name = _("Kalit so‘z")
        verbose_name_plural = _("Kalit so‘zlar")
        ordering = ["name"]


class Course(TimeStampedModel, WithContactInfo):
    """
    Asosiy Kurs modeli.
    TimeStampedModel -> created_at, updated_at [cite: 17]
    WithContactInfo -> contacts (JSONField)
    """

    class ListingType(models.TextChoices):
        COURSE = "course", _("Kurs reklamasi")
        CENTER_PROMO = "center_promo", _("Markaz reklamasi")

    class Status(models.TextChoices):
        PENDING = "pending", _("Tekshirilmoqda")
        APPROVED = "approved", _("Tasdiqlangan")
        REJECTED = "rejected", _("Rad etilgan")
        ARCHIVED = "archived", _("Arxivlangan (Muddati tugagan)")

    class LocationType(models.TextChoices):
        ONLINE = "online", _("Online")
        OFFLINE = "offline", _("Offline")
        HYBRID = "hybrid", _("Gibrid (Online va Offline)")

    class Language(models.TextChoices):
        UZBEK = "uz", _("O'zbek")
        RUSSIAN = "ru", _("Rus")
        ENGLISH = "en", _("Ingliz")
        OTHER = "other", _("Boshqa")

    title = models.CharField(_("Kurs nomi"), max_length=255, null=False, blank=False)
    listing_type = models.CharField(
        _("E'lon turi"),
        max_length=20,
        choices=ListingType.choices,
        default=ListingType.COURSE,
    )
    # short_description = models.CharField(max_length=250, null=False, blank=False)
    slug = models.SlugField(
        max_length=255, unique=True, blank=True, help_text="URL uchun unikal nom"
    )
    description = models.TextField(
        _("Batafsil ma'lumot"),
        null=True,
        blank=True,
        validators=[
            MaxLengthValidator(
                10000, message=_("Tavsif 10,000 belgidan oshmasligi kerak.")
            )
        ],
    )
    price = models.DecimalField(
        _("Narxi (so'm)"), max_digits=12, decimal_places=0, null=True, blank=True
    )
    tags = models.ManyToManyField(
        SearchTag, related_name="courses", blank=True, verbose_name=_("Kalit so'zlar")
    )
    language = ArrayField(
        models.CharField(max_length=10, choices=Language.choices),
        default=list,
        verbose_name=_("Kurs tillari"),
        help_text=_("Kurs qaysi tillarda olib boriladi? (Bir nechta tanlash mumkin)"),
    )

    image = models.ImageField(
        _("Muqova rasmi"),
        upload_to="courses/image/",
        validators=[
            FileSizeValidator(5),
            FileExtensionValidator(["jpg", "jpeg", "png", "webp"]),
            validate_image_content,
        ],
    )
    video = models.FileField(
        _("Promo video"),
        upload_to="courses/videos/",
        null=True,
        blank=True,
        help_text="Qisqa tanishtiruv videosi(Max 150 mb)",
        validators=[
            FileSizeValidator(150),
            FileExtensionValidator([".mp4", ".mov", ".avi"]),
        ],
    )

    location_type = models.CharField(
        _("O'tish turi"),
        max_length=20,
        choices=LocationType.choices,
        default=LocationType.OFFLINE,
    )
    regions = models.ManyToManyField(
        Region, related_name="courses", verbose_name=_("Viloyatlar"), blank=True
    )

    districts = models.ManyToManyField(
        District, related_name="courses", verbose_name=_("Tuman/Shaharlar"), blank=True
    )
    address = models.CharField(_("Aniq manzil"), max_length=500, blank=True, null=True)

    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="my_courses",
        verbose_name=_("E'lon beruvchi"),
    )
    mentors = models.ManyToManyField(
        "teachers.TeacherProfile",
        blank=True,
        related_name="mentored_courses",
        verbose_name=_("Mentorlar"),
    )

    view_count = models.PositiveIntegerField(_("Ko'rishlar soni"), default=0)
    like_count = models.PositiveIntegerField(default=0, editable=False)
    comment_count = models.PositiveIntegerField(default=0, editable=False)

    status = models.CharField(
        _("Holati"), max_length=20, choices=Status.choices, default=Status.PENDING
    )
    rejection_reason = models.CharField(
        _("Rad etish sababi"), max_length=255, blank=True
    )
    approved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_courses",
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.title

    class Meta:
        db_table = "courses"
        verbose_name = _("Kurs")
        verbose_name_plural = _("Kurslar")
        ordering = ["-created_at"]

        indexes = [
            models.Index(fields=["status", "-created_at"]),
            models.Index(fields=["price"]),
            models.Index(fields=["listing_type"]),
        ]


class CourseLike(TimeStampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="likes")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="likes")

    class Meta:
        db_table = "course_likes"
        unique_together = ("user", "course")
        verbose_name = "Like"
        verbose_name_plural = "Likes"

    def __str__(self):
        return f"{self.user} -> {self.course}"


class CourseReview(TimeStampedModel):
    """
    Kurslarga qoldirilgan izohlar
    """

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    comment = models.TextField(_("Izoh"), blank=True)
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="replies",
        verbose_name="Qaysi izohga javob?",
    )
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.user} -> {self.course.title}"

    class Meta:
        db_table = "course_reviews"
        verbose_name = _("Izoh")
        verbose_name_plural = _("Izohlar")
        ordering = ["-created_at"]


class FavoriteCourse(TimeStampedModel):
    """
    Saqlangan kurslar
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="favorites")
    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="favorited_by"
    )

    class Meta:
        db_table = "favorite_courses"
        unique_together = ("user", "course")
        verbose_name = _("Saqlangan kurs")
        verbose_name_plural = _("Saqlangan kurslar")
