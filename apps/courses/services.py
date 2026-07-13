import uuid
from django.db.models import F
from django_redis import get_redis_connection
from django.shortcuts import get_object_or_404
from django.utils.text import slugify
from django.db import transaction
from django.contrib.auth import get_user_model
from rest_framework.exceptions import PermissionDenied, ValidationError, Throttled
from django.core.cache import cache
from apps.common.utils import transliterate_to_latin
from apps.courses.models import Course, SearchTag, CourseLike, CourseReview
from apps.courses.signals import course_stats_updated
from apps.discovery.tasks import update_meili_course_views_task
from apps.teachers.models import TeacherProfile
from apps.courses.models import FavoriteCourse

User = get_user_model()


class CourseService:
    @staticmethod
    def _generate_unique_slug(title):
        """
        Sarlavhadan unikal slug yasash.
        Kirillcha sarlavhalar avval lotinga o'giriladi, chunki slugify()
        ASCII bo'lmagan harflarni o'chirib, bo'sh slug qaytarishi mumkin.
        """
        base_slug = slugify(transliterate_to_latin(title))
        if not base_slug:
            # Sarlavhada lotin/kirill belgi umuman bo'lmasa (arab, xitoy, emoji...)
            base_slug = f"kurs-{str(uuid.uuid4())[:8]}"
        slug = base_slug
        while Course.objects.filter(slug=slug).exists():
            slug = f"{base_slug}-{str(uuid.uuid4())[:8]}"
        return slug

    @staticmethod
    def create_course(user: User, validated_data: dict) -> Course:
        """
        Kurs yaratish logikasi (Atomic Transaction)
        """

        current_course_count = Course.objects.filter(author=user).count()

        if user.role == User.Role.TEACHER:
            if current_course_count >= 30:
                raise ValidationError(
                    {
                        "detail": f"Siz maksimal 30 ta kurs yarata olasiz. Hozirda {current_course_count} ta kursingiz bor. Yangi kurs qo'shish uchun eskilardan birini o'chiring."
                    }
                )
        elif user.role == User.Role.CENTER:
            if current_course_count >= 50:
                raise ValidationError(
                    {
                        "detail": f"Siz maksimal 50 ta kurs yarata olasiz. Hozirda {current_course_count} ta kursingiz bor. Yangi kurs qo'shish uchun eskilardan birini o'chiring."
                    }
                )

        with transaction.atomic():
            tags_list = validated_data.pop("tags", [])
            regions = validated_data.pop("regions", [])
            districts = validated_data.pop("districts", [])
            mentor_ids = validated_data.pop("mentor_ids", [])
            video_path = validated_data.pop("video_path", None)
            contacts_list = []
            contact_keys = [
                "phone",
                "telegram",
                "instagram",
                "whatsapp",
                "linkedin",
                "website",
            ]

            for key in contact_keys:
                if key in validated_data:
                    value = validated_data.pop(key)
                    if value:
                        contacts_list.append({"type": key, "value": value})

            validated_data["slug"] = CourseService._generate_unique_slug(
                validated_data["title"]
            )

            course = Course.objects.create(
                author=user, contacts=contacts_list, **validated_data
            )
            if video_path:
                course.video.name = video_path
                course.save()
            course.regions.set(regions)
            course.districts.set(districts)

            if tags_list:
                tag_names = list(set([t.strip() for t in tags_list if t.strip()]))

                existing_tags = SearchTag.objects.filter(name__in=tag_names)
                existing_names = set(tag.name for tag in existing_tags)

                new_tags_to_create = [
                    SearchTag(name=name)
                    for name in tag_names
                    if name not in existing_names
                ]

                if new_tags_to_create:
                    SearchTag.objects.bulk_create(
                        new_tags_to_create, ignore_conflicts=True
                    )

                all_tags = SearchTag.objects.filter(name__in=tag_names)
                course.tags.set(all_tags)

            if user.role == User.Role.TEACHER:
                if hasattr(user, "teacher_profile"):
                    course.mentors.add(user.teacher_profile)

            elif user.role == User.Role.CENTER:
                if mentor_ids:
                    course.mentors.set(mentor_ids)

            return course

    @staticmethod
    def update_course(course: Course, validated_data: dict) -> Course:
        """
        Kursni yangilash logikasi.
        """
        with transaction.atomic():
            tags_list = validated_data.pop("tags", None)
            regions = validated_data.pop("regions", None)
            districts = validated_data.pop("districts", None)
            mentor_ids = validated_data.pop("mentor_ids", None)
            video_path = validated_data.pop("video_path", None)

            contact_keys = [
                "phone",
                "telegram",
                "instagram",
                "whatsapp",
                "linkedin",
                "website",
            ]
            has_contact_update = any(key in validated_data for key in contact_keys)

            if has_contact_update:
                contacts_list = []
                for key in contact_keys:
                    if key in validated_data:
                        value = validated_data.pop(key)
                        if value:
                            contacts_list.append({"type": key, "value": value})
                course.contacts = contacts_list

            for attr, value in validated_data.items():
                setattr(course, attr, value)

            course.save()

            if video_path:
                course.video.name = video_path

            course.save()

            if regions is not None:
                course.regions.set(regions)

            if districts is not None:
                course.districts.set(districts)

            if mentor_ids is not None and course.author.role == User.Role.CENTER:
                course.mentors.set(mentor_ids)

            if tags_list is not None:
                tag_names = list(set([t.strip() for t in tags_list if t.strip()]))

                existing_tags = SearchTag.objects.filter(name__in=tag_names)
                existing_names = set(tag.name for tag in existing_tags)

                new_tags_to_create = [
                    SearchTag(name=name)
                    for name in tag_names
                    if name not in existing_names
                ]

                if new_tags_to_create:
                    SearchTag.objects.bulk_create(
                        new_tags_to_create, ignore_conflicts=True
                    )

                all_tags = SearchTag.objects.filter(name__in=tag_names)

                course.tags.set(all_tags)
            return course

    @staticmethod
    def delete_course(user, course):
        """
        Kursni o'chirish logikasi.
        Faqat kurs muallifi yoki Admin o'chira oladi.
        """
        if course.author != user and user.role != User.Role.ADMIN:
            raise PermissionDenied("Siz ushbu kursni o'chirish huquqiga ega emassiz.")

        course.delete()


