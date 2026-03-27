from django.urls import path
from .views import ComplaintCreateView, MyComplaintListView, ComplaintDeleteView

urlpatterns = [
    path("create/", ComplaintCreateView.as_view(), name="complaint-create"),
    path("my/", MyComplaintListView.as_view(), name="complaint-my-list"),
    path("<int:pk>/delete/", ComplaintDeleteView.as_view(), name="complaint-delete"),
]
