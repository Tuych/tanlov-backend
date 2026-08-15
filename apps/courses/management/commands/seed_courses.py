"""
Localdagi bazani namunaviy kurslar bilan to'ldiruvchi seeder.

Xususiyatlari:
  * Kurslar TEG KLASTERLARI bo'yicha yaratiladi (bir nechta IELTS, bir nechta
    Python, ...) — shunda course-detail'dagi "O'xshash kurslar" bo'limi mazmunli
    ishlaydi.
  * Rasm mavjud kurslardan qayta ishlatiladi -> R2 bucket'ga hech narsa
    yuklanmaydi (production media toza qoladi).
  * Kurslar Meilisearch'ga TO'G'RIDAN-TO'G'RI (Celery'siz) sinxronlanadi, shunda
    qidiruv/o'xshash kurslar darhol ishlaydi. Meili o'chiq bo'lsa DB baribir
    to'ladi, faqat ogohlantirish chiqadi.

Ishlatish:
    python manage.py seed_courses            # 24 ta kurs
    python manage.py seed_courses --count 40
    python manage.py seed_courses --purge     # avval oldingi seed'larni o'chiradi
"""

import random
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from django.contrib.auth import get_user_model

from apps.courses.models import Course, SearchTag
from apps.courses.services import CourseService
from apps.common.models import Region, District
from apps.teachers.models import TeacherProfile
from apps.centers.models import CenterProfile

User = get_user_model()

# Seed qilingan yozuvlarni keyin topib o'chirish uchun belgi (author email domeni)
SEED_DOMAIN = "seed.tanlov.local"

REGION_NAMES = ["Toshkent", "Samarqand", "Buxoro", "Andijon", "Farg'ona", "Namangan"]

# Har bir klaster umumiy teglarga ega -> shu klaster ichidagilar bir-biriga "o'xshash"
CLUSTERS = [
    {
        "tags": ["IELTS", "Ingliz tili", "Til"],
        "langs": [["en"], ["uz", "en"]],
        "titles": [
            "IELTS 7.0+ intensiv tayyorlov kursi",
            "Ingliz tili boshlang'ich (A1-A2)",
            "IELTS Speaking & Writing maxsus kurs",
            "General English — jonli suhbat klubi",
            "IELTS 6.5 natijaga tayyorlov",
        ],
    },
    {
        "tags": ["Python", "Backend", "Dasturlash"],
        "langs": [["uz"], ["uz", "ru"]],
        "titles": [
            "Python noldan Backend developer",
            "Django bilan real loyihalar",
            "Python + Data Science asoslari",
            "Backend REST API (Django REST Framework)",
            "Python algoritmlar va masalalar yechish",
        ],
    },
    {
        "tags": ["Frontend", "JavaScript", "Dasturlash"],
        "langs": [["uz"], ["uz", "ru"]],
        "titles": [
            "Frontend developer: HTML, CSS, JS",
            "React.js zamonaviy web ilovalar",
            "JavaScript chuqurlashtirilgan kurs",
            "Next.js bilan production darajasida",
        ],
    },
    {
        "tags": ["Matematika", "Abituriyent"],
        "langs": [["uz"], ["ru"]],
        "titles": [
            "Matematika abituriyentlar uchun",
            "Oliy matematika (universitet)",
            "Matematika — DTM test tayyorlov",
            "Geometriya va algebra asoslari",
        ],
    },
    {
        "tags": ["Dizayn", "Grafik dizayn", "Photoshop"],
        "langs": [["uz"], ["uz", "ru"]],
        "titles": [
            "Grafik dizayn: Photoshop & Illustrator",
            "UI/UX dizayn Figma'da",
            "Logotip va brending dizayni",
            "SMM uchun vizual dizayn",
        ],
    },
    {
        "tags": ["SMM", "Marketing", "Targeting"],
        "langs": [["uz"], ["uz", "ru"]],
        "titles": [
            "SMM mutaxassisi noldan",
            "Target reklama (Facebook/Instagram)",
            "Marketing strategiya asoslari",
            "Kontent marketing va copywriting",
        ],
    },
]

LOCATION_TYPES = [
    Course.LocationType.OFFLINE,
    Course.LocationType.ONLINE,
    Course.LocationType.HYBRID,
]

PRICES = [300000, 450000, 500000, 650000, 800000, 1200000, None]  # None = kelishilgan


