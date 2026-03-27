from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _
from apps.common.models import (
    TimeStampedModel,
    BaseDocument,
    WithContactInfo,
    Region,
    District,
)
from django.core.validators import MaxLengthValidator
from apps.common.validators import (
    FileSizeValidator,
    FileExtensionValidator,
    validate_image_content,
)


class TeacherProfile(TimeStampedModel, WithContactInfo):
    """
    O'qituvchilar uchun profil modeli.
    User modeli bilan OneToOne bog'lanadi.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="teacher_profile",
    )

    title = models.CharField(
        max_length=255,
        blank=True,
        help_text="Masalan: Oliy toifali Matematika o'qituvchisi yoki IELTS 8.5 Instructor",
    )
    bio = models.TextField(
        _("O'zi haqida"),
        blank=True,
        validators=[
            MaxLengthValidator(
                5000, message=_("Matn juda uzun. 5000 ta belgidan oshmasligi kerak.")
            )
        ],
        help_text=_("O'qituvchining tajribasi va yutuqlari haqida batafsil ma'lumot"),
    )

    experience_years = models.PositiveSmallIntegerField(_("Tajriba (yil)"), default=0)
    avatar = models.ImageField(
        upload_to="teachers/avatars/",
        null=True,
        blank=True,
        validators=[
            FileSizeValidator(5),
            FileExtensionValidator(["jpg", "jpeg", "png", "webp"]),
            validate_image_content,  # Ichki strukturani tekshiradi
        ],
    )
    is_verified = models.BooleanField(_("Profile tasdiqlangan"), default=False)

    region = models.ForeignKey(
        Region,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="teachers",
        verbose_name=_("Viloyat"),
    )
    district = models.ForeignKey(
        District,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="teachers",
        verbose_name=_("Tuman/Shahar"),
    )
    address = models.CharField(
        _("Manzil"),
        max_length=500,
        blank=True,
        help_text="Masalan: Chilonzor metro, 16-dom (Aniq uy raqami shart emas)",
    )

    def __str__(self):
        return f"O'qituvchi - {self.user.full_name}"

    class Meta:
        db_table = "teacher_profiles"
        verbose_name = _("O'qituvchi profile")
        verbose_name_plural = _("O'qituvchi profillari")


class TeacherDocument(BaseDocument):
    teacher = models.ForeignKey(
        TeacherProfile, on_delete=models.CASCADE, related_name="documents"
    )
    file = models.FileField(
        upload_to="teachers/docs/",
        validators=[
            FileSizeValidator(10),
            FileExtensionValidator(
                ["pdf", "doc", "docx", "jpg", "jpeg", "png", "webp"]
            ),
        ],
    )

    class Meta:
        db_table = "teacher_documents"
