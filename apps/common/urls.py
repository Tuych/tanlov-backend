from django.urls import path
from .views import (
    RegionDistrictListView,
    LandingStatisticsAPIView,
    SitemapURLsAPIView,
    TrackVisitAPIView,
)

urlpatterns = [
    path(
        "regions-districts/",
        RegionDistrictListView.as_view(),
        name="region-district-list",
    ),
    path("statistics/", LandingStatisticsAPIView.as_view(), name="landing-statistics"),
    path("track-visit/", TrackVisitAPIView.as_view(), name="track-visit"),
    # SEO uchun maxsus yo'l
    path("sitemap-urls/", SitemapURLsAPIView.as_view(), name="sitemap-urls"),
]
