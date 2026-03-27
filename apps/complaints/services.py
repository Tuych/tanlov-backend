from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError, PermissionDenied
from .models import Complaint


class ComplaintService:

    @staticmethod
    def create_complaint(user, validated_data):
        """Yangi shikoyat yaratish va barcha qoidalarni tekshirish"""

        reported_course = validated_data.get("reported_course")
        reported_user = validated_data.get("reported_user")

        if not reported_course and not reported_user:
            raise ValidationError(
                {
                    "non_field_errors": "Backend tekshiruvi: Kurs yoki foydalanuvchini ko'rsatish shart."
                }
            )

        if Complaint.objects.filter(sender=user).count() >= 50:
            raise ValidationError(
                {
                    "non_field_errors": "Backend tekshiruvi: Siz maksimal 50 ta shikoyat yubora olasiz. Yangi shikoyat yuborish uchun eskilardan birini o'chiring."
                }
            )

        if reported_user == user or (
            reported_course and reported_course.author == user
        ):
            raise ValidationError(
                {
                    "non_field_errors": "Backend tekshiruvi: O'zingizga yoki o'z kursingizga shikoyat qila olmaysiz."
                }
            )

        is_duplicate = Complaint.objects.filter(
            sender=user,
            reported_course=reported_course,
            reported_user=reported_user,
            status=Complaint.Status.PENDING,
        ).exists()

        if is_duplicate:
            raise ValidationError(
                {
                    "non_field_errors": "Backend tekshiruvi: Sizning ushbu obyekt ustidan yozgan shikoyatingiz hali adminlar tomonidan ko'rib chiqilmoqda."
                }
            )

        return Complaint.objects.create(sender=user, **validated_data)

    @staticmethod
    def delete_complaint(user, complaint_id):
        """Shikoyatni o'chirish"""
        complaint = get_object_or_404(Complaint, id=complaint_id)

        if complaint.sender != user:
            raise PermissionDenied(
                "Backend tekshiruvi: Siz faqat o'zingizning shikoyatingizni o'chira olasiz."
            )

        complaint.delete()
        return True
