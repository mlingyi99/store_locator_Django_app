from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Role

User = get_user_model()


class UserListSerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "role", "is_active", "created_at"]

    def get_role(self, obj):
        return obj.role.name if obj.role else None


class UserCreateSerializer(serializers.ModelSerializer):
    role = serializers.CharField(write_only=True)
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "role", "password", "is_active"]

    def create(self, validated_data):
        role_name = validated_data.pop("role", None)
        password = validated_data.pop("password")
        role = None
        if role_name:
            role, _ = Role.objects.get_or_create(name=role_name)
        user = User.objects.create_user(role=role, password=password, **validated_data)
        return user


class UserUpdateSerializer(serializers.ModelSerializer):
    role = serializers.CharField(required=False)

    class Meta:
        model = User
        fields = ["role", "is_active"]

    def update(self, instance, validated_data):
        role_name = validated_data.pop("role", None)
        if role_name is not None:
            role, _ = Role.objects.get_or_create(name=role_name)
            instance.role = role
        return super().update(instance, validated_data)
