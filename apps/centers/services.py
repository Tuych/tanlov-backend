from django.db import transaction
from django.db.models import Q
from django.core.cache import cache
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError
from apps.centers.models import CenterDocument, CenterTeacher, CenterInviteCode
from apps.teachers.models import TeacherProfile
from apps.centers.tasks import send_teacher_invite_email_task


class CenterService:
    """Markaz profilini va hujjatlarini boshqarish servisi"""

    @staticmethod
    def update_profile(user, profile, validated_data):
        with transaction.atomic():
            delete_logo = validated_data.pop("delete_logo", False)
            if delete_logo and profile.logo:
                # Faylni storage'dan o'chiramiz va modeldagi maydonni tozalaymiz
                profile.logo.delete(save=False)
                profile.logo = None

            # 1. User ma'lumotlarini ajratib olish va yangilash
            user_data = validated_data.pop("user", {})
            name = user_data.get("full_name") or validated_data.get("name")
            email = user_data.get("email") or validated_data.get("email")

            is_user_changed = False

            if name and user.full_name != name:
                user.full_name = name
                is_user_changed = True

            if email and user.email != email:
                user.email = email
                is_user_changed = True

            # Telefon raqam validatsiyasi
            if "phone" in user_data or "phone" in validated_data:
                phone_val = (
                    user_data.get("phone")
                    if "phone" in user_data
                    else validated_data.get("phone")
                )

                # Agar qiymat bo'sh satr yoki None bo'lsa, bazadan tozalaymiz (None qilamiz)
                new_phone = None if phone_val in ["", None] else phone_val

                if user.phone != new_phone:
                    user.phone = new_phone
                    is_user_changed = True

            if is_user_changed:
                user.save()

            # 2. Kontaktlarni yig'ish (JSON)
            contacts_list = []
            contact_keys = [
                "telegram",
                "instagram",
                "linkedin",
                "whatsapp",
                "facebook",
                "website",
                "youtube",
            ]

            for key in contact_keys:
                val = validated_data.pop(key, None)
                if val:
                    contacts_list.append({"type": key, "value": val})

            profile.contacts = contacts_list

            # 3. Profilning o'z maydonlarini yangilash
            for attr, value in validated_data.items():
                if hasattr(profile, attr):
                    setattr(profile, attr, value)

            profile.save()
            return profile

    @staticmethod
    def add_document(user, validated_data):
        """Markazga yangi hujjat qo'shish (limit 5 ta)"""
        profile = user.center_profile
        if profile.documents.count() >= 6:
            raise ValidationError({"detail": "6 tadan ko'p hujjat qo'sha olmaysiz."})

        document = CenterDocument.objects.create(center=profile, **validated_data)
        return document

    @staticmethod
    def delete_document(user, document_id):
        """Hujjatni o'chirish"""
        profile = user.center_profile
        document = get_object_or_404(CenterDocument, id=document_id, center=profile)
        document.delete()


