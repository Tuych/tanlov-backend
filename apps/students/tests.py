import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.db import connection

from apps.students.models import StudentProfile
from apps.students.services import StudentService

User = get_user_model()

TEMP_MEDIA = tempfile.mkdtemp(prefix="tanlov_test_media_")


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class StudentServiceUpdateProfileTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(
            email="student@test.uz", full_name="Ali Valiyev", phone="+998901234567"
        )
        self.profile = StudentProfile.objects.create(
            user=self.user,
            bio="Talaba",
            contacts=[
                {"type": "telegram", "value": "https://t.me/ali"},
                {"type": "instagram", "value": "https://instagram.com/ali"},
            ],
        )

    def _update(self, validated_data):
        return StudentService.update_profile(
            user=self.user, profile=self.profile, validated_data=validated_data
        )

    # ------------------- Asosiy talab: bekorga UPDATE ketmasin -------------------

    def test_unchanged_data_makes_zero_queries(self):
        """Bir xil ma'lumot kelsa DB ga umuman murojaat bo'lmasligi kerak"""
        data = {
            "user": {"full_name": "Ali Valiyev", "phone": "+998901234567"},
            "bio": "Talaba",
            "telegram": "https://t.me/ali",
        }
        with self.assertNumQueries(0):
            self._update(data)

    def test_update_fields_only_touches_changed_columns(self):
        """UPDATE so'rovi faqat o'zgargan ustunlarni qamrab olishi kerak"""
        with CaptureQueriesContext(connection) as ctx:
            self._update({"bio": "Yangi bio"})

        updates = [q["sql"] for q in ctx.captured_queries if "UPDATE" in q["sql"]]
        self.assertEqual(len(updates), 1)
        self.assertIn('"bio"', updates[0])
        self.assertIn('"updated_at"', updates[0])
        self.assertNotIn('"contacts"', updates[0])

    def test_validated_data_is_not_mutated(self):
        """Service kiruvchi dict'ni buzmasligi kerak"""
        data = {"user": {"full_name": "Yangi Ism"}, "bio": "Yangi bio"}
        self._update(data)
        self.assertEqual(
            data, {"user": {"full_name": "Yangi Ism"}, "bio": "Yangi bio"}
        )

    # ------------------------------ User maydonlari ------------------------------

    def test_user_fields_updated(self):
        self._update({"user": {"full_name": "Vali Aliyev", "email": "new@test.uz"}})
        self.user.refresh_from_db()
        self.assertEqual(self.user.full_name, "Vali Aliyev")
        self.assertEqual(self.user.email, "new@test.uz")

    def test_blank_phone_becomes_null(self):
        self._update({"user": {"phone": ""}})
        self.user.refresh_from_db()
        self.assertIsNone(self.user.phone)

    # -------------------------------- Kontaktlar --------------------------------

    def test_patch_without_contacts_keeps_existing(self):
        """Kontaktlar kelmasa, mavjudlari o'chib ketmasligi kerak"""
        self._update({"bio": "Yangi bio"})
        self.profile.refresh_from_db()
        self.assertEqual(len(self.profile.contacts), 2)

    def test_blank_contact_removes_only_that_key(self):
        self._update({"telegram": ""})
        self.profile.refresh_from_db()
        types = {c["type"] for c in self.profile.contacts}
        self.assertEqual(types, {"instagram"})

    def test_new_contact_added_others_kept(self):
        self._update({"linkedin": "https://linkedin.com/in/ali"})
        self.profile.refresh_from_db()
        contacts = {c["type"]: c["value"] for c in self.profile.contacts}
        self.assertEqual(contacts["linkedin"], "https://linkedin.com/in/ali")
        self.assertEqual(len(contacts), 3)

    def test_same_contacts_do_not_trigger_update(self):
        with self.assertNumQueries(0):
            self._update(
                {
                    "telegram": "https://t.me/ali",
                    "instagram": "https://instagram.com/ali",
                }
            )

    # ---------------------------------- Avatar ----------------------------------

    def _fake_image(self, name="avatar.jpg"):
        return SimpleUploadedFile(name, b"fake-image-bytes", content_type="image/jpeg")

    def test_new_avatar_deletes_old_file_after_commit(self):
        """Yangi rasm saqlanganda eskisi diskdan o'chishi kerak"""
        self.profile.avatar = self._fake_image("old.jpg")
        self.profile.save()
        old_name = self.profile.avatar.name
        storage = self.profile.avatar.storage
        self.assertTrue(storage.exists(old_name))

        with self.captureOnCommitCallbacks(execute=True):
            self._update({"avatar": self._fake_image("new.jpg")})

        self.profile.refresh_from_db()
        self.assertIn("new", self.profile.avatar.name)
        self.assertFalse(storage.exists(old_name), "Eski avatar o'chirilmagan!")
        self.assertTrue(storage.exists(self.profile.avatar.name))

    def test_delete_avatar_flag_clears_and_deletes_old_file(self):
        """delete_avatar=True kelsa rasm ham DB dan, ham diskdan o'chishi kerak"""
        self.profile.avatar = self._fake_image("old.jpg")
        self.profile.save()
        old_name = self.profile.avatar.name
        storage = self.profile.avatar.storage

        with self.captureOnCommitCallbacks(execute=True):
            self._update({"delete_avatar": True})

        self.profile.refresh_from_db()
        self.assertFalse(self.profile.avatar)
        self.assertFalse(storage.exists(old_name))

    def test_delete_avatar_when_already_empty_is_noop(self):
        with self.assertNumQueries(0):
            self._update({"delete_avatar": True})

    # -------------------------------- Xavfsizlik --------------------------------

    def test_unknown_and_forbidden_fields_ignored(self):
        """Modelda yo'q yoki taqiqlangan kalitlar jimgina tashlab yuboriladi"""
        original_pk = self.profile.pk
        self._update({"id": 99999, "not_a_field": "x", "bio": "Yangi bio"})
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.pk, original_pk)
        self.assertEqual(self.profile.bio, "Yangi bio")
