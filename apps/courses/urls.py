from django.urls import path
from apps.courses.views import (
    CourseCreateView,
    CourseUpdateView,
    GenerateVideoUploadURLView,
    CourseDetailView,
    CourseViewTrackView,
    CourseLikeToggleView,
    CourseReviewListCreateView,
    CourseReviewDeleteView,
    CourseFavoriteToggleView,
)

urlpatterns = [
    path(
        "upload-video-url/",
        GenerateVideoUploadURLView.as_view(),
        name="generate-video-url",
    ),
    path("create/", CourseCreateView.as_view(), name="course-create"),
    path("<slug:slug>/edit/", CourseUpdateView.as_view(), name="course-update"),
    path("<slug:slug>/", CourseDetailView.as_view(), name="course-detail"),
    path("<int:pk>/view/", CourseViewTrackView.as_view(), name="course-view-track"),
    path("<int:pk>/like/", CourseLikeToggleView.as_view(), name="course-like-toggle"),
    path(
        "<int:course_id>/reviews/",
        CourseReviewListCreateView.as_view(),
        name="course-reviews",
    ),
    path(
        "reviews/<int:pk>/delete/",
        CourseReviewDeleteView.as_view(),
        name="review-delete",
    ),
    path(
        "<int:pk>/favorite/",
        CourseFavoriteToggleView.as_view(),
        name="course-favorite-toggle",
    ),
]
