from apps.courses.models import Course


class DiscoveryService:
    @staticmethod
    def get_discoverable_courses():
        """
        Umumiy feed uchun kurslarni eng optimal usulda tortib olish.
        """
        return (
            Course.objects.filter(
                # status=Course.Status.APPROVED  # Faqat tasdiqlangan kurslar
            )
            .select_related(
                "author", "author__center_profile", "author__teacher_profile"
            )
            .prefetch_related(
                "regions",
            )
            .defer("description", "rejection_reason")
        )