class CenterInviteService:
    """Markazlarning o'qituvchilarni qidirish va ularga ish taklifi yuborish servisi (Email OTP orqali)"""

    @staticmethod
    def search_teachers(center_profile, query: str):
        """O'qituvchilarni ism yoki email bo'yicha qidirish (Markazda borlari chiqmaydi)."""
        # 1. Asosiy so'rov: Faqat faol o'qituvchilar va N+1 yechimi (select_related)
        queryset = TeacherProfile.objects.filter(user__is_active=True).select_related(
            "user"
        )

        # 2. MARKAZGA QO'SHILGANLARNI CHIQARIB TASHLASH
        # Bu markazga allaqachon biriktirilgan va faol o'qituvchilar qidiruvda chiqmasligi kerak
        queryset = queryset.exclude(
            working_centers__center=center_profile, working_centers__is_active=True
        )

        # 3. Agar qidiruv so'zi kiritilgan bo'lsa va u kamida 2 ta harf bo'lsa, filtrlaymiz
        if query and len(query) >= 2:
            queryset = queryset.filter(
                Q(user__full_name__icontains=query) | Q(user__email__icontains=query)
            )

        # 4. Paginatsiya to'g'ri ishlashi uchun ro'yxat tartiblangan bo'lishi shart
        return queryset.order_by("-created_at")

    @staticmethod
    def send_invite(center_profile, teacher_id: int, subject: str):
        """O'qituvchiga taklif kodi va email yuborish."""
        try:
            teacher = TeacherProfile.objects.select_related("user").get(id=teacher_id)
        except TeacherProfile.DoesNotExist:
            raise ValidationError({"teacher_id": "O'qituvchi topilmadi."})

        # Tekshiruv: O'qituvchi allaqachon markazda faol bo'lmasa
        if CenterTeacher.objects.filter(
            center=center_profile, teacher=teacher, is_active=True
        ).exists():
            raise ValidationError(
                {"detail": "Bu o'qituvchi allaqachon markazingizga biriktirilgan."}
            )

        # Modelning save() metodi eski kodlarni o'chirib, yangi tasodifiy 6 xonali kod yaratadi
        invite = CenterInviteCode.objects.create(
            center=center_profile, teacher=teacher, subject=subject
        )

        # Fon rejimida elektron pochta yuborish (Celery orqali)
        center_name = center_profile.user.full_name
        send_teacher_invite_email_task.delay(
            teacher_email=teacher.user.email,
            teacher_name=teacher.user.full_name,
            center_name=center_name,
            subject_name=subject,
            code=invite.code,
        )
        return True

    @staticmethod
    def verify_invite(center_profile, teacher_id: int, code: str):
        """O'qituvchi bergan kodni tekshirish va markazga biriktirish (Redis bilan himoyalangan)."""

        # 1. Taklifni bazadan qidirish
        try:
            invite = CenterInviteCode.objects.get(
                center=center_profile, teacher_id=teacher_id, is_used=False
            )
        except CenterInviteCode.DoesNotExist:
            raise ValidationError(
                {
                    "detail": "Backend tekshiruvi: Faol taklif topilmadi. Iltimos, qaytadan taklif yuboring.",
                    "code": "process_failed",
                }
            )

        # 2. Kod muddati tugamaganligini tekshirish
        if not invite.is_valid:
            invite.delete()
            raise ValidationError(
                {
                    "detail": "Backend tekshiruvi: Kodning amal qilish muddati tugagan. Qaytadan taklif yuboring.",
                    "code": "process_failed",
                }
            )

        cache_key = f"invite_attempts_{invite.id}"

        if invite.code != code:
            try:
                attempts = cache.incr(cache_key)
            except ValueError:
                cache.set(cache_key, 1, timeout=300)  # 5 daqiqa saqlanadi
                attempts = 1

            attempts_left = 3 - attempts

            if attempts_left <= 0:
                invite.delete()
                cache.delete(cache_key)

                raise ValidationError(
                    {
                        "detail": "Backend tekshiruvi: Kodni 3 marta noto'g'ri kiritdingiz. Xavfsizlik yuzasidan jarayon bekor qilindi.",
                        "code": "process_failed",
                    }
                )

            raise ValidationError(
                {
                    "detail": f"Backend tekshiruvi: Xato kod kiritdingiz, yana {attempts_left} ta urinishingiz qoldi."
                }
            )

        subject = invite.subject

        try:
            with transaction.atomic():
                CenterTeacher.objects.update_or_create(
                    center=center_profile,
                    teacher_id=teacher_id,
                    defaults={"is_active": True, "subject": subject},
                )

                invite.is_used = True
                invite.save()
        except Exception as e:
            raise ValidationError(
                {
                    "detail": f"Backend xatoligi: Ma'lumotlarni saqlashda kutilmagan xatolik yuz berdi. Iltimos, admin bilan bog'laning. (Xato: {str(e)})"
                }
            )

        cache.delete(cache_key)

        return True
