from django.urls import path
from .views import (
    TeacherProfileView,
    TeacherDocumentCreateView,
    TeacherDocumentDeleteView,
    TeacherCourseDeleteView,
    TeacherCourseListView,
    TeacherPublicProfileView,
    TeacherPublicCoursesView,
)

urlpatterns = [
    path("profile/", TeacherProfileView.as_view(), name="teacher-profile"),
    path(
        "documents/add/",
        TeacherDocumentCreateView.as_view(),
        name="teacher-document-add",
    ),
    path(
        "documents/<int:pk>/delete/",
        TeacherDocumentDeleteView.as_view(),
        name="teacher-document-delete",
    ),
    path("courses/", TeacherCourseListView.as_view(), name="teacher-courses-list"),
    path(
        "courses/<int:pk>/delete/",
        TeacherCourseDeleteView.as_view(),
        name="teacher-course-delete",
    ),
    path(
        "public/<int:pk>/",
        TeacherPublicProfileView.as_view(),
        name="teacher-public-profile",
    ),
    path(
        "public/<int:pk>/courses/",
        TeacherPublicCoursesView.as_view(),
        name="teacher-public-courses",
    ),
]