class CourseDetailService:

    @staticmethod
    def get_client_ip(request) -> str:
        """Foydalanuvchining IP manzilini aniqlash"""
        x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
        if x_forwarded_for:
            return x_forwarded_for.split(",")[0]
        return request.META.get("REMOTE_ADDR")

    @staticmethod
    def increment_view_count(course_id: int, request) -> bool:
        """
        Ko'rishlarni yagona HASH ichiga yig'amiz.
        Qaytaradi: True — ko'rish hisoblandi, False — spam-himoya bloklagan.
        """
        redis_conn = get_redis_connection("default")
        ip = CourseDetailService.get_client_ip(request)
        user_identifier = request.user.id if request.user.is_authenticated else ip
        spam_key = f"course:{course_id}:viewed_by:{user_identifier}"

        # SET NX (1 soatlik TTL bilan) — tekshirish va qulf qo'yish bitta atomar
        # amalda bajariladi: parallel kelgan so'rovlardan faqat bittasi True oladi
        if redis_conn.set(spam_key, "true", nx=True, ex=3600):
            # Alohida key o'rniga yagona "course_views_pending" nomli Hash'ga yozamiz
            redis_conn.hincrby("course_views_pending", str(course_id), 1)
            return True

        return False

    @staticmethod
    def get_course_detail(slug: str) -> Course:
        """
        Kursni bazadan oladi va Redisdagi vaqtinchalik ko'rishlarni unga qo'shib qaytaradi.
        """
        course = get_object_or_404(
            Course.objects.select_related(
                "author", "author__teacher_profile", "author__center_profile"
            ).prefetch_related("tags", "regions", "districts", "mentors__user"),
            slug=slug,
        )

        redis_conn = get_redis_connection("default")

        # Real-time ko'rsatish uchun Hash'dan o'qiymiz
        pending_views = redis_conn.hget("course_views_pending", str(course.id))

        if pending_views:
            course.view_count += int(pending_views.decode("utf-8"))

        return course


