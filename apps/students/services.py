from django.db import transaction
from rest_framework.exceptions import ValidationError


class StudentService:
    @staticmethod
    def update_profile(user, profile, validated_data):
        with transaction.atomic():
            delete_avatar = validated_data.pop("delete_avatar", False)
            if delete_avatar and profile.avatar:
                profile.avatar.delete(save=False)
                profile.avatar = None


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

            if "phone" in user_data or "phone" in validated_data:
                phone_val = (
                    user_data.get("phone")
                    if "phone" in user_data
                    else validated_data.get("phone")
                )

                # Agar kelgan qiymat bo'sh satr yoki None bo'lsa, bazaga None yozamiz
                new_phone = None if phone_val in ["", None] else phone_val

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
        
