from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError
from .models import TeacherDocument


class TeacherService:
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

        avatar_changed, old_avatar = cls._update_avatar(profile, data)
        if avatar_changed:
            update_fields.add("avatar")

        if cls._update_contacts(profile, data):
            update_fields.add("contacts")

        # Qolgan oddiy maydonlar (title, bio, region, district va h.k.)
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

                if old_avatar:
                    # Rollback bo'lsa fayl yo'qolib qolmasligi uchun darhol emas,
                    # commit'dan keyin o'chiramiz
                    storage, name = old_avatar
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
    def _update_avatar(cls, profile, data):
        """
        (o'zgardimi, eski fayl) juftligini qaytaradi.
        PATCH da avatar=None kelsa — mavjud rasm o'chiriladi.
        Eski fayl (storage, name) ko'rinishida qaytariladi va
        tranzaksiya muvaffaqiyatli yakunlangandan keyingina o'chiriladi.
        """
        new_avatar = data.pop("avatar", cls._MISSING)

        if new_avatar is cls._MISSING:
            return False, None

        # Ikkalasi ham bo'sh — yozadigan hech narsa yo'q
        if not profile.avatar and not new_avatar:
            return False, None

        old_avatar = None
        if profile.avatar:
            old_avatar = (profile.avatar.storage, profile.avatar.name)

        profile.avatar = new_avatar
        return True, old_avatar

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
        """O'qituvchiga yangi hujjat qo'shish"""
        profile = user.teacher_profile
        if profile.documents.count() >= 5:
            raise ValidationError({"detail": "5 tadan ko'p hujjat qo'sha olmaysiz"})

        document = TeacherDocument.objects.create(teacher=profile, **validated_data)
        return document

    @staticmethod
    def delete_document(user, document_id):
        """Hujjatni o'chirish (faqat o'zining hujjati bo'lsa)"""
        profile = user.teacher_profile
        document = get_object_or_404(TeacherDocument, id=document_id, teacher=profile)
        document.delete()
