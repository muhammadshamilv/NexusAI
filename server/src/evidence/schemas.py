from rest_framework import serializers

from .models import EvidenceKind
from .utils import TEXT_KINDS


class UploadEvidenceInput(serializers.Serializer):
    kind = serializers.ChoiceField(choices=EvidenceKind.choices)
    title = serializers.CharField(max_length=150)
    text = serializers.CharField(
        required=False, allow_blank=True, trim_whitespace=False, max_length=200_000
    )
    file = serializers.FileField(required=False)
    witness_label = serializers.CharField(required=False, allow_blank=True, max_length=60)
    recorded_at = serializers.DateTimeField(required=False, allow_null=True)
    camera_id = serializers.UUIDField(required=False, allow_null=True)

    def validate(self, attrs):
        kind = attrs["kind"]
        has_text = bool(attrs.get("text", "").strip())
        has_file = "file" in attrs
        if kind in TEXT_KINDS:
            if has_text == has_file:  # both, or neither
                raise serializers.ValidationError("Type the text, or choose one file, not both.")
            name = attrs["file"].name.lower() if has_file else ""
            allowed = (".txt", ".jpg", ".jpeg", ".png") if kind == EvidenceKind.STATEMENT else (".txt",)
            if has_file and not name.endswith(allowed):
                raise serializers.ValidationError(
                    "Choose a .txt file, or a photo or scan (JPG or PNG) of a paper statement."
                    if kind == EvidenceKind.STATEMENT
                    else "Only .txt files are accepted for text for now."
                )
            if kind == EvidenceKind.STATEMENT and not attrs.get("witness_label", "").strip():
                raise serializers.ValidationError(
                    "Give the statement a witness label, like 'Witness 1'. Never a real name."
                )
        if kind == EvidenceKind.VIDEO:
            if not has_file:
                raise serializers.ValidationError("Choose a video file.")
            if has_text:
                raise serializers.ValidationError("A video has no typed text.")
            if not attrs.get("camera_id"):
                raise serializers.ValidationError("Choose the camera this video came from.")
        if kind == EvidenceKind.IMAGE:
            if not has_file:
                raise serializers.ValidationError("Choose a picture (JPG or PNG).")
            if has_text:
                raise serializers.ValidationError("A picture has no typed text.")
        return attrs


class WithdrawEvidenceInput(serializers.Serializer):
    reason = serializers.CharField(max_length=300)


class CreateCameraInput(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    place = serializers.CharField(max_length=200, required=False, allow_blank=True)
    latitude = serializers.FloatField(min_value=-90, max_value=90, required=False, allow_null=True)
    longitude = serializers.FloatField(min_value=-180, max_value=180, required=False, allow_null=True)
    clock_correction_seconds = serializers.IntegerField(
        min_value=-86_400, max_value=86_400, required=False
    )
