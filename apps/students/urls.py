from django.urls import path
from .views import (
    StudentProfileView,
    StudentPublicProfileView,
    StudentFavoriteCourseListView,
)

urlpatterns = [
    path("profile/", StudentProfileView.as_view(), name="student-profile"),
    path(
        "public/<int:pk>/",
        StudentPublicProfileView.as_view(),
        name="student-profile-public",
    ),
    path(
        "favorites/", StudentFavoriteCourseListView.as_view(), name="student-favorites"
    ),
]
