from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import RefreshToken
from .permissions import HasPermission
from .serializers import UserCreateSerializer, UserListSerializer, UserUpdateSerializer
from .tokens import create_access_token, create_refresh_token, decode_token, hash_token

User = get_user_model()


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = request.data.get("email")
        password = request.data.get("password")
        if not email or not password:
            return Response({"detail": "Email and password are required."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return Response({"detail": "Invalid credentials."}, status=status.HTTP_401_UNAUTHORIZED)

        if not user.is_active or not user.check_password(password):
            return Response({"detail": "Invalid credentials."}, status=status.HTTP_401_UNAUTHORIZED)

        access_token = create_access_token(user)
        refresh_token = create_refresh_token(user)
        token_hash = hash_token(refresh_token)
        RefreshToken.objects.create(
            user=user,
            token_hash=token_hash,
            expires_at=timezone.now() + settings.JWT_REFRESH_TTL,
        )
        return Response(
            {"access_token": access_token, "refresh_token": refresh_token},
            status=status.HTTP_200_OK,
        )


class RefreshView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        refresh_token = request.data.get("refresh_token")
        if not refresh_token:
            return Response({"detail": "Refresh token is required."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            payload = decode_token(refresh_token)
        except Exception:
            return Response({"detail": "Invalid refresh token."}, status=status.HTTP_401_UNAUTHORIZED)

        if payload.get("type") != "refresh":
            return Response({"detail": "Invalid refresh token."}, status=status.HTTP_401_UNAUTHORIZED)

        token_hash = hash_token(refresh_token)
        token_record = RefreshToken.objects.filter(token_hash=token_hash, revoked_at__isnull=True).first()
        if not token_record:
            return Response({"detail": "Refresh token revoked."}, status=status.HTTP_401_UNAUTHORIZED)

        if token_record.expires_at <= timezone.now():
            return Response({"detail": "Refresh token expired."}, status=status.HTTP_401_UNAUTHORIZED)

        token_record.last_used_at = timezone.now()
        token_record.save(update_fields=["last_used_at"])

        user = token_record.user
        access_token = create_access_token(user)
        return Response({"access_token": access_token}, status=status.HTTP_200_OK)


class LogoutView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        refresh_token = request.data.get("refresh_token")
        if not refresh_token:
            return Response({"detail": "Refresh token is required."}, status=status.HTTP_400_BAD_REQUEST)

        token_hash = hash_token(refresh_token)
        token_record = RefreshToken.objects.filter(token_hash=token_hash, revoked_at__isnull=True).first()
        if token_record:
            token_record.revoke()

        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminUserListCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasPermission]
    permission_code = "users.manage"

    def get(self, request):
        users = User.objects.order_by("id")
        serializer = UserListSerializer(users, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = UserCreateSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            return Response(UserListSerializer(user).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class AdminUserDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasPermission]
    permission_code = "users.manage"

    def put(self, request, user_id: int):
        try:
            user = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return Response({"detail": "User not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = UserUpdateSerializer(user, data=request.data, partial=True)
        if serializer.is_valid():
            user = serializer.save()
            return Response(UserListSerializer(user).data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, user_id: int):
        try:
            user = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return Response({"detail": "User not found."}, status=status.HTTP_404_NOT_FOUND)
        user.is_active = False
        user.save(update_fields=["is_active"])
        return Response(status=status.HTTP_204_NO_CONTENT)
