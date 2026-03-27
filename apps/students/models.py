from django.db import models
from django.conf import settings
from apps.common.models import TimeStampedModel, WithContactInfo
from apps.common.validators import (
    FileSizeValidator,
    FileExtensionValidator,
    validate_image_content,
)


class StudentProfile(TimeStampedModel, WithContactInfo):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="student_profile",
    )

    bio = models.TextField(null=True, blank=True, help_text="O'zingiz haqingizda..")
    birth_date = models.DateField(blank=True, null=True)
    avatar = models.ImageField(
        upload_to="students/avatars/",
        null=True,
        blank=True,
        validators=[
            FileSizeValidator(5),
            FileExtensionValidator(["jpg", "jpeg", "png", "webp"]),
            validate_image_content,
        ],
    )

    def __str__(self):
        return f"Student: {self.user.email}"

    class Meta:
        db_table = "student_profiles"
        verbose_name = "Student Profile"
        verbose_name_plural = "Student Profiles"
