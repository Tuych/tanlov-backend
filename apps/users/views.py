from rest_framework.response import Response
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.throttling import ScopedRateThrottle
from drf_spectacular.utils import extend_schema
from .services import AuthService, GoogleAuthService
from rest_framework.permissions import AllowAny
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken
from .serializers import (
    LoginRequestSerializer,
    VerifyOTPSerializer,
    StudentRegisterSerializer,
    UserMeOptimizedSerializer,
    CenterRegisterSerializer,
    TeacherRegisterSerializer,
    GoogleAuthSerializer,
)
from .utils import set_token_cookies, COOKIE_DOMAIN


from django.contrib.auth import get_user_model

User = get_user_model()


class StudentRegisterView(APIView):
    """
    Studentlarni ro'yxatdan o'tkazish (1-qadam).
    Email va ismni qabul qiladi, OTP yuboradi.
    """

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_attempts"

    @extend_schema(request=StudentRegisterSerializer, responses={200: None})
    def post(self, request):
        serializer = StudentRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        full_name = serializer.validated_data["full_name"]

        result = AuthService.initiate_registration(
            email=email, full_name=full_name, role=User.Role.STUDENT, request=request
        )

        return Response(result, status=status.HTTP_200_OK)


class TeacherRegisterView(APIView):
    """
    O'qituvchilarni ro'yxatdan o'tkazish (1-qadam).
    Email, Ism va Mutaxassislik (Title) so'raladi.
    """

    permission_classes = [AllowAny]

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_attempts"

    @extend_schema(request=TeacherRegisterSerializer, responses={200: None})
    def post(self, request):
        serializer = TeacherRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        full_name = serializer.validated_data["full_name"]

        extra_data = {
            "title": serializer.validated_data["title"],
        }

        result = AuthService.initiate_registration(
            email=email,
            full_name=full_name,
            role=User.Role.TEACHER,
            request=request,
            extra_data=extra_data,
        )

        return Response(result, status=status.HTTP_200_OK)


class CenterRegisterView(APIView):
    """
    O'quv markazlarini ro'yxatdan o'tkazish (1-qadam).
    Email, Markaz nomi, Turi va Telefon so'raladi.
    """

    permission_classes = [AllowAny]

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_attempts"

    @extend_schema(request=CenterRegisterSerializer, responses={200: None})
    def post(self, request):
        serializer = CenterRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]

        name = serializer.validated_data["name"]

        extra_data = {
            "phone": serializer.validated_data["phone"],
            "center_type": serializer.validated_data["center_type"],
        }

        result = AuthService.initiate_registration(
            email=email,
            full_name=name,
            role=User.Role.CENTER,
            request=request,
            extra_data=extra_data,
        )

        return Response(result, status=status.HTTP_200_OK)


class VerifyOTPView(APIView):
    permission_classes = [AllowAny]

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "verify_attempts"

    @extend_schema(request=VerifyOTPSerializer, responses={201: None})
    def post(self, request):
        serializer = VerifyOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = AuthService.verify_otp_and_register(
            serializer.validated_data["email"], serializer.validated_data["otp"]
        )

        access_token = result.pop("access")
        refresh_token = result.pop("refresh")

        response = Response(result, status=status.HTTP_201_CREATED)
        return set_token_cookies(response, access_token, refresh_token)


class GoogleAuthView(APIView):
    """
    Google Sign-In orqali kirish/ro'yxatdan o'tish (bir qadamli).

    Frontend Google ID-token (credential) va intent yuboradi:
      - intent="login": faqat mavjud user kiradi (har qanday role). Aks holda xato.
      - intent="register_student": yangi bo'lsa STUDENT ochiladi, mavjud bo'lsa kiradi.

    Muvaffaqiyatda JWT httpOnly cookie'larga yoziladi — OTP oqimi bilan bir xil.
    """

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_attempts"

    @extend_schema(request=GoogleAuthSerializer, responses={200: None})
    def post(self, request):
        serializer = GoogleAuthSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = GoogleAuthService.authenticate(
            credential=serializer.validated_data["credential"],
            intent=serializer.validated_data["intent"],
        )

        access = result.pop("access")
        refresh = result.pop("refresh")

        response = Response(result, status=status.HTTP_200_OK)
        return set_token_cookies(response, access, refresh)


class LoginInitiateView(APIView):
    """
    1-qadam: Email kiritiladi va kod yuboriladi.
    """

    permission_classes = [AllowAny]

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_attempts"

    @extend_schema(request=LoginRequestSerializer, responses={200: None})
    def post(self, request):
        serializer = LoginRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]

        result = AuthService.initiate_login(email)

        return Response(result, status=status.HTTP_200_OK)


class LoginVerifyView(APIView):
    permission_classes = [AllowAny]

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "verify_attempts"

    @extend_schema(request=VerifyOTPSerializer, responses={200: None})
    def post(self, request):
        serializer = VerifyOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = AuthService.verify_login_otp(
            serializer.validated_data["email"], serializer.validated_data["otp"]
        )

        access = result.pop("access")
        refresh = result.pop("refresh")

        response = Response(result, status=status.HTTP_200_OK)
        return set_token_cookies(response, access, refresh)


class LogoutView(APIView):
    def post(self, request):
        response = Response(
            {"detail": "Muvaffaqiyatli chiqildi."}, status=status.HTTP_200_OK
        )
        response.delete_cookie("access_token", domain=COOKIE_DOMAIN)
        response.delete_cookie("refresh_token", domain=COOKIE_DOMAIN)
        return response


class UserMeView(APIView):
    """
    Joriy foydalanuvchi ma'lumotlarini olish.
    DB ga tushadigan yuklamani optimallashtirish maqsadida
    barcha profillar bitta SQL JOIN orqali xotiraga tortiladi.
    """

    permission_classes = [IsAuthenticated]

    def get_object(self):
        return User.objects.select_related(
            "student_profile", "teacher_profile", "center_profile"
        ).get(id=self.request.user.id)

    @extend_schema(responses={200: UserMeOptimizedSerializer})
    def get(self, request):
        user = self.get_object()
        serializer = UserMeOptimizedSerializer(user)
        return Response(serializer.data, status=status.HTTP_200_OK)


class CookieTokenRefreshView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        refresh_token = request.COOKIES.get("refresh_token")

        if not refresh_token:
            return Response({"detail": "Refresh token cookie topilmadi."}, status=401)

        try:
            token = RefreshToken(refresh_token)

            #  Userni tekshirish (o'chib ketmaganiga ishonch hosil qilish)
            user_id = token.payload.get("user_id")
            if not User.objects.filter(id=user_id, is_active=True).exists():
                raise Exception("Foydalanuvchi topilmadi yoki bloklangan")

            access_token = token.access_token
            if "role" in token:
                access_token["role"] = token["role"]

            new_access_token = str(access_token)
            new_refresh_token = str(token)

            response = Response({"access": new_access_token}, status=200)

            return set_token_cookies(response, new_access_token, new_refresh_token)

        except Exception as e:
            print(f"Refresh Error: {e}")
            response = Response({"detail": "Token yaroqsiz, qayta kiring."}, status=401)
            response.delete_cookie("access_token", domain=COOKIE_DOMAIN)
            response.delete_cookie("refresh_token", domain=COOKIE_DOMAIN)
            return response
