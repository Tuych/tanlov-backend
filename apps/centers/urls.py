from django.urls import path
from .views import (
    CenterTeacherListView,
    CenterProfileView,
    CenterDocumentCreateView,
    CenterDocumentDeleteView,
    TeacherSearchAPIView,
    CenterSendInviteView,
    CenterVerifyInviteView,
    CenterTeacherRemoveView,
    CenterCourseListView,
    CenterPublicProfileView,
    CenterPublicTeachersView,
    CenterPublicCoursesView,
    CenterMyTeachersDropdownView,
    CenterCourseDeleteView,
)

urlpatterns = [
    path("profile/", CenterProfileView.as_view(), name="center-profile"),
    path(
        "documents/add/", CenterDocumentCreateView.as_view(), name="center-document-add"
    ),
    path(
        "documents/<int:pk>/delete/",
        CenterDocumentDeleteView.as_view(),
        name="center-document-delete",
    ),
    path("my-teachers/", CenterTeacherListView.as_view(), name="center-my-teachers"),
    path(
        "my-teachers/<int:teacher_id>/remove/",
        CenterTeacherRemoveView.as_view(),
        name="center-remove-teacher",
    ),
    path(
        "teachers/search/", TeacherSearchAPIView.as_view(), name="center-teacher-search"
    ),
    path(
        "teachers/invite/send/",
        CenterSendInviteView.as_view(),
        name="center-invite-send",
    ),
    path(
        "teachers/invite/verify/",
        CenterVerifyInviteView.as_view(),
        name="center-invite-verify",
    ),
    path("courses/", CenterCourseListView.as_view(), name="center-courses-list"),
    path(
        "public/<int:pk>/",
        CenterPublicProfileView.as_view(),
        name="center-public-profile",
    ),
    path(
        "public/<int:pk>/teachers/",
        CenterPublicTeachersView.as_view(),
        name="center-public-teachers",
    ),
    path(
        "public/<int:pk>/courses/",
        CenterPublicCoursesView.as_view(),
        name="center-public-courses",
    ),
    path(
        "my-teachers-options/",
        CenterMyTeachersDropdownView.as_view(),
        name="my-teachers-options",
    ),
    path(
        "courses/<int:pk>/delete/",
        CenterCourseDeleteView.as_view(),
        name="center-course-delete",
    ),
]
