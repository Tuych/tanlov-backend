from django.urls import path
from .views import (
    StudentRegisterView,
    VerifyOTPView,
    TeacherRegisterView,
    CenterRegisterView,
    LoginInitiateView,
    LoginVerifyView,
    LogoutView,
    UserMeView,
    CookieTokenRefreshView,
    GoogleAuthView,
)

urlpatterns = [
    path("register/student/", StudentRegisterView.as_view(), name="student-register"),
    path("register/teacher/", TeacherRegisterView.as_view(), name="teacher-register"),
    path("register/center/", CenterRegisterView.as_view(), name="center-register"),
    path("auth/google/", GoogleAuthView.as_view(), name="google-auth"),
    path("verify-otp/", VerifyOTPView.as_view(), name="verify-otp"),
    path("login/", LoginInitiateView.as_view(), name="login-initiate"),
    path("login/verify/", LoginVerifyView.as_view(), name="login-verify"),
    path("login/refresh/", CookieTokenRefreshView.as_view(), name="token_refresh"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("me/", UserMeView.as_view(), name="user-me"),
]
