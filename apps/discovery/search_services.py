import meilisearch
from django.conf import settings
from apps.courses.models import Course


class MeiliSearchService:
    @staticmethod
    def get_client():
        return meilisearch.Client(
            settings.MEILISEARCH_URL, settings.MEILISEARCH_MASTER_KEY
        )

    @staticmethod
    def setup_index():
        """
        Meilisearch Index sozlamalarini o'rnatish.
        Bu funksiyani loyihani birinchi marta ishga tushirganda 1 marta chaqirib qo'yish kerak.
        """
        client = MeiliSearchService.get_client()
        index = client.index("courses")

        # 1. Qidiriladigan maydonlar (Searchable Attributes) - Ketma-ketlik muhim!
        index.update_searchable_attributes(
            [
                "title",
                "tags",
                "author_name",
                "regions",
                "districts",
            ]
        )

        # 2. Filterlash uchun maydonlar (Filterable Attributes) - Yon menyu uchun
        index.update_filterable_attributes(
            [
                "price",
                "language",
                "location_type",
                "regions",
                "districts",
                "author_type",
                "status",
            ]
        )

        return "Courses Index sozlandi."

    @staticmethod
    def flatten_course(course: Course) -> dict:
    
        def get_full_url(file_field):
            if file_field and hasattr(file_field, "url"):
                return file_field.url
            return None

        user = course.author
        profile_id = user.id
        if user.role == "CENTER" and hasattr(user, "center_profile"):
            profile_id = user.center_profile.id
        elif user.role == "TEACHER" and hasattr(user, "teacher_profile"):
            profile_id = user.teacher_profile.id

        tags = list(course.tags.values_list("name", flat=True))
        regions = list(course.regions.values_list("name", flat=True))
        districts = list(course.districts.values_list("name", flat=True))

        # Kontaktlar {type: value} formatida (Course qatoridagi JSONField, qo'shimcha so'rovsiz)
        contacts_display = {c["type"]: c["value"] for c in (course.contacts or [])}

        return {
            "id": course.id,
            "slug": course.slug,
            "title": course.title,
            "author_name": course.author.full_name,
            "price": float(course.price) if course.price is not None else None,
            "language": course.language,
            "location_type": course.location_type,
            "regions": regions,
            "districts": districts,
            "tags": tags,
            "status": course.status,
            "contacts_display": contacts_display,
            "created_at": int(course.created_at.timestamp() * 1000),
            "image": get_full_url(course.image),  # Asosiy rasm
            "video": (
                get_full_url(course.video) if hasattr(course, "video") else None
            ),  # Video (agar modelda bo'lsa)
            "view_count": course.view_count,
            "like_count": course.like_count,
            "comment_count": course.comment_count,
            "author": {
                "id": profile_id,
                "full_name": course.author.full_name,
                "role": course.author.role,
            },
        }
