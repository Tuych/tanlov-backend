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

    # Kontakt sifatida saqlanadigan maydonlar
    CONTACT_KEYS = (
        "telegram",
        "instagram",
        "linkedin",
        "whatsapp",
        "facebook",
        "website",
        "youtube",
    )

    # "Maydon so'rovda umuman kelmagan"ni None qiymatdan farqlash uchun sentinel
    _MISSING = object()

    @classmethod
    def update_profile(cls, user, profile, validated_data):
        # Kiruvchi dict buzilmasligi uchun nusxada ishlaymiz
        data = dict(validated_data)

        user_fields = cls._update_user(user, data.pop("user", {}))

        update_fields = set()

        logo_changed, old_logo = cls._update_logo(profile, data)
        if logo_changed:
            update_fields.add("logo")

        if cls._update_contacts(profile, data):
            update_fields.add("contacts")

        # Qolgan oddiy maydonlar (description, address, region, district va h.k.)
        # Faqat modelda mavjud, primary key bo'lmagan maydonlar yoziladi —
        # begona kalitlar (masalan "id") jimgina tashlab yuboriladi
        model_fields = {
            f.name for f in profile._meta.concrete_fields if not f.primary_key
        }
        for attr, value in data.items():
            if attr in model_fields and getattr(profile, attr) != value:
                setattr(profile, attr, value)
                update_fields.add(attr)

        # Hech narsa o'zgarmagan bo'lsa DB ga umuman murojaat qilmaymiz
        if user_fields or update_fields:
            with transaction.atomic():
                if user_fields:
                    user.save(update_fields=[*user_fields, "updated_at"])

                if update_fields:
                    update_fields.add("updated_at")
                    profile.save(update_fields=update_fields)

                if old_logo:
                    # Rollback bo'lsa fayl yo'qolib qolmasligi uchun darhol emas,
                    # commit'dan keyin o'chiramiz
                    storage, name = old_logo
                    transaction.on_commit(lambda: storage.delete(name))

        return profile

    @staticmethod
    def _update_user(user, user_data):
        """
        User modelidagi maydonlarni instansega yozadi (saqlamaydi)
        va o'zgargan maydon nomlari ro'yxatini qaytaradi.
        """
        update_fields = []

        for field in ("full_name", "email"):
            if field in user_data and getattr(user, field) != user_data[field]:
                setattr(user, field, user_data[field])
                update_fields.append(field)

        if "phone" in user_data:
            # Bo'sh satr "raqamni o'chirish" degani — unique maydonda None saqlaymiz
            new_phone = user_data["phone"] or None
            if user.phone != new_phone:
                user.phone = new_phone
                update_fields.append("phone")

        return update_fields

    @classmethod
    def _update_logo(cls, profile, data):
        """
        (o'zgardimi, eski fayl) juftligini qaytaradi.
        delete_logo=True yoki logo=None kelsa — mavjud logotip o'chiriladi.
        Eski fayl (storage, name) ko'rinishida qaytariladi va
        tranzaksiya muvaffaqiyatli yakunlangandan keyingina o'chiriladi.
        """
        delete_logo = data.pop("delete_logo", False)
        new_logo = data.pop("logo", cls._MISSING)

        if new_logo is cls._MISSING:
            if not delete_logo:
                return False, None
            new_logo = None

        # Ikkalasi ham bo'sh — yozadigan hech narsa yo'q
        if not profile.logo and not new_logo:
            return False, None

        old_logo = None
        if profile.logo:
            old_logo = (profile.logo.storage, profile.logo.name)

        profile.logo = new_logo
        return True, old_logo

    @classmethod
    def _update_contacts(cls, profile, data):
        """
        Kontaktlar o'zgargan bo'lsa True qaytaradi.
        PATCH semantikasi: so'rovda kelmagan kalitlarga tegilmaydi,
        bo'sh qiymat kelgan kalit esa o'chiriladi.
        """
        current = {c.get("type"): c.get("value") for c in profile.contacts}
        desired = dict(current)

        for key in cls.CONTACT_KEYS:
            value = data.pop(key, cls._MISSING)
            if value is cls._MISSING:
                continue
            if value:
                desired[key] = value
            else:
                desired.pop(key, None)

        if desired == current:
            return False

        profile.contacts = [{"type": k, "value": v} for k, v in desired.items()]
        return True

    @staticmethod
    def add_document(user, validated_data):
        """Markazga yangi hujjat qo'shish (limit 5 ta)"""
        profile = user.center_profile
        if profile.documents.count() > 5:
            raise ValidationError({"detail": "5 tadan ko'p hujjat qo'sha olmaysiz."})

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
