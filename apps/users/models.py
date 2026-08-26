from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils.translation import (
    gettext_lazy as _,
)  # Tarjima qilish uchun (admin panelda ruscha/inglizcha chiqishi uchun)
from apps.common.models import TimeStampedModel
from .managers import CustomUsermanager
from django.contrib.postgres.indexes import GinIndex  # QO'SHILDI


class User(AbstractUser, TimeStampedModel):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Admin"
        STUDENT = "STUDENT", "Kurs izlovchi"
        TEACHER = "TEACHER", "Teacher"
        CENTER = "CENTER", "Learning Center"

    username = None

    email = models.EmailField(_("email address"), unique=True)
    phone = models.CharField(max_length=20, blank=True, null=True, unique=True)
    full_name = models.CharField(max_length=255, verbose_name="F.I.SH")
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STUDENT)
    is_verified = models.BooleanField(default=False, help_text="Email tasdiqlanganmi?")
    is_live = models.BooleanField(
        _("Jonli"),
        default=True,
        help_text=(
            "True = egasi o'zi ishlatayotgan jonli profil. "
            "False = biz reklama uchun ochgan profil (qayta qo'ng'iroq kerak)."
        ),
    )

    objects = CustomUsermanager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    def save(self, *args, **kwargs):
        if not self.phone:
            self.phone = None

        super().save(*args, **kwargs)

    def __str__(self):
        return self.email

    class Meta:
        indexes = [
            GinIndex(
                fields=["full_name"],
                name="user_full_name_gin_idx",
                opclasses=["gin_trgm_ops"],
            ),
            GinIndex(
                fields=["email"], name="user_email_gin_idx", opclasses=["gin_trgm_ops"]
            ),
        ]
