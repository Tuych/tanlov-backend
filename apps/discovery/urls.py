from django.urls import path
from .views import CourseDiscoveryListView

urlpatterns = [
    path("feed/", CourseDiscoveryListView.as_view(), name="discovery-feed"),
]
