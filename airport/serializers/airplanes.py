from django.core.files.uploadedfile import UploadedFile
from rest_framework import serializers

from airport.models import Airplane, AirplaneType
from airport.serializers.base import ModelCleanSerializer


class AirplaneTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = AirplaneType
        fields = ("id", "name")


class AirplaneSerializer(ModelCleanSerializer):
    class Meta:
        model = Airplane
        fields = (
            "id",
            "name",
            "rows",
            "seats_in_row",
            "capacity",
            "airplane_type",
        )


class AirplaneReadSerializer(AirplaneSerializer):
    airplane_type = serializers.CharField(
        source="airplane_type.name", read_only=True
    )

    class Meta(AirplaneSerializer.Meta):
        fields = AirplaneSerializer.Meta.fields + ("image",)


class AirplaneImageSerializer(serializers.ModelSerializer):
    MAX_SIZE_MB = 5
    FORMATS = ("JPEG", "PNG", "WEBP")

    class Meta:
        model = Airplane
        fields = ("id", "image")
        extra_kwargs = {"image": {"required": True, "allow_empty_file": False}}

    def validate_image(self, image: UploadedFile) -> UploadedFile:
        if image.size > self.MAX_SIZE_MB * 1024 * 1024:
            raise serializers.ValidationError(
                f"The image cannot be larger than {self.MAX_SIZE_MB} MB."
            )
        # The extension can be fake, so check what is really inside
        if image.image.format not in self.FORMATS:
            raise serializers.ValidationError(
                "The image must be a JPEG, PNG or WebP file."
            )

        return image

    def update(self, instance: Airplane, validated_data: dict) -> Airplane:
        old_image = instance.image.name
        instance = super().update(instance, validated_data)
        if old_image:
            instance.image.storage.delete(old_image)

        return instance
