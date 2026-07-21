import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase, override_settings, RequestFactory
from django.test.utils import CaptureQueriesContext

from apps.centers.models import CenterProfile
from apps.common.models import Region, District
from apps.centers.serializers import CenterProfileSerializer
from apps.centers.services import CenterService

User = get_user_model()

TEMP_MEDIA = tempfile.mkdtemp(prefix="tanlov_test_media_")


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class CenterServiceUpdateProfileTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(
            email="center@test.uz",
            full_name="Tanlov O'quv Markazi",
            phone="+998901234567",
        )
        self.profile = CenterProfile.objects.create(
            user=self.user,
            description="Zamonaviy o'quv markazi",
            address="Toshkent sh., Chilonzor 5",
            contacts=[
                {"type": "telegram", "value": "https://t.me/tanlov"},
                {"type": "instagram", "value": "https://instagram.com/tanlov"},
            ],
        )

    def _update(self, validated_data):
        return CenterService.update_profile(
            user=self.user, profile=self.profile, validated_data=validated_data
        )

    # ------------------- Asosiy talab: bekorga UPDATE ketmasin -------------------

    def test_unchanged_data_makes_zero_queries(self):
        """Bir xil ma'lumot kelsa DB ga umuman murojaat bo'lmasligi kerak"""
        data = {
            "user": {
                "full_name": "Tanlov O'quv Markazi",
                "email": "center@test.uz",
                "phone": "+998901234567",
            },
            "description": "Zamonaviy o'quv markazi",
            "address": "Toshkent sh., Chilonzor 5",
            "telegram": "https://t.me/tanlov",
            "delete_logo": False,
        }
        with self.assertNumQueries(0):
            self._update(data)

    def test_update_fields_only_touches_changed_columns(self):
        """UPDATE so'rovi faqat o'zgargan ustunlarni qamrab olishi kerak"""
        with CaptureQueriesContext(connection) as ctx:
            self._update({"description": "Yangi tavsif"})

        updates = [q["sql"] for q in ctx.captured_queries if "UPDATE" in q["sql"]]
        self.assertEqual(len(updates), 1)
        self.assertIn('"description"', updates[0])
        self.assertIn('"updated_at"', updates[0])
        self.assertNotIn('"address"', updates[0])
        self.assertNotIn('"contacts"', updates[0])
        self.assertNotIn('"logo"', updates[0])

    def test_only_user_changed_does_not_touch_profile(self):
        """Faqat user o'zgarsa, profile jadvaliga UPDATE ketmasligi kerak"""
        with CaptureQueriesContext(connection) as ctx:
            self._update({"user": {"full_name": "Yangi Markaz"}})

        updates = [q["sql"] for q in ctx.captured_queries if "UPDATE" in q["sql"]]
        self.assertEqual(len(updates), 1)
        self.assertNotIn("center_profiles", updates[0])

    def test_validated_data_is_not_mutated(self):
        """Service kiruvchi dict'ni buzmasligi kerak"""
        data = {"user": {"full_name": "Yangi Markaz"}, "description": "Yangi tavsif"}
        self._update(data)
        self.assertEqual(
            data,
            {"user": {"full_name": "Yangi Markaz"}, "description": "Yangi tavsif"},
        )

    # ------------------------------ User maydonlari ------------------------------

    def test_user_fields_updated(self):
        self._update({"user": {"full_name": "Yangi Markaz", "email": "new@test.uz"}})
        self.user.refresh_from_db()
        self.assertEqual(self.user.full_name, "Yangi Markaz")
        self.assertEqual(self.user.email, "new@test.uz")

    def test_blank_phone_becomes_null(self):
        self._update({"user": {"phone": ""}})
        self.user.refresh_from_db()
        self.assertIsNone(self.user.phone)

    def test_blank_full_name_is_written_not_silently_ignored(self):
        """Eski kodda `if name and ...` sababli bo'sh qiymat e'tiborsiz qolardi"""
        self._update({"user": {"full_name": ""}})
        self.user.refresh_from_db()
        self.assertEqual(self.user.full_name, "")

    # -------------------------------- Kontaktlar --------------------------------

    def test_patch_without_contacts_keeps_existing(self):
        """Kontaktlar kelmasa, mavjudlari o'chib ketmasligi kerak (eski bug)"""
        self._update({"description": "Yangi tavsif"})
        self.profile.refresh_from_db()
        self.assertEqual(len(self.profile.contacts), 2)

    def test_blank_contact_removes_only_that_key(self):
        self._update({"telegram": ""})
        self.profile.refresh_from_db()
        types = {c["type"] for c in self.profile.contacts}
        self.assertEqual(types, {"instagram"})

    def test_new_contact_added_others_kept(self):
        self._update({"website": "https://tanlov.uz"})
        self.profile.refresh_from_db()
        contacts = {c["type"]: c["value"] for c in self.profile.contacts}
        self.assertEqual(contacts["website"], "https://tanlov.uz")
        self.assertEqual(len(contacts), 3)

    def test_same_contacts_do_not_trigger_update(self):
        with self.assertNumQueries(0):
            self._update(
                {
                    "telegram": "https://t.me/tanlov",
                    "instagram": "https://instagram.com/tanlov",
                }
            )

    def test_all_seven_contact_keys_supported(self):
        self._update(
            {
                "linkedin": "https://linkedin.com/in/tanlov",
                "whatsapp": "+998901234567",
                "facebook": "https://facebook.com/tanlov",
                "youtube": "https://youtube.com/@tanlov",
                "website": "https://tanlov.uz",
            }
        )
        self.profile.refresh_from_db()
        types = {c["type"] for c in self.profile.contacts}
        self.assertEqual(
            types,
            {
                "telegram",
                "instagram",
                "linkedin",
                "whatsapp",
                "facebook",
                "youtube",
                "website",
            },
        )

    # ----------------------------------- Logo -----------------------------------

    def _fake_image(self, name="logo.jpg"):
        return SimpleUploadedFile(name, b"fake-image-bytes", content_type="image/jpeg")

    def test_new_logo_deletes_old_file_after_commit(self):
        """Yangi logo saqlanganda eskisi diskdan o'chishi kerak"""
        self.profile.logo = self._fake_image("old.jpg")
        self.profile.save()
        old_name = self.profile.logo.name
        storage = self.profile.logo.storage
        self.assertTrue(storage.exists(old_name))

        with self.captureOnCommitCallbacks(execute=True):
            self._update({"logo": self._fake_image("new.jpg")})

        self.profile.refresh_from_db()
        self.assertIn("new", self.profile.logo.name)
        self.assertFalse(storage.exists(old_name), "Eski logo o'chirilmagan!")
        self.assertTrue(storage.exists(self.profile.logo.name))

    def test_delete_logo_flag_clears_field_and_file(self):
        self.profile.logo = self._fake_image("old.jpg")
        self.profile.save()
        old_name = self.profile.logo.name
        storage = self.profile.logo.storage

        with self.captureOnCommitCallbacks(execute=True):
            self._update({"delete_logo": True})

        self.profile.refresh_from_db()
        self.assertFalse(self.profile.logo)
        self.assertFalse(storage.exists(old_name))

    def test_explicit_null_logo_clears_field(self):
        """Serializer'da logo allow_null=True — ochiq None ham o'chirish demak"""
        self.profile.logo = self._fake_image("old.jpg")
        self.profile.save()
        old_name = self.profile.logo.name
        storage = self.profile.logo.storage

        with self.captureOnCommitCallbacks(execute=True):
            self._update({"logo": None})

        self.profile.refresh_from_db()
        self.assertFalse(self.profile.logo)
        self.assertFalse(storage.exists(old_name))

    def test_delete_logo_when_already_empty_is_noop(self):
        with self.assertNumQueries(0):
            self._update({"delete_logo": True})

    def test_delete_logo_false_does_not_touch_existing_logo(self):
        self.profile.logo = self._fake_image("keep.jpg")
        self.profile.save()
        kept_name = self.profile.logo.name

        with self.captureOnCommitCallbacks(execute=True):
            self._update({"delete_logo": False, "description": "Yangi tavsif"})

        self.profile.refresh_from_db()
        self.assertEqual(self.profile.logo.name, kept_name)
        self.assertTrue(self.profile.logo.storage.exists(kept_name))

    def test_failed_transaction_keeps_old_file(self):
        """Rollback bo'lsa eski fayl diskda qolishi kerak (on_commit kafolati)"""
        self.profile.logo = self._fake_image("old.jpg")
        self.profile.save()
        old_name = self.profile.logo.name
        storage = self.profile.logo.storage

        # captureOnCommitCallbacks(execute=False) — commit bo'lmagan holatni modellashtiradi
        with self.captureOnCommitCallbacks(execute=False):
            self._update({"logo": self._fake_image("new.jpg")})

        self.assertTrue(storage.exists(old_name), "Commit bo'lmasdan fayl o'chirilgan!")

    # ------------------------------ ForeignKey lar ------------------------------

    def test_region_and_district_are_saved(self):
        """region/district serializer'da instansa bo'lib keladi, FK sifatida yozilishi kerak"""
        region = Region.objects.create(name="Toshkent shahri")
        district = District.objects.create(name="Chilonzor", region=region)

        self._update({"region": region, "district": district})

        self.profile.refresh_from_db()
        self.assertEqual(self.profile.region_id, region.id)
        self.assertEqual(self.profile.district_id, district.id)

    def test_same_region_does_not_trigger_update(self):
        region = Region.objects.create(name="Toshkent shahri")
        self.profile.region = region
        self.profile.save()

        with CaptureQueriesContext(connection) as ctx:
            self._update({"region": region})

        updates = [q["sql"] for q in ctx.captured_queries if "UPDATE" in q["sql"]]
        self.assertEqual(updates, [])

    # -------------------------------- Xavfsizlik --------------------------------

    def test_unknown_and_forbidden_fields_ignored(self):
        """Modelda yo'q yoki taqiqlangan kalitlar jimgina tashlab yuboriladi"""
        original_pk = self.profile.pk
        self._update({"id": 99999, "not_a_field": "x", "description": "Yangi tavsif"})
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.pk, original_pk)
        self.assertEqual(self.profile.description, "Yangi tavsif")

    def test_user_relation_cannot_be_hijacked(self):
        """`user` kaliti _update_user tomonidan olib qo'yiladi, FK almashmaydi"""
        other = User.objects.create(email="other@test.uz", full_name="Boshqa")
        self._update({"user": {"full_name": "Yangi Markaz"}})
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.user_id, self.user.id)
        self.assertNotEqual(self.profile.user_id, other.id)


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class CenterSerializerToServiceIntegrationTests(TestCase):
    """Serializer -> Service to'liq zanjiri (production'dagi haqiqiy yo'l)"""

    def setUp(self):
        self.user = User.objects.create(
            email="center@test.uz",
            full_name="Tanlov O'quv Markazi",
            phone="+998901234567",
        )
        self.profile = CenterProfile.objects.create(
            user=self.user,
            description="Zamonaviy o'quv markazi",
            address="Toshkent sh., Chilonzor 5",
            contacts=[{"type": "telegram", "value": "https://t.me/tanlov"}],
        )
        request = RequestFactory().patch("/")
        request.user = self.user
        self.context = {"request": request}

    def _patch(self, payload):
        serializer = CenterProfileSerializer(
            self.profile, data=payload, partial=True, context=self.context
        )
        serializer.is_valid(raise_exception=True)
        return CenterService.update_profile(
            user=self.user,
            profile=self.profile,
            validated_data=serializer.validated_data,
        )

    def test_name_maps_to_user_full_name(self):
        """`name` serializer'da source='user.full_name' — service uni user ichida ko'radi"""
        self._patch({"name": "Yangi Markaz nomi"})
        self.user.refresh_from_db()
        self.assertEqual(self.user.full_name, "Yangi Markaz nomi")

    def test_full_patch_round_trip(self):
        self._patch(
            {
                "name": "Tanlov Akademiya",
                "email": "info@tanlov.uz",
                "description": "Yangilangan tavsif",
                "address": "Toshkent sh., Yunusobod 12",
                "website": "tanlov.uz",
            }
        )
        self.user.refresh_from_db()
        self.profile.refresh_from_db()

        self.assertEqual(self.user.full_name, "Tanlov Akademiya")
        self.assertEqual(self.user.email, "info@tanlov.uz")
        self.assertEqual(self.profile.description, "Yangilangan tavsif")
        self.assertEqual(self.profile.address, "Toshkent sh., Yunusobod 12")

        contacts = {c["type"]: c["value"] for c in self.profile.contacts}
        self.assertIn("website", contacts)
        self.assertIn("telegram", contacts, "Eski kontakt o'chib ketdi!")

    def test_serializer_default_delete_logo_does_not_cause_write(self):
        """delete_logo=False har PATCH da keladi — u bekorga UPDATE tug'dirmasligi kerak"""
        with self.assertNumQueries(0):
            self._patch({"description": "Zamonaviy o'quv markazi"})
