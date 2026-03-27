from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError
from .models import TeacherProfile, TeacherDocument


class TeacherService:

    @staticmethod
    def update_profile(user, profile, validated_data):
        """
        StudentService bilan bir xil logika: User va Profile ni bitta tranzaksiyada yangilash.
        """
        with transaction.atomic():
            user_data = validated_data.pop("user", {})
            full_name = user_data.get("full_name") or validated_data.get("full_name")
            email = user_data.get("email") or validated_data.get("email")
            is_user_changed = False

            if full_name and user.full_name != full_name:
                user.full_name = full_name
                is_user_changed = True

            if email and user.email != email:
                user.email = email
                is_user_changed = True

            if "phone" in user_data:
                new_phone = user_data["phone"]

                if new_phone == "":
                    new_phone = None

                if user.phone != new_phone:
                    user.phone = new_phone
                    is_user_changed = True

            elif "phone" in validated_data:
                new_phone = validated_data["phone"]
                if new_phone == "":
                    new_phone = None

                if user.phone != new_phone:
                    user.phone = new_phone
                    is_user_changed = True

            if is_user_changed:
                user.save()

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

            for attr, value in validated_data.items():
                if hasattr(profile, attr):
                    setattr(profile, attr, value)

            profile.save()
            return profile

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
