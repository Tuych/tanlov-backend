from rest_framework import permissions
from django.contrib.auth import get_user_model

User = get_user_model()


class IsCourseCreator(permissions.BasePermission):
    """
    Faqat O'qituvchi (TEACHER) va O'quv markazi (CENTER) kurs yarata oladi.
    Talaba (STUDENT) yarata olmaydi.
    """

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        return request.user.role in [
            User.Role.TEACHER,
            User.Role.CENTER,
            User.Role.ADMIN,
        ]


class IsCourseOwner(permissions.BasePermission):
    """
    Faqat kursning egasi (author) uni o'zgartira oladi.
    """

    def has_object_permission(self, request, view, obj):
        if request.user.role == User.Role.ADMIN:
            return True
        return obj.author == request.user
