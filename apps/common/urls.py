from django.urls import path
from .views import RegionDistrictListView, LandingStatisticsAPIView, SitemapURLsAPIView

urlpatterns = [
    path(
        "regions-districts/",
        RegionDistrictListView.as_view(),
        name="region-district-list",
    ),
    path("statistics/", LandingStatisticsAPIView.as_view(), name="landing-statistics"),
    # SEO uchun maxsus yo'l
    path("sitemap-urls/", SitemapURLsAPIView.as_view(), name="sitemap-urls"),
]