class Command(BaseCommand):
    help = "Localdagi bazani namunaviy kurslar bilan to'ldiradi (teg klasterlari bilan)."

    def add_arguments(self, parser):
        parser.add_argument("--count", type=int, default=24, help="Nechta kurs (default 24)")
        parser.add_argument(
            "--purge",
            action="store_true",
            help="Avval oldin seed qilingan kurslar va foydalanuvchilarni o'chiradi",
        )

    def handle(self, *args, **opts):
        count = opts["count"]

        if opts["purge"]:
            self._purge()

        regions = self._ensure_regions()
        authors = self._ensure_authors(regions)
        image_pool = self._image_pool()
        if not image_pool:
            self.stderr.write(
                self.style.ERROR(
                    "Bazada rasmli birorta kurs yo'q — seed uchun namuna rasm topilmadi. "
                    "Avval admin panelidan bitta kurs qo'shing yoki rasmli kurs bo'lsin."
                )
            )
            return

        # Klaster nomlarini yassilab, kerakli songacha aylantirib olamiz
        flat = []
        for cluster in CLUSTERS:
            for title in cluster["titles"]:
                flat.append((title, cluster))
        random.shuffle(flat)

        created = []
        with transaction.atomic():
            for i in range(count):
                title, cluster = flat[i % len(flat)]
                # Bir nechta marta aylansa nomlar takrorlanmasin
                display_title = title if i < len(flat) else f"{title} ({i // len(flat) + 1})"
                course = self._make_course(
                    display_title, cluster, authors, regions, image_pool
                )
                created.append(course)

        self.stdout.write(
            self.style.SUCCESS(f"{len(created)} ta kurs bazaga qo'shildi.")
        )

        self._sync_meili(created)

    # ------------------------------------------------------------------ helpers

    def _purge(self):
        seed_users = User.objects.filter(email__endswith=SEED_DOMAIN)
        # Kurslar author CASCADE bilan o'chadi
        n_courses = Course.objects.filter(author__in=seed_users).count()
        seed_users.delete()
        self.stdout.write(
            self.style.WARNING(
                f"Purge: {n_courses} ta seed kurs va tegishli foydalanuvchilar o'chirildi."
            )
        )

    def _ensure_regions(self):
        regions = []
        for name in REGION_NAMES:
            region, _ = Region.objects.get_or_create(name=name)
            # Har viloyatga 1-2 tuman
            District.objects.get_or_create(region=region, name=f"{name} shahar")
            regions.append(region)
        return regions

    def _ensure_authors(self, regions):
        """3 teacher + 2 center yaratadi (profillari bilan), idempotent."""
        authors = []

        teachers = [
            ("Aziz Karimov", "aziz.teacher"),
            ("Dilnoza Rahimova", "dilnoza.teacher"),
            ("Sardor Toshev", "sardor.teacher"),
        ]
        for full_name, handle in teachers:
            user, created = User.objects.get_or_create(
                email=f"{handle}@{SEED_DOMAIN}",
                defaults={
                    "full_name": full_name,
                    "role": User.Role.TEACHER,
                    "is_verified": True,
                },
            )
            if created:
                user.set_unusable_password()
                user.save()
            TeacherProfile.objects.get_or_create(
                user=user,
                defaults={
                    "title": "Mutaxassis o'qituvchi",
                    "experience_years": random.randint(2, 12),
                    "region": random.choice(regions),
                    "is_verified": True,
                },
            )
            authors.append(user)

        centers = [
            ("Najot Ta'lim", "najot.center"),
            ("PDP Academy", "pdp.center"),
        ]
        for full_name, handle in centers:
            user, created = User.objects.get_or_create(
                email=f"{handle}@{SEED_DOMAIN}",
                defaults={
                    "full_name": full_name,
                    "role": User.Role.CENTER,
                    "is_verified": True,
                },
            )
            if created:
                user.set_unusable_password()
                user.save()
            CenterProfile.objects.get_or_create(
                user=user,
                defaults={
                    "center_type": CenterProfile.CenterType.EDUCATION_CENTER,
                    "address": "O'quv markazi manzili, Toshkent",
                    "region": random.choice(regions),
                    "is_verified": True,
                },
            )
            authors.append(user)

        return authors

    def _image_pool(self):
        """Mavjud kurslar rasmlarini qayta ishlatamiz -> R2'ga yozilmaydi."""
        return list(
            Course.objects.exclude(image="").values_list("image", flat=True).distinct()
        )

    def _make_course(self, title, cluster, authors, regions, image_pool):
        author = random.choice(authors)
        region = random.choice(regions)
        district = District.objects.filter(region=region).first()

        contacts = [
            {"type": "phone", "value": f"+9989{random.randint(1000000, 9999999)}"},
            {"type": "telegram", "value": "@tanlov_demo"},
        ]

        raw_price = random.choice(PRICES)
        price = Decimal(raw_price) if raw_price is not None else None

        course = Course.objects.create(
            title=title,
            slug=CourseService._generate_unique_slug(title),
            description=(
                f"{title}. Bu namunaviy (demo) kurs — test uchun avtomatik qo'shilgan. "
                "Tajribali ustozlar, amaliy mashg'ulotlar va qulay jadval."
            ),
            price=price,
            language=random.choice(cluster["langs"]),
            image=random.choice(image_pool),  # mavjud kalit — yangi yuklash yo'q
            location_type=random.choice(LOCATION_TYPES),
            author=author,
            contacts=contacts,
            status=Course.Status.APPROVED,
            approved_at=timezone.now(),
        )

        # M2M
        tags = []
        for tag_name in cluster["tags"]:
            tag, _ = SearchTag.objects.get_or_create(name=tag_name)
            tags.append(tag)
        course.tags.set(tags)
        course.regions.set([region])
        if district:
            course.districts.set([district])

        if author.role == User.Role.TEACHER and hasattr(author, "teacher_profile"):
            course.mentors.set([author.teacher_profile])

        return course

    def _sync_meili(self, courses):
        """Celery'ni chetlab, to'g'ridan-to'g'ri Meiliga yozamiz."""
        try:
            from apps.discovery.search_services import MeiliSearchService

            # Prefetch bilan qayta olamiz (flatten M2M'larга teginadi)
            ids = [c.id for c in courses]
            qs = (
                Course.objects.select_related(
                    "author", "author__center_profile", "author__teacher_profile"
                )
                .prefetch_related("tags", "regions", "districts")
                .filter(id__in=ids)
            )
            docs = [MeiliSearchService.flatten_course(c) for c in qs]

            client = MeiliSearchService.get_client()
            MeiliSearchService.setup_index()  # index sozlamalari bor bo'lishini kafolatlaymiz
            client.index("courses").add_documents(docs)

            self.stdout.write(
                self.style.SUCCESS(
                    f"{len(docs)} ta kurs Meilisearch'ga sinxronlandi (qidiruv/o'xshash tayyor)."
                )
            )
        except Exception as e:
            self.stderr.write(
                self.style.WARNING(
                    "DB to'ldirildi, lekin Meilisearch sinxronlanmadi "
                    f"({e}). Meili ishga tushgach: python manage.py sync_meili"
                )
            )
