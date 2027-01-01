from rest_framework import serializers


class SignInInput(serializers.Serializer):
    email = serializers.CharField(max_length=254)
    password = serializers.CharField(max_length=256, trim_whitespace=False)


MIN_PASSWORD = 10
REQUESTABLE_ROLES = ["Lead Investigator", "Investigator", "Viewer"]  # nobody can ask to be an Admin


class ChangePasswordInput(serializers.Serializer):
    current_password = serializers.CharField(max_length=256, trim_whitespace=False)
    new_password = serializers.CharField(min_length=MIN_PASSWORD, max_length=256, trim_whitespace=False)


class RequestAccessInput(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    email = serializers.EmailField(max_length=254)
    organisation = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    requested_role = serializers.ChoiceField(choices=REQUESTABLE_ROLES, required=False, allow_blank=True, default="")
    password = serializers.CharField(min_length=MIN_PASSWORD, max_length=256, trim_whitespace=False)


class ApproveInput(serializers.Serializer):
    role_id = serializers.UUIDField()


class ResetPasswordInput(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    code = serializers.CharField(max_length=40)
    new_password = serializers.CharField(min_length=MIN_PASSWORD, max_length=256, trim_whitespace=False)


class UpdateUserInput(serializers.Serializer):
    name = serializers.CharField(max_length=150, required=False)
    role_id = serializers.UUIDField(required=False)
    status = serializers.ChoiceField(choices=["active", "disabled"], required=False)
