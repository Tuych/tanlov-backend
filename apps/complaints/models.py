from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _
from django.core.validators import MaxLengthValidator
from apps.common.models import TimeStampedModel
from apps.courses.models import Course

User = settings.AUTH_USER_MODEL


class Complaint(TimeStampedModel):
    """Foydalanuvchilar tomonidan yuborilgan shikoyatlar jadvali"""

    class Status(models.TextChoices):
        PENDING = "pending", _("Ko'rib chiqilmoqda")
        REVIEWED = "reviewed", _("Ko'rib chiqildi")
        REJECTED = "rejected", _("Rad etildi")

    sender = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="my_complaints",
        verbose_name=_("Shikoyat yuboruvchi"),
    )

    contact_info = models.CharField(
        _("Aloqa ma'lumoti"),
        max_length=255,
        blank=True,
        null=True,
        help_text="Telefon raqam yoki Telegram username",
    )
    text = models.TextField(_("Shikoyat matni"), validators=[MaxLengthValidator(2000)])

    # Kimga yoki Nimaga shikoyat qilinyapti?
    reported_user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="complaints_against_user",
    )
    reported_course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="complaints_against_course",
    )

    status = models.CharField(
        _("Holati"), max_length=20, choices=Status.choices, default=Status.PENDING
    )
    admin_text = models.TextField(
        _("Admin javobi"),
        blank=True,
        null=True,
        help_text="Foydalanuvchiga ko'rsatiladigan javob xati",
    )

    class Meta:
        db_table = "complaints"
        verbose_name = _("Shikoyat")
        verbose_name_plural = _("Shikoyatlar")
        ordering = ["-created_at"]

        constraints = [
            models.CheckConstraint(
                check=models.Q(reported_user__isnull=False)
                | models.Q(reported_course__isnull=False),
                name="complaint_must_have_target",
            )
        ]

    def __str__(self):
        target = (
            self.reported_course.title
            if self.reported_course
            else (self.reported_user.full_name if self.reported_user else "Noma'lum")
        )
        return f"{self.sender.full_name} -> {target} ({self.get_status_display()})"
