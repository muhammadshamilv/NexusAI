from rest_framework import serializers


class SignInInput(serializers.Serializer):
    email = serializers.CharField(max_length=254)
    password = serializers.CharField(max_length=256, trim_whitespace=False)


MIN_PASSWORD = 10


class ChangePasswordInput(serializers.Serializer):
    current_password = serializers.CharField(max_length=256, trim_whitespace=False)
    new_password = serializers.CharField(min_length=MIN_PASSWORD, max_length=256, trim_whitespace=False)


class CreateUserInput(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    name = serializers.CharField(max_length=150)
    role_id = serializers.UUIDField()
    password = serializers.CharField(min_length=MIN_PASSWORD, max_length=256, trim_whitespace=False)


class UpdateUserInput(serializers.Serializer):
    name = serializers.CharField(max_length=150, required=False)
    role_id = serializers.UUIDField(required=False)
    status = serializers.ChoiceField(choices=["active", "disabled"], required=False)
