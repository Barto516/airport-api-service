from copy import copy

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Model, UniqueConstraint
from rest_framework import serializers


class ModelCleanSerializer(serializers.ModelSerializer):
    """Apply the rules defined in the model also in the API."""

    def validate(self, attrs: dict) -> dict:
        attrs = super().validate(attrs)
        model = self.Meta.model
        instance = copy(self.instance) if self.instance else model()

        many_to_many = {field.name for field in model._meta.many_to_many}
        for name, value in attrs.items():
            if name not in many_to_many:
                setattr(instance, name, value)

        try:
            self.check_instance(instance, attrs)
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                serializers.as_serializer_error(error)
            )

        return attrs

    def check_instance(self, instance: Model, attrs: dict) -> None:
        instance.clean()
        for constraint in instance._meta.constraints:
            # Unique constraints are already checked by the serializer
            if not isinstance(constraint, UniqueConstraint):
                constraint.validate(type(instance), instance)
