from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
import secrets
from apps.common.models import (
    TimeStampedModel,
    BaseDocument,
    Region,
    District,
    WithContactInfo,
)
from apps.common.validators import FileSizeValidator, FileExtensionValidator


class CenterProfile(TimeStampedModel, WithContactInfo):
    class CenterType(models.TextChoices):
        EDUCATION_CENTER = "education_center", _("O'quv markazi")
        PRIVATE_SCHOOL = "private_school", _("Xususiy maktab")
        UNIVERSITY = "university", _("Oliy uquv yurti")

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="center_profile",
    )
    center_type = models.CharField(
        _("Markaz turi"), max_length=50, default=CenterType.EDUCATION_CENTER
    )
    logo = models.ImageField(_("Logotip"), upload_to="centers/logos/", blank=True)
    description = models.TextField(_("Markaz haqida"), blank=True)
    region = models.ForeignKey(
        Region,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="centers",
        verbose_name=_("Viloyat"),
    )
    district = models.ForeignKey(
        District,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="centers",
        verbose_name=_("Tuman/Shahar"),
    )
    address = models.CharField(_("Aniq manzil"), max_length=500)
    is_verified = models.BooleanField(_("Profile tasdiqlangan"), default=False)

    def __str__(self):
        return self.user.full_name

    class Meta:
        db_table = "center_profiles"
        verbose_name = "O'quv markazi profili"
        verbose_name_plural = _("O'quv markzali profillari")


class CenterDocument(BaseDocument):
    center = models.ForeignKey(
        CenterProfile, on_delete=models.CASCADE, related_name="documents"
    )

    file = models.FileField(
        upload_to="centers/docs/",
        validators=[
            FileSizeValidator(10),
            FileExtensionValidator(
                ["pdf", "doc", "docx", "jpg", "jpeg", "png", "webp"]
            ),
        ],
    )

    class Meta:
        db_table = "center_documents"


class CenterTeacher(TimeStampedModel):
    """
    O'quv markazlariga biriktirilgan o'qituvchilar jadvali
    """

    center = models.ForeignKey(
        "centers.CenterProfile",
        on_delete=models.CASCADE,
        related_name="center_teachers",
    )
    teacher = models.ForeignKey(
        "teachers.TeacherProfile",
        on_delete=models.CASCADE,
        related_name="working_centers",
    )
    subject = models.CharField(
        _("Fan/Yunalish"), max_length=100, blank=True, help_text="O'qituvchi yunalishi"
    )
    is_active = models.BooleanField(_("Faolmi?"), default=True)

    class Meta:
        db_table = "center_teachers"
        unique_together = ("center", "teacher")
        verbose_name = _("Markaz o'qituvchisi")
        verbose_name_plural = _("Markaz o'qituvchilari")

    def __str__(self):
        return f"{self.center.user.full_name} -> {self.teacher.user.full_name}"


class CenterInviteCode(models.Model):
    """ 
    O'qituvchini markazga qo'shish uchun vaqtinchalik tasdiqlash kodi
    """

    center = models.ForeignKey(
        "centers.CenterProfile", on_delete=models.CASCADE, related_name="invite_codes"
    )
    teacher = models.ForeignKey(
        "teachers.TeacherProfile",
        on_delete=models.CASCADE,
        related_name="center_invitations",
    )
    code = models.CharField(max_length=6)
    subject = models.CharField(
        max_length=100, blank=True, help_text="Taklif qilinayotgan fan/yo'nalish"
    )

    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(_("Amal qilish muddati"))

    class Meta:
        db_table = "center_invite_codes"
        verbose_name = _("Taklif kodi")
        verbose_name_plural = _("Taklif kodlari")
        indexes = [
            models.Index(fields=["teacher", "center", "code", "expires_at"]),
        ]

    def save(self, *args, **kwargs):
        self.__class__.objects.filter(center=self.center, teacher=self.teacher).delete()

        # agar muddat belgilanmagan bulsa 5 daqiqa beramiz
        if not self.expires_at:
            self.expires_at = timezone.now() + timezone.timedelta(minutes=5)

        if not self.code:
            self.code = self.generate_code()

        super().save(*args, **kwargs)

    @staticmethod
    def generate_code():
        """6 xonali tasodifiy son (secure)"""
        return str(secrets.randbelow(900000) + 100000)

    @property
    def is_valid(self):
        """Kod muddati utmaganligi va ishlatilmaganligini tekshirish"""
        return timezone.now() < self.expires_at and not self.is_used

    def __str__(self):
        return f"Code: {self.code} ({self.center.user.full_name} -> {self.teacher.user.full_name})"
