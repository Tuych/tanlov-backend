from django.db import transaction


class StudentService:
    # Kontakt sifatida saqlanadigan maydonlar
    CONTACT_KEYS = ("telegram", "instagram", "linkedin", "whatsapp", "facebook")

    # "Maydon so'rovda umuman kelmagan"ni None qiymatdan farqlash uchun sentinel
    _MISSING = object()

    @classmethod
    def update_profile(cls, user, profile, validated_data):
        with transaction.atomic():
            update_fields = set()

            cls._update_user(user, validated_data.pop("user", {}))

            if cls._update_avatar(profile, validated_data):
                update_fields.add("avatar")

            if cls._update_contacts(profile, validated_data):
                update_fields.add("contacts")

            # Qolgan oddiy maydonlar (bio, birth_date va h.k.)
            for attr, value in validated_data.items():
                if hasattr(profile, attr) and getattr(profile, attr) != value:
                    setattr(profile, attr, value)
                    update_fields.add(attr)

            if update_fields:
                update_fields.add("updated_at")
                profile.save(update_fields=update_fields)

            return profile

    @staticmethod
    def _update_user(user, user_data):
        """User modelidagi maydonlarni faqat real o'zgargan bo'lsa saqlaydi."""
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

        if update_fields:
            user.save(update_fields=update_fields)

    @classmethod
    def _update_avatar(cls, profile, validated_data):
        """
        Avatar o'zgargan bo'lsa True qaytaradi.
        Eski fayl tranzaksiya muvaffaqiyatli yakunlangandan keyingina o'chiriladi.
        """
        delete_avatar = validated_data.pop("delete_avatar", False)
        new_avatar = validated_data.pop("avatar", cls._MISSING)

        if new_avatar is cls._MISSING:
            if not delete_avatar:
                return False
            new_avatar = None

        # Ikkalasi ham bo'sh — yozadigan hech narsa yo'q
        if not profile.avatar and not new_avatar:
            return False

        if profile.avatar:
            # Rollback bo'lsa fayl yo'qolib qolmasligi uchun darhol emas,
            # commit'dan keyin o'chiramiz
            storage, name = profile.avatar.storage, profile.avatar.name
            transaction.on_commit(lambda: storage.delete(name))

        profile.avatar = new_avatar
        return True

    @classmethod
    def _update_contacts(cls, profile, validated_data):
        """
        Kontaktlar o'zgargan bo'lsa True qaytaradi.
        PATCH semantikasi: so'rovda kelmagan kalitlarga tegilmaydi,
        bo'sh qiymat kelgan kalit esa o'chiriladi.
        """
        current = {c.get("type"): c.get("value") for c in profile.contacts}
        desired = dict(current)

        for key in cls.CONTACT_KEYS:
            value = validated_data.pop(key, cls._MISSING)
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
