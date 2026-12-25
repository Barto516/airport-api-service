from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework.validators import UniqueValidator

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "password",
            "first_name",
            "last_name",
            "is_staff",
        )
        read_only_fields = ("is_staff",)
        extra_kwargs = {
            "email": {
                "validators": [
                    UniqueValidator(
                        queryset=User.objects.all(),
                        message="A user with this email already exists.",
                        lookup="iexact",
                    )
                ]
            },
            "password": {
                "write_only": True,
                "style": {"input_type": "password"},
            },
        }

    def validate_email(self, email: str) -> str:
        return User.objects.normalize_email(email)

    def validate(self, attrs: dict) -> dict:
        password = attrs.get("password")
        if password:
            user = User(
                **{
                    field: attrs.get(field, getattr(self.instance, field, ""))
                    for field in ("email", "first_name", "last_name")
                }
            )
            try:
                validate_password(password, user=user)
            except DjangoValidationError as error:
                raise serializers.ValidationError({"password": error.messages})

        return attrs

    def create(self, validated_data: dict) -> User:
        return User.objects.create_user(**validated_data)

    def update(self, instance: User, validated_data: dict) -> User:
        password = validated_data.pop("password", None)
        if password:
            instance.set_password(password)

        return super().update(instance, validated_data)