class CourseLikeService:
    @staticmethod
    def toggle_like(user, course_id: int) -> dict:
        """
        Kursga Like bosish yoki olib tashlashni boshqaradi.
        """
        lock_key = f"like_lock_{user.id}_{course_id}"

        if not cache.add(lock_key, "locked", timeout=1):
            raise Throttled(
                detail="Backend tekshiruvi: Iltimos, tugmani sekinroq bosing."
            )

        with transaction.atomic():
            like_obj, created = CourseLike.objects.get_or_create(
                user=user, course_id=course_id
            )

            if created:
                Course.objects.filter(id=course_id).update(
                    like_count=F("like_count") + 1
                )
                is_liked = True
            else:
                like_obj.delete()
                Course.objects.filter(id=course_id).update(
                    like_count=F("like_count") - 1
                )
                is_liked = False

        updated_count = (
            Course.objects.filter(id=course_id)
            .values_list("like_count", flat=True)
            .first()
        )

        course_stats_updated.send(
            sender=Course, course_data=[{"id": course_id, "like_count": updated_count}]
        )

        return {"is_liked": is_liked, "like_count": updated_count}


class CourseReviewService:

    @staticmethod
    def create_review(user, course_id: int, validated_data: dict) -> CourseReview:
        """
        Yangi izoh (yoki sub-comment) yaratish va kursning comment_count qiymatini oshirish.
        """

        lock_key = f"review_lock_{user.id}_{course_id}"

        if not cache.add(lock_key, "locked", timeout=2):  # 2 soniyalik qulf
            raise Throttled(
                detail="Backend tekshiruvi: Iltimos, izoh yuborishda biroz kuting."
            )

        course = get_object_or_404(Course, id=course_id)

        user_comments_count = CourseReview.objects.filter(
            user=user, course=course
        ).count()
        if user_comments_count >= 10:
            raise ValidationError(
                {
                    "detail": "Siz ushbu kursga ruxsat etilgan maksimal miqdorda (10 ta) izoh qoldirgansiz.Keraksiz izohlarni uchirib qayta urimib kuring"
                }
            )

        parent = validated_data.get("parent")
        if parent and parent.course_id != course.id:
            raise ValidationError(
                {
                    "parent": "Backend tekshiruvi: Siz boshqa kursning izohiga javob yoza olmaysiz."
                }
            )

        with transaction.atomic():
            review = CourseReview.objects.create(
                user=user, course=course, **validated_data
            )

            Course.objects.filter(id=course.id).update(
                comment_count=F("comment_count") + 1
            )

        updated_count = (
            Course.objects.filter(id=course_id)
            .values_list("comment_count", flat=True)
            .first()
        )

        course_stats_updated.send(
            sender=Course,
            course_data=[{"id": course_id, "comment_count": updated_count}],
        )

        return review

    @staticmethod
    def delete_review(user, review_id: int):
        """
        Izohni o'chirish va kursning comment_count qiymatini kamaytirish.
        """
        review = get_object_or_404(
            CourseReview.objects.select_related("course"), id=review_id
        )

        if review.user != user and user.role != user.Role.ADMIN:
            raise PermissionDenied("Siz ushbu izohni o'chirish huquqiga ega emassiz.")

        course_id = review.course.id

        with transaction.atomic():
            deleted_count = CourseReview.objects.filter(parent=review).count() + 1

            review.delete()

            Course.objects.filter(id=course_id).update(
                comment_count=F("comment_count") - deleted_count
            )


class CourseFavoriteService:
    @staticmethod
    def toggle_favorite(user, course_id: int) -> dict:
        """
        Kursni saqlanganlarga qo'shish yoki olib tashlash.
        """
        if user.role != user.Role.STUDENT:
            raise PermissionDenied(
                detail="Hozircha Faqat kurs izlovchilar kursni saqlay oladi."
            )

        lock_key = f"favorite_lock_{user.id}_{course_id}"

        if not cache.add(lock_key, "locked", timeout=2):
            raise Throttled(
                detail="Backend tekshiruvi: Iltimos, tugmani sekinroq bosing."
            )

        favorite_obj, created = FavoriteCourse.objects.get_or_create(
            user=user, course_id=course_id
        )

        if created:
            is_favorited = True
        else:
            favorite_obj.delete()
            is_favorited = False

        return {"is_favorited": is_favorited}
